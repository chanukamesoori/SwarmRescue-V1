from app.simulation.agents import DroneAgent
from app.simulation.messages import Kind, MessageBus
from app.simulation.scheduler import Simulation


def report(bus, d, cell, terrain, tick, sender='D09'):
    d.receive(bus.send(tick, sender, d.id, Kind.INFORM_MAP,
                       {'cells': [{'x': cell[0], 'y': cell[1], 'terrain': terrain}]}))


def test_conflicting_map_evidence_uses_observation_time_and_local_tie_break():
    bus = MessageBus()
    drone = DroneAgent('D01', (0, 0), 12)
    cell = (1, 0)
    report(bus, drone, cell, 'no_fly', 2)
    drone.sense({cell: 'free'}, set(), 2, bus)
    revision = drone.beliefs.revision
    report(bus, drone, cell, 'no_fly', 2)
    report(bus, drone, cell, 'no_fly', 1)
    assert drone.known_map == {cell: 'free'}
    assert drone.beliefs.revision == revision
    assert not drone.to_dict()['bdi']['conflicts'][-1]['accepted']
    report(bus, drone, cell, 'no_fly', 3)
    assert drone.known_map[cell] == 'no_fly'
    assert drone.beliefs.revision == revision + 1


def test_goal_priorities_drive_actual_recovery_bid_and_respect_commitment():
    bus = MessageBus()
    d = DroneAgent('D01', (0, 0), 12)
    d.receive(bus.send(1, 'SYSTEM', '*', Kind.FAILURE, {'sector': 'S02'}))

    def advertise(tick):
        for sector, cell in [('S01', [0, 0]), ('S02', [10, 10])]:
            d.receive(bus.send(tick, sector, '*', Kind.CFP, {
                'deadline': tick, 'cells': [cell], 'center': cell, 'priority': 1,
                'recovery': sector == 'S02'}, f'{sector}:{tick}'))

    advertise(2)
    d.propose(2, bus)
    proposal = next(m for m in bus.log if m.performative == Kind.PROPOSE)
    assert proposal.recipient == 'S02'
    assert d.reasoner.commitment.goal == 'ASSIST_PEER'
    assert d.choose_action(2, bus) is None  # no award yet
    d.receive(bus.send(2, 'S02', d.id, Kind.ACCEPT_PROPOSAL,
                       {'sector': 'S02', 'cells': [[10, 10]], 'reason': 'winner'}, proposal.auction_id))
    advertise(3)
    d.propose(3, bus)
    assert all(m.performative != Kind.PROPOSE for m in bus.log if m.tick == 3)
    assert d.choose_action(3, bus) is not None
    assert d.reasoner.commitment.goal == 'EXPLORE'


def test_rejected_step_and_peer_correction_replan_same_commitment():
    bus = MessageBus()
    d = DroneAgent('D01', (0, 0), 12)
    d.assigned_sector, d.assigned_cells = 'S01', {(7, 0)}
    step = d.choose_action(1, bus)
    original = d.reasoner.commitment.id
    assert step == (1, 0)
    d.movement_result(1, step, False)
    assert d.position == (0, 0) and d.distance == 0
    report(bus, d, step, 'no_fly', 2)
    assert d.choose_action(2, bus) == (0, 1)
    assert d.reasoner.commitment.id == original
    assert step not in d.reasoner.commitment.path
    assert d.known_map == {step: 'no_fly'}
    d.stop(3)
    assert d.choose_action(4, bus) is None
    assert d.to_dict()['bdi']['intention']['goal'] == 'PRESERVE_AVAILABILITY'


def test_default_trace_and_partial_observability_with_bdi():
    s = Simulation()
    before = s.snapshot()
    assert all(len(d['known_map']) <= 9 and d['seen_survivors'] == [] for d in before['drones'])
    s.step()
    assigned = next(d for d in s.snapshot()['drones'] if d['assigned_sector'])
    bdi = assigned['bdi']
    assert bdi['intention']['sector'] == assigned['assigned_sector']
    assert set(e['stage'] for e in bdi['cycle']) >= {
        'update_beliefs', 'evaluate_goals', 'select_intention', 'plan', 'act', 'observe', 'reconsider'}
    while not s.terminal and s.tick < 200:
        s.step()
    assert (s.tick, len(s.found), s.metrics()['messages'], s.metrics()['distance']) == (148, 8, 733, 529)
