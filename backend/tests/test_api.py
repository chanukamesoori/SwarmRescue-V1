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
