import asyncio
from contextlib import suppress
from uuid import uuid4
from .simulation.scheduler import Simulation
from .simulation.models import ScenarioConfig
from .experiments.policies import create_simulation


class RunController:
    """One lock, one clock task, bounded per-client queues; slow clients skip frames."""

    def __init__(self):
        self.strategy = 'fixed'
        self.simulation = Simulation()
        self.lock = asyncio.Lock()
        self.wake = asyncio.Event()
        self.playing = False
        self.speed = 1
        self.run_id = uuid4().hex
        self.revision = 0
        self.clients: dict[asyncio.Queue, bool] = {}
        self.task: asyncio.Task | None = None

    def snapshot(self, debug=False):
        return {**self.simulation.snapshot(debug), 'playing': self.playing,
                'config': {**self.simulation.config.to_dict(), 'strategy': self.strategy},
                'strategy': self.strategy, 'speed': self.speed, 'run_id': self.run_id, 'revision': self.revision}

    def publish(self):
        self.revision += 1
        cache = {}
        for queue, debug in self.clients.items():
            if debug not in cache:
                state = self.snapshot(debug)
                cache[debug] = {'type': 'snapshot', 'version': 1, 'tick': state['tick'], 'payload': state}
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(cache[debug])

    async def command(self, action, payload=None):
        async with self.lock:
            if action == 'reset':
                self.playing = False
                fields = payload.copy()
                strategy = fields.pop('strategy', 'fixed')
                simulation = create_simulation(strategy, ScenarioConfig(**fields))
                self.strategy, self.simulation = strategy, simulation
                self.run_id = uuid4().hex
            elif action == 'event':
                from .simulation.environment_events import EnvironmentEvent
                self.simulation.schedule_event(EnvironmentEvent(**payload))
            elif action == 'step':
                self.playing = False
                for _ in range(payload['count']):
                    if not self.simulation.terminal:
                        self.simulation.step()
            elif action == 'play':
                self.speed = payload['speed']
                self.playing = not self.simulation.terminal
            elif action == 'speed':
                self.speed = payload['speed']
            elif action == 'pause':
                self.playing = False
            elif action == 'disable':
                self.simulation.disable(payload['id'])
                if self.simulation.terminal:
                    self.playing = False
            self.wake.set()
            self.publish()
            return self.snapshot()

    async def clock(self):
        while True:
            self.wake.clear()
            try:
                await asyncio.wait_for(self.wake.wait(),
                                       timeout=self.simulation.config.tick_ms / 1000 / self.speed)
                continue  # A command changed timing; start a fresh interval.
            except TimeoutError:
                pass
            async with self.lock:
                if self.playing:
                    self.simulation.step()
                    if self.simulation.terminal:
                        self.playing = False
                    self.publish()

    async def start(self):
        self.task = asyncio.create_task(self.clock())

    async def close(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
