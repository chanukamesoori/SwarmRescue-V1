"""Local research jobs, stored results and CSV adapters for the dashboard."""
import asyncio
import csv
import io
import json
import statistics
from pathlib import Path
from uuid import uuid4

from .runner import ExperimentConfig, run_experiment
from ..simulation.models import ScenarioConfig

RESULT_ROOT = Path(__file__).resolve().parents[3] / 'experiments' / 'results'
PILOTS = {'static': 'Static environment · 5 seeds',
          'failure-and-flood': 'Failure + flood + outage · 5 seeds'}


def browser_result(result):
    return {k: v for k, v in result.items() if k not in ('scenarios', 'runs')} | {
        'runs': [{k: v for k, v in run.items() if k != 'samples'} for run in result['runs']]}


def result_csv(result):
    columns = ['policy', 'seed', 'repetition', 'scenario_id', 'success', 'status',
               'completion_ticks', 'restricted_completion_ticks', 'coverage', 'survivors',
               'survivors_total', 'distance', 'duplicate_exploration', 'messages',
               'communication_bytes', 'communication_overhead_bytes_per_move', 'reassignment_count',
               'peer_completed_tasks', 'unresolved_failure_tasks', 'mean_restricted_resolution_ticks']
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, columns, extrasaction='ignore')
    writer.writeheader()
    for run in result['runs']:
        eligible = [r for r in run['recoveries'] if r['sector'] and r['applied']]
        writer.writerow({**run,
            'reassignment_count': sum(r['outcome'] == 'reassigned' for r in eligible),
            'peer_completed_tasks': sum(r['outcome'] == 'completed_by_peer' for r in eligible),
            'unresolved_failure_tasks': sum(r['censored'] for r in eligible),
            'mean_restricted_resolution_ticks': statistics.mean(r['restricted_delay'] for r in eligible) if eligible else None})
    return stream.getvalue()


class ExperimentService:
    def __init__(self):
        self.task = None
        self.job = None
        self.result = None
        self.results = {}

    def catalog(self):
        return [{'id': key, 'label': label} for key, label in PILOTS.items()
                if (RESULT_ROOT / key / 'results.json').is_file()]

    def get_result(self, identifier):
        if identifier in self.results:
            return self.results[identifier]
        if identifier not in PILOTS:
            raise KeyError(identifier)
        return json.loads((RESULT_ROOT / identifier / 'results.json').read_text())

    def start(self, payload):
        if self.task and not self.task.done():
            raise RuntimeError('An experiment is already running')
        fields = payload['scenario'].copy()
        fields.pop('strategy', None)
        events, failures = (), ()
        if payload['environment'] == 'failure-and-flood':
            if fields['drone_count'] < 3:
                raise ValueError('The failure scenario requires at least three drones')
            events = ({'kind': 'FLOOD', 'tick': 10, 'x': 2, 'y': 2, 'radius': 2},
                      {'kind': 'PRIORITY', 'tick': 15, 'sector': 'S01', 'priority': 3},
                      {'kind': 'DISCONNECT', 'tick': 20, 'drone': 'D02'},
                      {'kind': 'RESTORE', 'tick': 35, 'drone': 'D02'})
            failures = ({'tick': 8, 'drone': 'D03'},)
        config = ExperimentConfig(scenario=ScenarioConfig(**fields), seeds=tuple(payload['seeds']),
                                  max_steps=payload['max_steps'], repetitions=payload['repetitions'],
                                  events=events, failures=failures)
        self.result = None
        self.job = {'id': uuid4().hex, 'status': 'running', 'completed': 0,
                    'total': len(config.seeds) * config.repetitions * 4, 'error': None}
        self.task = asyncio.create_task(self.execute(config))
        return self.job.copy()

    async def execute(self, config):
        def progress(completed):
            self.job = {**self.job, 'completed': completed}
        try:
            self.result = await asyncio.to_thread(run_experiment, config, progress=progress)
            self.results[self.job['id']] = self.result
            while len(self.results) > 3:
                self.results.pop(next(iter(self.results)))
            self.job = {**self.job, 'status': 'complete'}
        except Exception as error:
            self.job = {**self.job, 'status': 'error', 'error': str(error)}

    async def close(self):
        if self.task:
            await self.task
