import pytest
from app.simulation.agents import DroneAgent, SectorAgent
from app.simulation.messages import Kind, MessageBus
from app.simulation.models import ScenarioConfig
from app.simulation.navigation import path_to_observation, sensing_cells
from app.simulation.scheduler import Simulation


def small(**kwargs):
    return Simulation(ScenarioConfig(size=12, **kwargs))


def test_deterministic_complete_run_with_failure():
    a, b = small(), small()
    for tick in range(300):
        if tick == 8:
            a.disable('D01')
            b.disable('D01')
        a.step()
        b.step()
        assert a.snapshot(debug=True) == b.snapshot(debug=True)
        if a.terminal:
            break
    assert a.metrics()['coverage'] == 100
    assert a.metrics()['survivors_found'] == 8
    assert all(s.state == 'COMPLETE' for s in a.sectors.values())


def test_initial_observations_are_local_and_hidden_survivors_absent():
    s = Simulation()
    for drone in s.drones.values():
        assert set(drone.known_map) == set(sensing_cells(drone.position, s.config.size))
        assert drone.seen_survivors <= set(drone.known_map)
        assert not hasattr(drone, 'world')
    assert 'truth' not in s.snapshot()
    assert s.snapshot()['survivors'] == []
    assert len(s.snapshot(debug=True)['truth']['survivors']) == 8


def test_knowledge_requires_sensing_or_delivered_reports():
    s = small()
    before = [set(d.known_map) for d in s.drones.values()]
    s.step()
    for drone, initial in zip(s.drones.values(), before):
        reports = set()
        for message in drone.inbox:
            if message.performative == Kind.INFORM_MAP:
                reports |= {(c['x'], c['y']) for c in message.payload['cells']}
        assert set(drone.known_map) <= initial | reports | set(sensing_cells(drone.position, 12))


def test_cnp_real_sequence_single_bid_and_unique_ownership():
    s = small()
    s.step()
    messages = list(s.bus.log)
    for award in (m for m in messages if m.performative == Kind.ACCEPT_PROPOSAL):
        call = next(m for m in messages if m.performative == Kind.CFP and m.auction_id == award.auction_id)
        bid = next(m for m in messages if m.performative == Kind.PROPOSE and
                   m.auction_id == award.auction_id and m.sender == award.recipient)
        assert call.id < bid.id < award.id
    assert any(m.performative == Kind.REFUSE for m in messages)
    assert any(m.performative == Kind.REJECT_PROPOSAL for m in messages)
    bids = [m.sender for m in messages if m.performative == Kind.PROPOSE]
    assert len(bids) == len(set(bids))
    for _ in range(100):
        s.step()
        s.assert_invariants()


def test_bid_is_private_utility_and_position_dependent():
    sector = SectorAgent('S01', {(x, y) for x in range(4) for y in range(4)})
    bus = MessageBus()
    sector.advertise(1, bus, True)
    call = bus.log[-1]
    near, far = DroneAgent('A', (1, 1), 12), DroneAgent('B', (11, 11), 12)
    assert near.evaluate(call)[0] > far.evaluate(call)[0]
    near.known_map = {p: 'free' for p in sector.cells}
    assert near.evaluate(call)[0] == pytest.approx(30 - 1.2)


def test_stale_bid_does_not_win():
    bus = MessageBus()
    sector = SectorAgent('S01', {(0, 0)})
    sector.advertise(1, bus, True)
    stale = bus.send(1, 'D01', 'S01', Kind.PROPOSE, {'utility': 1000}, 'S01:old')
    sector.receive(stale)
    sector.resolve(1, bus)
    assert sector.owner is None
    assert sector.state == 'OPEN'


def test_navigation_optimism_blocked_detour_and_unreachable():
    assert path_to_observation((0, 0), {(4, 0)}, {}, 5)
    wall = {(1, y): 'no_fly' for y in range(5)}
    assert path_to_observation((0, 0), {(4, 0)}, wall, 5) is None
    del wall[(1, 4)]
    path = path_to_observation((0, 0), {(4, 0)}, wall, 5)
    assert (1, 4) in path
    assert all(cell not in wall for cell in path)


def test_navigation_never_teleports_or_crosses_obstacles():
    s = small(obstacle_fraction=0.3)
    for _ in range(200):
        before = {d.id: d.position for d in s.drones.values()}
        s.step()
        for d in s.drones.values():
            assert d.position in s.world.free
            assert sum(abs(a - b) for a, b in zip(before[d.id], d.position)) <= 1
        if s.terminal:
            break
    assert s.metrics()['coverage'] == 100


def test_survivor_discovery_and_message_are_real():
    s = small(drone_count=1)
    drone = s.drones['D01']
    target = (drone.position[0], drone.position[1] - 1)
    s.world.survivors = {target}
    assert target not in drone.seen_survivors
    drone.sense(*s.world.observe(drone.position), s.tick, s.bus)
    assert target in drone.seen_survivors
    assert any(m.performative == Kind.INFORM_SURVIVOR and tuple(m.payload['position']) == target
               for m in s.bus.log)


def test_failure_stops_drone_releases_and_reauctions_task():
    s = Simulation()
    s.step()
    failed = next(d for d in s.drones.values() if d.assigned_sector)
    task, position = failed.assigned_sector, failed.position
    s.disable(failed.id)
    assert s.sectors[task].owner is None
    for _ in range(400):
        s.step()
        assert failed.position == position
        if s.sectors[task].recoveries:
            break
    assert s.sectors[task].recoveries[0]['replacement'] != failed.id
    messages = list(s.bus.log)
    failure = next(m for m in messages if m.performative == Kind.FAILURE)
    assert any(m.id > failure.id and m.performative == Kind.CFP and m.sender == task for m in messages)
    assert any(m.id > failure.id and m.performative == Kind.ACCEPT_PROPOSAL and m.sender == task for m in messages)


@pytest.mark.parametrize('count', [0, 5])
def test_zero_active_agents_is_safe(count):
    s = small(drone_count=count)
    for drone_id in s.drones:
        s.disable(drone_id)
    positions = [d.position for d in s.drones.values()]
    for _ in range(10):
        s.step()
    assert s.terminal
    assert positions == [d.position for d in s.drones.values()]
    assert all(sector.owner is None for sector in s.sectors.values())


def test_unreachable_report_is_not_false_completion():
    bus = MessageBus()
    d = DroneAgent('D01', (0, 0), 12)
    s = SectorAgent('S01', {(10, 10)})
    d.assigned_sector, d.assigned_cells = s.id, s.cells
    s.owner, s.state = d.id, 'ASSIGNED'
    d.known_map = {(1, y): 'no_fly' for y in range(12)}
    assert d.choose_action(1, bus) is None
    bus.deliver({s.id: s})
    s.update(2, bus)
    assert s.state == 'UNREACHABLE'
    assert s.owner is None


def test_messages_immutable_and_bounded():
    bus = MessageBus()
    payload = {'reason': 'original'}
    message = bus.send(0, 'a', 'b', Kind.REFUSE, payload)
    payload['reason'] = 'changed'
    message.payload['reason'] = 'changed again'
    assert message.payload['reason'] == 'original'
    for _ in range(4010):
        bus.send(0, 'a', 'b', Kind.REFUSE, {})
    assert len(bus.log) == 4000
    assert bus.count == 4011


@pytest.mark.parametrize('seed,drones,density', [(42, 5, 0.1), (17, 1, 0.35), (9, 12, 0)])
def test_default_size_completes_without_stalled_search(seed, drones, density):
    s = Simulation(ScenarioConfig(seed=seed, drone_count=drones, obstacle_fraction=density))
    for _ in range(1500):
        if s.terminal:
            break
        s.step()
    assert s.terminal
    assert s.metrics()['coverage'] == 100
    assert s.found == s.world.survivors
    assert all(sector.state == 'COMPLETE' for sector in s.sectors.values())


def test_navigation_decision_cannot_depend_on_unobserved_truth():
    a, b = small(), small()
    a.step()
    b.step()
    # Change only hidden truth in the second world; identical beliefs must still
    # produce identical independently chosen actions (world validation is later).
    hidden = b.world.cells - b.observed.keys()
    b.world.blocked ^= hidden
    b.world.survivors = hidden
    for drone_id in a.drones:
        assert a.drones[drone_id].choose_action(2, a.bus) == b.drones[drone_id].choose_action(2, b.bus)


def test_snapshot_intention_uses_post_movement_beliefs():
    s = Simulation()
    s.step()
    planned = 0
    for d in s.drones.values():
        if d.active and d.assigned_sector:
            path = path_to_observation(d.position, d.assigned_cells - d.known_map.keys(), d.known_map, d.size)
            if path:
                assert f'Next planned step: {path[0]}' in d.intention
                assert path[0] != d.position
                planned += 1
    assert planned > 0
