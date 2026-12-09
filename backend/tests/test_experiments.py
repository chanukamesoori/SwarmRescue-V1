import csv
import pytest

from app.experiments.policies import create_simulation, POLICIES
from app.experiments.runner import ExperimentConfig, run_experiment, describe, sample
from app.simulation.models import ScenarioConfig
from app.simulation.messages import Kind


def small(**fields):
    return ExperimentConfig(scenario=ScenarioConfig(size=12), seeds=(42,), max_steps=120, **fields)


def test_four_conditions_share_frozen_scenarios_and_repeat_exactly():
    config = small(repetitions=2)
    result = run_experiment(config)
    assert len(result['scenarios']) == 1
    assert len(result['runs']) == 8
    for policy in POLICIES:
        a, b = [r for r in result['runs'] if r['policy'] == policy]
        assert {k: v for k, v in a.items() if k != 'repetition'} == {
            k: v for k, v in b.items() if k != 'repetition'}
        assert a['success'] and not a['error']
        assert a['coverage'] == 100
        assert result['summary'][policy]['distinct_seeds'] == 1
        assert result['summary'][policy]['metrics']['coverage']['mean_ci95'] is None
    independent = next(r for r in result['runs'] if r['policy'] == 'independent')
    assert independent['messages'] == 0
    assert independent['message_types'] == {}
    central = next(r for r in result['runs'] if r['policy'] == 'centralized')
    assert 'PROPOSE' not in central['message_types']
    assert central['message_types']['INFORM_STATUS'] > 0
    fixed = next(r for r in result['runs'] if r['policy'] == 'fixed')
    assert fixed['message_types']['CFP'] > 0 and fixed['message_types']['PROPOSE'] > 0


def test_incomplete_runs_and_failures_are_retained_and_penalized():
    config = ExperimentConfig(scenario=ScenarioConfig(size=12), seeds=(1, 2), max_steps=2)
    result = run_experiment(config)
    assert len(result['runs']) == 8
    assert all(not r['success'] and r['completion_ticks'] is None for r in result['runs'])
    for summary in result['summary'].values():
        assert summary['success_rate'] == 0
        assert summary['metrics']['coverage']['n'] == 2
        assert summary['metrics']['completion_ticks_successful_only']['n'] == 0
        assert summary['metrics']['restricted_completion_ticks']['mean'] == 2
        lo, hi = summary['success_rate_wilson_ci95']
        assert lo == 0 and 0 < hi < 1


def test_failure_recovery_and_censoring_are_measured_from_actual_owners():
    config = small(failures=({'tick': 2, 'drone': 'D03'},))
    result = run_experiment(config)
    fixed = next(r for r in result['runs'] if r['policy'] == 'fixed')
    failure = fixed['recoveries'][0]
    assert failure['sector'] and failure['replacement']
    assert failure['recovery_steps'] > 0 and not failure['censored']
    assert failure['boundary_tick'] == 1
    independent = next(r for r in result['runs'] if r['policy'] == 'independent')
    failure = independent['recoveries'][0]
    assert failure['censored'] and failure['replacement'] is None
    assert failure['restricted_delay'] == config.max_steps - failure['boundary_tick']
    assert result['summary']['independent']['recovery_censored'] == 1


def test_central_allocator_cannot_use_unsensed_truth():
    config = ScenarioConfig(size=12)
    a, b = [create_simulation('centralized', config) for _ in range(2)]
    for sim in (a, b):
        sim.flush()  # initial reports and positions are legitimate inputs
    hidden = b.world.cells - b.bus.evidence.terrain.keys()
    b.world.blocked |= hidden
    b.world.survivors = set(hidden)
    for sim in (a, b):
        sim.tick = 1
        sim.coordinate()
    assert [(d.id, d.assigned_sector) for d in a.drones.values()] == [
        (d.id, d.assigned_sector) for d in b.drones.values()]


def test_metric_arithmetic_and_statistics():
    sim = create_simulation('independent', ScenarioConfig(size=12))
    incidences = set()
    result = sample(sim, incidences)
    expected = sum(len(d.sensed) for d in sim.drones.values()) - len(set.union(
        *(d.sensed for d in sim.drones.values())))
    assert result['duplicate_exploration'] == expected
    result = describe([1, 2, 3])
    assert result['mean'] == result['median'] == 2
    assert result['standard_deviation'] == 1
    assert result['mean_ci95'][0] <= 2 <= result['mean_ci95'][1]
    assert describe([])['mean'] is None
    assert describe(iter([]))['n'] == 0


def test_adaptive_utility_and_feedback_are_explainable():
    sim = create_simulation('adaptive', ScenarioConfig(size=12))
    drone = sim.drones['D01']
    sector = sim.sectors['S01']
    sector.advertise(1, sim.bus, True)
    call = sim.bus.log[-1]
    score, cost, reason = drone.evaluate(call)
    unknown = len(sector.cells - drone.known_map.keys()) / len(sector.cells)
    assert score == pytest.approx(30 + 30 * unknown - 1.6 * cost)
    assert 'feedback' in reason
    drone.assigned_sector = sector.id
    drone.receive(sim.bus.send(1, sector.id, drone.id, Kind.TASK_COMPLETE,
                              {'sector': sector.id, 'reason': 'Survey complete'}))
    assert drone.feedback == 0.5


def test_outage_events_equal_attempts_and_no_silent_policy_errors():
    config = small(events=({'kind': 'DISCONNECT', 'tick': 3, 'drone': 'D02'},
                           {'kind': 'RESTORE', 'tick': 10, 'drone': 'D02'}))
    result = run_experiment(config)
    assert all(not r['error'] for r in result['runs'])
    executions = [[(e['kind'], e['tick'], e['status']) for e in r['events']] for r in result['runs']]
    assert all(e == executions[0] for e in executions)


def test_report_files_include_failed_runs_and_raw_samples(tmp_path):
    pytest.importorskip('matplotlib', reason='Install requirements-experiments.txt to test chart exports')
    from app.experiments.cli import write_reports
    result = run_experiment(ExperimentConfig(scenario=ScenarioConfig(size=12), seeds=(42,), max_steps=1))
    write_reports(result, tmp_path)
    with (tmp_path / 'runs.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4 and all(r['success'] == 'False' for r in rows)
    assert (tmp_path / 'comparison.png').stat().st_size > 100
    assert (tmp_path / 'comparison.svg').exists()
    assert (tmp_path / 'timeseries.csv').exists()
    assert (tmp_path / 'recoveries.csv').exists()


@pytest.mark.parametrize('count', [0, 1])
def test_no_agents_and_all_failed_runs_are_reported(count):
    cfg = ExperimentConfig(scenario=ScenarioConfig(size=12, drone_count=count), seeds=(42,),
                           max_steps=5, failures=({'tick': 1, 'drone': 'D01'},) if count else ())
    result = run_experiment(cfg)
    assert all(not row['success'] and row['status'] == 'all_failed' and not row['error']
               for row in result['runs'])
    assert all(row['restricted_completion_ticks'] == 5 for row in result['runs'])
