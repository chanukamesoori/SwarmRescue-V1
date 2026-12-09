import pytest
from app.simulation.environment_events import EnvironmentEvent
from app.simulation.scheduler import Simulation
from app.simulation.models import ScenarioConfig
from app.simulation.messages import Kind


def schedule(s, kind, tick=None, **fields):
    return s.schedule_event(EnvironmentEvent(kind=kind, tick=tick or s.tick + 1, **fields))


def test_schedule_order_validation_and_repeatability():
    a, b = Simulation(), Simulation()
    for s in (a, b):
        schedule(s, 'FLOOD', 3, x=0, y=0, radius=2)
        schedule(s, 'PRIORITY', 2, sector='S01', priority=5)
        schedule(s, 'BLOCK', 3, x=1, y=1)
        with pytest.raises(ValueError):
            schedule(s, 'BLOCK', 0, x=90, y=0)
    for _ in range(10):
        a.step()
        b.step()
        assert a.snapshot(True) == b.snapshot(True)
    assert [e['id'] for e in a.events.log] == [2, 1, 3]
    assert a.sectors['S01'].priority == 5


def test_hidden_flood_obstacle_and_validated_survivor_report():
    s = Simulation()
    d = s.drones['D01']
    schedule(s, 'FLOOD', x=0, y=0, radius=2)
    schedule(s, 'BLOCK', x=0, y=0)
    schedule(s, 'SURVIVOR_REPORT', x=1, y=0)
    s.step()
    assert (0, 0) in s.world.blocked
    assert len(s.world.flooded) == 6
    assert s.snapshot()['flooded'] == []
    assert (0, 0) not in d.known_map
    assert 'x' not in s.snapshot()['environment']['events'][0]
    assert (1, 0) in d.seen_survivors
    assert s.metrics()['survivors_total'] == 9


def test_block_occupied_or_survivor_cell_rejected_without_partial_change():
    s = Simulation()
    cell = s.drones['D01'].position
    schedule(s, 'BLOCK', x=cell[0], y=cell[1])
    survivor = next(iter(s.world.survivors))
    schedule(s, 'BLOCK', x=survivor[0], y=survivor[1])
    s.step()
    assert [e['status'] for e in s.events.log] == ['REJECTED', 'REJECTED']
    assert cell in s.world.free and survivor in s.world.free


def test_changed_sensed_obstacle_rebroadcast_and_bdi_replans():
    s = Simulation(ScenarioConfig(size=12, drone_count=1, obstacle_fraction=0))
    s.step()
    d = s.drones['D01']
    next_cell = d.reasoner.commitment.path[0]
    previous = d.position
    schedule(s, 'BLOCK', x=next_cell[0], y=next_cell[1])
    s.step()
    assert d.position == previous  # world rejects optimistic old plan
    assert d.known_map[next_cell] == 'no_fly'
    assert d.reasoner.commitment.path is None or next_cell not in d.reasoner.commitment.path
    assert any(m.performative == Kind.INFORM_MAP and any(
        (c['x'], c['y']) == next_cell and c['terrain'] == 'no_fly'
        for c in m.payload['cells']) for m in s.bus.log)
    for _ in range(40):
        s.step()
        assert d.position not in s.world.blocked


def test_outage_continues_local_search_and_restoration_reconciles_contracts():
    s = Simulation(ScenarioConfig(size=12))
    s.step()
    drone = next(d for d in s.drones.values() if d.assigned_sector)
    original = drone.position
    schedule(s, 'DISCONNECT', drone=drone.id)
    for _ in range(12):
        s.step()
        s.assert_invariants()
    assert not drone.connected and drone.position != original
    inbox_size = len(drone.inbox)
    s.step()
    assert len(drone.inbox) == inbox_size
    schedule(s, 'RESTORE', drone=drone.id)
    s.step()
    assert drone.connected
    s.assert_invariants()
    assert not s.bus.deferred.get(drone.id)
    for _ in range(250):
        if s.terminal:
            break
        s.step()
    assert s.metrics()['coverage'] == 100


def test_completed_run_waits_for_future_events_and_metrics_are_honest():
    s = Simulation()
    schedule(s, 'FLOOD', 155, x=0, y=0)
    for _ in range(148):
        s.step()
    assert not s.terminal
    for _ in range(7):
        s.step()
    if not s.terminal:
        s.step()
    assert s.terminal and s.events.log[0]['tick'] == 155
    assert s.metrics()['coverage'] == s.metrics()['current_coverage'] == 100


def test_fragmentation_reports_unreachable_instead_of_false_completion():
    s = Simulation(ScenarioConfig(size=12, drone_count=1, obstacle_fraction=0))
    for x in range(12):
        schedule(s, 'BLOCK', x=x, y=5)
        schedule(s, 'BLOCK', x=x, y=6)
    # Avoid survivor-cell protection in this synthetic topology test.
    s.world.survivors.clear()
    for _ in range(300):
        if s.terminal:
            break
        s.step()
    assert s.terminal
    assert s.metrics()['coverage'] < 100
    assert any(sector.state == 'UNREACHABLE' for sector in s.sectors.values())


def test_complete_sector_reopens_on_received_changed_observation():
    from app.simulation.agents import SectorAgent
    from app.simulation.messages import MessageBus
    sector = SectorAgent('S01', {(0, 0), (1, 0)})
    bus = MessageBus()
    sector.known = {(0, 0): 'free', (1, 0): 'free'}
    sector.state = 'COMPLETE'
    sector.receive(bus.send(5, 'D01', 'S01', Kind.INFORM_MAP,
                            {'cells': [{'x': 0, 'y': 0, 'terrain': 'no_fly'}]}))
    sector.update(5, bus)
    assert sector.state == 'OPEN'
    assert sector.resurvey_since == 5


def test_newer_global_observation_wins_over_drone_iteration_order():
    s = Simulation()
    a, b = list(s.drones.values())[:2]
    a.beliefs.update({(0, 0): 'no_fly'}, 5, a.id, True)
    b.beliefs.update({(0, 0): 'free'}, 1, b.id, True)
    assert s.observed[(0, 0)] == 'no_fly'


def test_outage_public_report_delivered_on_restore_with_no_online_peer():
    s = Simulation(ScenarioConfig(drone_count=1))
    schedule(s, 'DISCONNECT', 1, drone='D01')
    schedule(s, 'SURVIVOR_REPORT', 2, x=0, y=0)
    schedule(s, 'RESTORE', 3, drone='D01')
    s.step()
    s.step()
    assert (0, 0) not in s.drones['D01'].seen_survivors
    s.step()
    assert (0, 0) in s.drones['D01'].seen_survivors
