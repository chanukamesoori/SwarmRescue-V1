import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from .controller import RunController
from .schemas import PlayRequest, ScenarioRequest, StepRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.controller = RunController()
    await app.state.controller.start()
    yield
    await app.state.controller.close()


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
        return app.state.controller.simulation.export()


@app.post('/api/simulation/reset')
async def reset(config: ScenarioRequest):
    return await app.state.controller.command('reset', config.model_dump())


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
