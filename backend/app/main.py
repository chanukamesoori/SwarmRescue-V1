import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from .experiments.service import ExperimentService, browser_result, result_csv
from fastapi.middleware.cors import CORSMiddleware
from .controller import RunController
from .simulation.environment_events import EnvironmentEvent
from .schemas import PlayRequest, ScenarioRequest, StepRequest, ExperimentRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.controller = RunController()
    app.state.experiments = ExperimentService()
    await app.state.controller.start()
    yield
    await app.state.controller.close()
    await app.state.experiments.close()


app = FastAPI(title='SwarmRescue', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'],
                   allow_methods=['GET', 'POST'], allow_headers=['Content-Type'])


@app.get('/api/health')
async def health():
    return {'status': 'ok', 'service': 'SwarmRescue', 'version': 1}


@app.get('/api/simulation/snapshot')
async def snapshot(debug: bool = False):
    async with app.state.controller.lock:
        return app.state.controller.snapshot(debug)


@app.get('/api/simulation/export')
async def export():
    async with app.state.controller.lock:
        data = app.state.controller.simulation.export()
        data['strategy'] = app.state.controller.strategy
        return data


@app.post('/api/simulation/reset')
async def reset(config: ScenarioRequest):
    return await app.state.controller.command('reset', config.model_dump())


@app.post('/api/simulation/events')
async def schedule_event(event: EnvironmentEvent):
    try:
        return await app.state.controller.command('event', event.model_dump(exclude_none=True))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@app.post('/api/simulation/step')
async def step(request: StepRequest):
    return await app.state.controller.command('step', request.model_dump())


@app.post('/api/simulation/play')
async def play(request: PlayRequest):
    return await app.state.controller.command('play', request.model_dump())


@app.post('/api/simulation/pause')
async def pause():
    return await app.state.controller.command('pause')


@app.post('/api/simulation/speed')
async def speed(request: PlayRequest):
    return await app.state.controller.command('speed', request.model_dump())


@app.post('/api/simulation/drones/{drone_id}/disable')
async def disable(drone_id: str):
    try:
        return await app.state.controller.command('disable', {'id': drone_id})
    except KeyError:
        raise HTTPException(status_code=404, detail=f'Unknown drone: {drone_id}') from None


@app.get('/api/experiments')
async def experiment_catalog():
    return {'catalog': app.state.experiments.catalog(), 'job': app.state.experiments.job}


@app.post('/api/experiments', status_code=202)
async def start_experiment(request: ExperimentRequest):
    try:
        return app.state.experiments.start(request.model_dump())
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@app.get('/api/experiments/{identifier}')
async def experiment_result(identifier: str):
    try:
        return browser_result(app.state.experiments.get_result(identifier))
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, 'Experiment result is unavailable') from None


@app.get('/api/experiments/{identifier}/csv')
async def experiment_csv(identifier: str):
    try:
        text = result_csv(app.state.experiments.get_result(identifier))
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, 'Experiment result is unavailable') from None
    return Response(text, media_type='text/csv', headers={
        'Content-Disposition': f'attachment; filename="swarmrescue-{identifier}.csv"'})


@app.websocket('/ws/simulation')
async def stream(ws: WebSocket, debug: bool = False):
    origin = ws.headers.get('origin')
    if origin and origin not in ('http://localhost:5173', 'http://127.0.0.1:5173',
                                  'http://localhost:8000', 'http://127.0.0.1:8000'):
        await ws.close(code=1008)
        return
    await ws.accept()
    controller = app.state.controller
    queue = asyncio.Queue(maxsize=1)
    controller.clients[queue] = debug
    state = controller.snapshot(debug)
    await ws.send_json({'type': 'snapshot', 'version': 1, 'tick': state['tick'], 'payload': state})

    async def send():
        while True:
            await ws.send_json(await queue.get())

    async def receive():
        while True:
            await ws.receive_text()

    tasks = [asyncio.create_task(send()), asyncio.create_task(receive())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        controller.clients.pop(queue, None)
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                await task
