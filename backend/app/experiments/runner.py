"""Paired headless experiments with untruncated samples and explicit censoring."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import random
import statistics

from ..simulation.environment_events import EnvironmentEvent
from ..simulation.models import ScenarioConfig
from ..simulation.world import World
from .policies import POLICIES, create_simulation


@dataclass
class ExperimentConfig:
    scenario: ScenarioConfig = field(default_factory=ScenarioConfig)
    seeds: tuple[int, ...] = (42, 43, 44)
    max_steps: int = 1000
    repetitions: int = 1
    events: tuple[dict, ...] = ()
    failures: tuple[dict, ...] = ()

    def __post_init__(self):
        if not self.seeds or len(set(self.seeds)) != len(self.seeds):
            raise ValueError('Provide distinct seeds; use repetitions for exact repeats')
        if not 1 <= self.max_steps <= 10000 or not 1 <= self.repetitions <= 100:
            raise ValueError('max_steps must be 1..10000 and repetitions 1..100')
        for seed in self.seeds:
            if not isinstance(seed, int) or not 0 <= seed <= 2**31 - 1:
                raise ValueError('Seeds must be integers from 0 to 2147483647')
        for event in self.events:
            EnvironmentEvent(**event)
        for failure in self.failures:
            if set(failure) != {'tick', 'drone'} or not 1 <= failure['tick'] <= 10000:
                raise ValueError('Failures require tick 1..10000 and a drone ID')
            if failure['drone'] not in {f'D{i+1:02}' for i in range(self.scenario.drone_count)}:
                raise ValueError('Unknown failure drone')


def scenario_record(world, config):
    data = dict(config=config.to_dict(), **world.truth(), spawns=[list(c) for c in world.spawns])
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    return data, digest


def sample(simulation, incidences):
    # Evaluation may read truth. These values never enter agent or allocator inputs.
    for drone in simulation.drones.values():
        for cell in drone.sensed:
            incidences.add((drone.id, cell))
    direct_cells = {cell for _, cell in incidences}
    metrics = simulation.metrics()
    return dict(tick=simulation.tick, coverage=metrics['coverage'],
                survivors=metrics['survivors_found'], survivors_total=metrics['survivors_total'],
                distance=metrics['distance'], messages=simulation.bus.count,
                communication_bytes=simulation.bus.bytes_sent,
                duplicate_exploration=len(incidences) - len(direct_cells))


def run_one(policy, config, seed, repetition, frozen_world):
    scenario = ScenarioConfig(**{**config.scenario.to_dict(), 'seed': seed})
    sim = create_simulation(policy, scenario)
    # Verify identical generated geometry before policy actions and initial sensing.
    initial, scenario_id = scenario_record(sim.world, scenario)
    expected, _ = scenario_record(frozen_world, scenario)
    if initial != expected:
        raise ValueError('Policy initial geometry differs from paired scenario')
    for event in config.events:
        sim.schedule_event(EnvironmentEvent(**event))
    incidences, recoveries = set(), []
    samples = [sample(sim, incidences)]
    failures = sorted(enumerate(config.failures), key=lambda item: (item[1]['tick'], item[0]))
    applied_failures = set()
    error = None
    successful_tick = None
    try:
        for tick in range(1, config.max_steps + 1):
            if not any(d.active for d in sim.drones.values()):
                break
            future_failure = any(i not in applied_failures for i, _ in failures)
            if sim.terminal and not future_failure:
                break
            # A failure scheduled for tick T acts at the boundary after T-1 and
            # before T. Recovery time is reported on that same boundary clock.
            for index, failure in failures:
                if failure['tick'] == tick:
                    d = sim.drones[failure['drone']]
                    recovery = dict(failure_id=index, scheduled_tick=tick, boundary_tick=sim.tick,
                                    drone=d.id, sector=d.assigned_sector, applied=d.active,
                                    replacement=None, recovery_steps=None, resolution_steps=None,
                                    outcome='unresolved' if d.assigned_sector else 'not_required')
                    if d.active:
                        sim.disable(d.id)
                    if recovery['sector'] and sim.sectors[recovery['sector']].state == 'COMPLETE':
                        recovery.update(resolution_steps=0, outcome='completed_by_peer')
                    recoveries.append(recovery)
                    applied_failures.add(index)
            sim.step()
            for record in recoveries:
                if record['sector'] and record['resolution_steps'] is None:
                    owner = sim.sectors[record['sector']].owner
                    if owner and owner != record['drone']:
                        record['replacement'] = owner
                        record['recovery_steps'] = sim.tick - record['boundary_tick']
                        record['resolution_steps'] = record['recovery_steps']
                        record['outcome'] = 'reassigned'
                    elif sim.sectors[record['sector']].state == 'COMPLETE':
                        record['resolution_steps'] = sim.tick - record['boundary_tick']
                        record['outcome'] = 'completed_by_peer'
            samples.append(sample(sim, incidences))
            complete = (sim.world.free <= sim.observed.keys() and sim.world.survivors <= sim.found
                        and all(s.state == 'COMPLETE' for s in sim.sectors.values())
                        and not sim.events.pending and len(applied_failures) == len(failures))
            if complete:
                successful_tick = sim.tick
                break
    except (AssertionError, ValueError, RuntimeError) as exception:
        error = f'{type(exception).__name__}: {exception}'
    final = sample(sim, incidences)
    for record in recoveries:
        record['censored'] = record['sector'] is not None and record['resolution_steps'] is None
        record['observed_steps'] = sim.tick - record['boundary_tick']
        record['restricted_delay'] = (record['resolution_steps'] if not record['censored'] else
                                      config.max_steps - record['boundary_tick']) if record['sector'] else None
    success = successful_tick is not None
    status = ('error' if error else 'complete' if success else
              'all_failed' if not any(d.active for d in sim.drones.values()) else
              'step_limit' if sim.tick >= config.max_steps else 'incomplete')
    data = dict(policy=policy, policy_version='1', seed=seed, repetition=repetition,
                scenario_id=scenario_id,
                realized_environment_id=hashlib.sha256(json.dumps(sim.world.truth(), sort_keys=True).encode()).hexdigest(),
                success=success, status=status, error=error,
                completion_ticks=successful_tick,
                restricted_completion_ticks=successful_tick if success else config.max_steps,
                completion_simulated_seconds=None if not success else successful_tick * scenario.tick_ms / 1000,
                **final, message_types=dict(sim.bus.kinds),
                communication_overhead_bytes_per_move=sim.bus.bytes_sent / max(1, final['distance']),
                recoveries=recoveries, samples=samples, events=deepcopy(sim.events.log),
                pending_events=deepcopy(sim.events.pending),
                unapplied_failures=[f for i, f in failures if i not in applied_failures])
    return data


def describe(values):
    values = list(values)
    if not values:
        return dict(n=0, mean=None, median=None, standard_deviation=None, mean_ci95=None)
    # Percentile bootstrap across distinct scenario seeds, never across exact repeats.
    rng = random.Random(42)
    means = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return dict(n=len(values), mean=statistics.mean(values), median=statistics.median(values),
                standard_deviation=statistics.stdev(values) if len(values) > 1 else None,
                mean_ci95=[means[49], means[1949]] if len(values) > 1 else None)


def summarize(runs):
    output = {}
    for policy in POLICIES:
        rows = [row for row in runs if row['policy'] == policy]
        seeds = sorted({row['seed'] for row in rows})
        # Average repeated runs within seed to avoid treating deterministic replicas
        # as independent evidence for a confidence interval.
        metrics = {}
        for name in ('coverage', 'survivors', 'distance', 'duplicate_exploration', 'messages',
                     'communication_bytes', 'tick', 'communication_overhead_bytes_per_move', 'restricted_completion_ticks'):
            metrics[name] = describe(statistics.mean(r[name] for r in rows if r['seed'] == seed)
                                     for seed in seeds)
        successes = sum(row['success'] for row in rows)
        successful_seeds = [statistics.mean(r['completion_ticks'] for r in rows
                                            if r['seed'] == seed and r['success'])
                            for seed in seeds if any(r['seed'] == seed and r['success'] for r in rows)]
        metrics['completion_ticks_successful_only'] = describe(successful_seeds)
        eligible_failures = [f for r in rows for f in r['recoveries'] if f['sector'] and f['applied']]
        seed_recovery = [statistics.mean(f['restricted_delay'] for r in rows if r['seed'] == seed
                                        for f in r['recoveries'] if f['sector'] and f['applied'])
                         for seed in seeds if any(r['seed'] == seed and any(
                             f['sector'] and f['applied'] for f in r['recoveries']) for r in rows)]
        metrics['restricted_recovery_delay'] = describe(seed_recovery)
        success_rate = successes / len(rows) if rows else 0
        seed_rates = [statistics.mean(r['success'] for r in rows if r['seed'] == seed) for seed in seeds]
        z = 1.959963984540054
        n = len(seeds)
        p = statistics.mean(seed_rates) if seed_rates else 0
        center = (p + z*z/(2*n))/(1+z*z/n) if n else 0
        margin = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/(1+z*z/n) if n else 0
        output[policy] = dict(runs=len(rows), distinct_seeds=n, successes=successes,
                              success_rate=success_rate,
                              assigned_failures=len(eligible_failures),
                              recoveries=sum(f['outcome'] == 'reassigned' for f in eligible_failures),
                              tasks_completed_by_peer=sum(f['outcome'] == 'completed_by_peer' for f in eligible_failures),
                              recovery_censored=sum(f['censored'] for f in eligible_failures),
                              success_rate_wilson_ci95=[max(0, center-margin), min(1, center+margin)] if n else None,
                              metrics=metrics)
    return output


def run_experiment(config, progress=None):
    runs, scenarios = [], {}
    for seed in config.seeds:
        scenario = ScenarioConfig(**{**config.scenario.to_dict(), 'seed': seed})
        world = World(scenario)
        frozen, identifier = scenario_record(world, scenario)
        scenarios[identifier] = frozen
        for repetition in range(config.repetitions):
            for policy in POLICIES:
                runs.append(run_one(policy, config, seed, repetition, world))
                if progress:
                    progress(len(runs))
    paired = {}
    for policy in POLICIES:
        paired[policy] = {}
        for metric in ('coverage', 'messages', 'distance'):
            differences = []
            for seed in config.seeds:
                fixed = statistics.mean(r[metric] for r in runs if r['seed'] == seed and r['policy'] == 'fixed')
                other = statistics.mean(r[metric] for r in runs if r['seed'] == seed and r['policy'] == policy)
                differences.append(other - fixed)
            paired[policy][metric] = describe(differences)
    return dict(version=1, config=asdict(config), scenarios=scenarios, runs=runs,
                paired_environment_consistent={str(seed): len({r['realized_environment_id'] for r in runs if r['seed'] == seed}) == 1 for seed in config.seeds},
                summary=summarize(runs), paired_differences_from_fixed=paired)
