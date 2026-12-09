"""Run with python -m app.experiments.cli --output /tmp/swarm-results."""
import argparse
import csv
import json
from pathlib import Path

from ..simulation.models import ScenarioConfig
from .runner import ExperimentConfig, run_experiment


def write_reports(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'results.json').write_text(json.dumps(result, indent=2, sort_keys=True), encoding='utf-8')
    (output / 'summary.json').write_text(json.dumps(dict(summary=result['summary'],
        paired_differences_from_fixed=result['paired_differences_from_fixed']), indent=2), encoding='utf-8')
    columns = ['policy', 'policy_version', 'seed', 'repetition', 'scenario_id', 'realized_environment_id', 'success', 'status',
               'error', 'tick', 'completion_ticks', 'restricted_completion_ticks', 'coverage',
               'survivors', 'survivors_total', 'distance', 'duplicate_exploration', 'messages',
               'communication_bytes', 'communication_overhead_bytes_per_move']
    with (output / 'runs.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(result['runs'])
    sample_columns = ['policy', 'seed', 'repetition', 'tick', 'coverage', 'survivors', 'survivors_total',
                      'distance', 'duplicate_exploration', 'messages', 'communication_bytes']
    with (output / 'timeseries.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=sample_columns)
        writer.writeheader()
        for run in result['runs']:
            for sample in run['samples']:
                writer.writerow(dict(policy=run['policy'], seed=run['seed'],
                                     repetition=run['repetition'], **sample))
    recovery_columns = ['policy', 'seed', 'repetition', 'failure_id', 'scheduled_tick', 'boundary_tick',
                        'drone', 'sector', 'applied', 'replacement', 'recovery_steps', 'censored',
                        'observed_steps', 'restricted_delay', 'resolution_steps', 'outcome']
    with (output / 'recoveries.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=recovery_columns)
        writer.writeheader()
        for run in result['runs']:
            for recovery in run['recoveries']:
                writer.writerow(dict(policy=run['policy'], seed=run['seed'],
                                     repetition=run['repetition'], **recovery))
    # Explicitly require the optional plotting package when reports are requested.
    from .plots import comparison_chart
    comparison_chart(result, output)


def main():
    parser = argparse.ArgumentParser(description='Paired SwarmRescue coordination experiments')
    parser.add_argument('--agents', type=int, default=5)
    parser.add_argument('--size', type=int, default=30)
    parser.add_argument('--survivors', type=int, default=8)
    parser.add_argument('--obstacles', type=float, default=0.1)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42, 43, 44])
    parser.add_argument('--max-steps', type=int, default=1000)
    parser.add_argument('--repetitions', type=int, default=1)
    parser.add_argument('--scenario', type=Path, help='JSON with events and failures arrays')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    schedules = json.loads(args.scenario.read_text()) if args.scenario else {}
    unknown = set(schedules) - {'events', 'failures'}
    if unknown:
        parser.error(f'Unknown scenario fields: {sorted(unknown)}')
    try:
        config = ExperimentConfig(
            scenario=ScenarioConfig(size=args.size, drone_count=args.agents,
                                    survivor_count=args.survivors, obstacle_fraction=args.obstacles),
            seeds=tuple(args.seeds), max_steps=args.max_steps, repetitions=args.repetitions,
            events=tuple(schedules.get('events', [])), failures=tuple(schedules.get('failures', [])))
        result = run_experiment(config)
        write_reports(result, args.output)
    except (ValueError, TypeError) as error:
        parser.error(str(error))
    for policy, summary in result['summary'].items():
        print(f"{policy}: {summary['successes']}/{summary['runs']} complete; "
              f"mean coverage {summary['metrics']['coverage']['mean']:.2f}%; "
              f"mean messages {summary['metrics']['messages']['mean']:.1f}")
    print(f'Results saved to {args.output.resolve()}')


if __name__ == '__main__':
    main()
