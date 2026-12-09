import time
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_api_commands_and_validation(client):
    assert client.get('/api/health').json()['status'] == 'ok'
    assert client.post('/api/simulation/reset', json={'size': 1}).status_code == 422
    assert client.post('/api/simulation/step', json={'count': 2}).status_code == 422
    assert client.post('/api/simulation/play', json={'speed': 8}).status_code == 422
    assert client.post('/api/simulation/drones/missing/disable').status_code == 404
    initial = client.post('/api/simulation/reset', json={'size': 12}).json()
    assert initial['tick'] == 0
    assert 'truth' not in initial
    state = client.post('/api/simulation/step', json={'count': 10}).json()
    assert state['tick'] == 10
    assert not state['playing']
    client.post('/api/simulation/drones/D01/disable')
    state = client.get('/api/simulation/snapshot').json()
    assert not state['drones'][0]['active']
    assert 'truth' in client.get('/api/simulation/snapshot?debug=true').json()
    assert 'retention' in client.get('/api/simulation/export').json()


def test_websocket_publishes_actual_commands(client):
    with client.websocket_connect('/ws/simulation') as ws:
        initial = ws.receive_json()
        assert initial['type'] == 'snapshot'
        assert 'truth' not in initial['payload']
        client.post('/api/simulation/step', json={'count': 1})
        updated = ws.receive_json()
        assert updated['tick'] == 1
        assert updated['payload']['metrics']['messages'] > initial['payload']['metrics']['messages']
    assert not app.state.controller.clients


def test_one_play_loop_pause_and_reset(client):
    client.post('/api/simulation/reset', json={'size': 12, 'tick_ms': 50})
    task = app.state.controller.task
    client.post('/api/simulation/play', json={'speed': 2})
    client.post('/api/simulation/play', json={'speed': 4})
    assert app.state.controller.task is task
    time.sleep(0.12)
    paused = client.post('/api/simulation/pause').json()
    assert paused['tick'] > 0
    time.sleep(0.08)
    assert client.get('/api/simulation/snapshot').json()['tick'] == paused['tick']
    reset = client.post('/api/simulation/reset', json={'size': 12}).json()
    assert reset['tick'] == 0 and not reset['playing']
    assert reset['run_id'] != paused['run_id']


def test_speed_change_preserves_pause_and_validates_input(client):
    client.post('/api/simulation/reset', json={'size': 12, 'tick_ms': 50})
    changed = client.post('/api/simulation/speed', json={'speed': 4}).json()
    assert changed['speed'] == 4 and not changed['playing']
    time.sleep(0.08)
    assert client.get('/api/simulation/snapshot').json()['tick'] == 0
    assert client.post('/api/simulation/speed', json={'speed': 3}).status_code == 422


def test_debug_websocket_is_explicit_and_untrusted_origins_rejected(client):
    from starlette.websockets import WebSocketDisconnect
    with client.websocket_connect('/ws/simulation?debug=true') as ws:
        assert 'truth' in ws.receive_json()['payload']
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('/ws/simulation', headers={'origin': 'https://untrusted.example'}):
            pass


def test_bdi_snapshot_matches_stream_and_releases_on_failure(client):
    with client.websocket_connect('/ws/simulation') as ws:
        ws.receive_json()
        state = client.post('/api/simulation/step', json={'count': 1}).json()
        streamed = ws.receive_json()['payload']
        drone = next(d for d in state['drones'] if d['assigned_sector'])
        peer = next(d for d in streamed['drones'] if d['id'] == drone['id'])
        assert peer['bdi'] == drone['bdi']
        assert drone['bdi']['intention']['sector'] == drone['assigned_sector']
        client.post(f"/api/simulation/drones/{drone['id']}/disable")
        disabled = next(d for d in ws.receive_json()['payload']['drones'] if d['id'] == drone['id'])
        assert disabled['bdi']['intention']['sector'] is None
        assert disabled['bdi']['intention']['path'] == []


def test_environment_event_api_validation_and_execution(client):
    client.post('/api/simulation/reset', json={})
    assert client.post('/api/simulation/events', json={'kind': 'BLOCK', 'tick': 0, 'x': 0, 'y': 0}).status_code == 422
    assert client.post('/api/simulation/events', json={'kind': 'BLOCK', 'tick': 1, 'x': 99, 'y': 0}).status_code == 422
    assert client.post('/api/simulation/events', json={'kind': 'RESTORE', 'tick': 1, 'drone': 'missing'}).status_code == 422
    for kind in ('DISCONNECT', 'RESTORE'):
        response = client.post('/api/simulation/events', json={'kind': kind, 'tick': 1 if kind == 'DISCONNECT' else 2, 'drone': 'D01'})
        assert response.status_code == 200
    state = client.post('/api/simulation/step', json={'count': 1}).json()
    assert state['drones'][0]['connected'] is False
    state = client.post('/api/simulation/step', json={'count': 1}).json()
    assert state['drones'][0]['connected'] is True
    assert [e['status'] for e in state['environment']['events']] == ['APPLIED', 'APPLIED']


@pytest.mark.parametrize('strategy', ['independent', 'centralized', 'fixed', 'adaptive'])
def test_research_strategy_reset_is_authoritative_and_exported(client, strategy):
    response = client.post('/api/simulation/reset', json={'size': 12, 'strategy': strategy})
    assert response.status_code == 200
    assert response.json()['config']['strategy'] == strategy
    state = client.post('/api/simulation/step', json={'count': 10}).json()
    assert state['strategy'] == strategy
    assert state['metrics']['distance'] > 0
    if strategy == 'adaptive':
        assert 'Adaptive adjustment' in next(d for d in state['drones'] if d['last_utility'] is not None)['bid_reason']
    assert client.get('/api/simulation/export').json()['strategy'] == strategy
    assert client.post('/api/simulation/reset', json={'strategy': 'invalid'}).status_code == 422


def test_research_catalog_results_job_and_csv(client):
    import csv
    import io
    catalog = client.get('/api/experiments').json()['catalog']
    assert any(item['id'] == 'static' for item in catalog)
    pilot = client.get('/api/experiments/static').json()
    assert set(pilot['summary']) == {'independent', 'centralized', 'fixed', 'adaptive'}
    assert 'scenarios' not in pilot
    assert all('samples' not in run for run in pilot['runs'])
    response = client.get('/api/experiments/static/csv')
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == len(pilot['runs'])
    assert 'attachment' in response.headers['content-disposition']
    assert client.get('/api/experiments/missing').status_code == 404
    assert client.post('/api/experiments', json={'seeds': [42, 42]}).status_code == 422
    assert client.post('/api/experiments', json={'environment': 'failure-and-flood', 'scenario': {'drone_count': 1}}).status_code == 422
    before = client.get('/api/simulation/snapshot').json()
    started = client.post('/api/experiments', json={'scenario': {'size': 12}, 'seeds': [42], 'max_steps': 1})
    assert started.status_code == 202
    for _ in range(200):
        job = client.get('/api/experiments').json()['job']
        if job['status'] != 'running':
            break
        time.sleep(.025)
    assert job['status'] == 'complete' and job['completed'] == 4
    measured = client.get(f"/api/experiments/{job['id']}").json()
    assert len(measured['runs']) == 4
    assert all(not row['success'] for row in measured['runs'])
    assert client.get('/api/simulation/snapshot').json()['tick'] == before['tick']
    assert client.get(f"/api/experiments/{job['id']}/csv").status_code == 200


def test_live_adaptive_failure_recovery_preserves_stopped_drone(client):
    client.post('/api/simulation/reset', json={'strategy': 'adaptive'})
    state = client.post('/api/simulation/step', json={'count': 1}).json()
    failed = next(d for d in state['drones'] if d['assigned_sector'])
    client.post(f"/api/simulation/drones/{failed['id']}/disable")
    for _ in range(40):
        state = client.post('/api/simulation/step', json={'count': 10}).json()
        stopped = next(d for d in state['drones'] if d['id'] == failed['id'])
        assert stopped['position'] == failed['position'] and not stopped['active']
        if any(r['sector'] == failed['assigned_sector'] for r in state['metrics']['recoveries']):
            break
    assert any(r['sector'] == failed['assigned_sector'] and r['replacement'] != failed['id']
               for r in state['metrics']['recoveries'])
