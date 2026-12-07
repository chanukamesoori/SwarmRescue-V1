# SwarmRescue

A locally runnable, synthetic search-and-rescue **multi-agent simulation**. Five
virtual drones negotiate with nine sector agents, explore a partially observed
grid, share real sensor reports, locate hidden survivors, and reauction unfinished
tasks when an agent fails.

React + TypeScript + Vite + Tailwind + React Konva + Recharts provide the dashboard.
FastAPI owns the simulation and streams state over WebSockets. Agent reasoning,
message passing and navigation are pure Python and independently testable.

## Requirements

Python 3.11+ and Node.js 22.12+ with npm. Validated in this workspace using Python
3.14.4 and Node 22.22.1 on Linux. Dependencies require an internet connection for
installation; the running application uses no external service or paid API.

## Ubuntu / Linux

Run from the repository root (quote the path because it contains spaces):

```bash
cd '/home/chanuka/Desktop/mas-asoka sir/SwarmRescue'
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-lock.txt
npm --prefix frontend ci
bash scripts/run-dev.sh
```

Open **http://127.0.0.1:5173**. The script starts both services; Ctrl+C stops them.
Alternatively, run two terminals from the repository root:

```bash
# Terminal 1
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2
npm --prefix frontend run dev
```

## Windows PowerShell

Run from the cloned/copied repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-lock.txt
npm --prefix frontend ci
.\scripts\run-dev.ps1
```

If local script execution is disabled, use separate terminals directly:

```powershell
# Terminal 1
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2
npm --prefix frontend run dev
```

Windows commands are provided but have not been executed on Windows. The lockfile
omits uvloop there with a platform marker. `backend/requirements.txt` records the
supported direct dependency ranges; `requirements-lock.txt` records the validated
installed versions. Frontend dependencies are locked by `package-lock.json`.

## Use the simulation

Defaults are seed **42**, **30×30**, **5 drones**, **9 sectors**, **8 survivors**,
and **10% no-fly obstacles**. Click Step to observe the first auction, or Start
simulation to run continuously. Speed affects playback, not the simulation rules.

- Click a drone on the map or in the fleet to inspect its private belief map,
  utility, assignment, intended action, decisions and received messages.
- The default Observed view shows only sensed/reported cells. Ground truth (debug)
  is explicitly separate and never feeds agent reasoning.
- Disable an assigned drone, then advance until the task has a replacement. The
  actual FAILURE/CFP/PROPOSE/ACCEPT sequence and recovery notice explain the event.
- Pan/zoom the canvas, filter/expand messages, change scenario settings, or export
  observed state and bounded history as JSON. Reset repeats the current seed.
- Generate applies the settings you entered. Changing the seed creates a different
  deterministic scenario. Zero drones and all-disabled states are supported.

See [the three-minute demonstration](docs/DEMO_GUIDE.md) and the in-app ? guide.

## Tests and build

From the repository root:

```bash
.venv/bin/python -m pytest backend/tests -q
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

On Windows use `.\.venv\Scripts\python.exe` for the Python command. Browser tests
start real backend/frontend servers automatically (or use services already on
ports 8000 and 5173):

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

Linux systems missing browser libraries may need Playwright's documented system
dependencies. Browser tests mutate the shared local simulation; run them outside
an ongoing presentation. Screenshots and failed-test traces go to
`frontend/test-results/`. See [verification results](docs/VERIFICATION.md).

The Vite build produces `frontend/dist`. The development server proxies `/api` and
`/ws` to the local backend. Serving the production bundle requires the same proxy
paths; `vite preview` alone does not configure that backend routing. Cloud hosting
and deployment are outside this local MVP.

## Architecture and source guide

| Location | Responsibility |
| --- | --- |
| `backend/app/simulation/world.py` | Seeded connected terrain, hidden survivors, sensors, legal moves |
| `backend/app/simulation/agents.py` | Private drone decisions and independent sector auctions |
| `backend/app/simulation/navigation.py` | Belief-map BFS to a sensing vantage; unknown terrain is optimistic |
| `backend/app/simulation/messages.py` | Immutable envelopes, deterministic delivery, bounded actual log |
| `backend/app/simulation/scheduler.py` | Tick phases, failure injection, invariants, snapshots and metrics |
| `backend/app/controller.py` | One clock and lock, commands, bounded WebSocket client queues |
| `backend/app/main.py`, `schemas.py` | HTTP/WS adapters and request validation |
| `frontend/src/App.tsx` | Dashboard assembly and selected-agent/view state |
| `frontend/src/components/` | Interactive map, controls, settings, inspector, trace and charts |
| `frontend/src/hooks/useSimulation.ts` | Actual HTTP commands, streaming and reconnect |
| `backend/tests/`, `frontend/tests/` | Behavior, API, component and full browser tests |

The scheduler routes actions; it does not select bids, winners or search targets.
Drones calculate utilities from their own knowledge. Sector agents rank actual
proposals and complete tasks only after receiving map observations. The world
contains truth exclusively for generation, sensing, move validation, evaluation
metrics and optional debug presentation.

- [Architecture and decisions](docs/ARCHITECTURE.md)
- [Communication protocol and API](docs/PROTOCOL.md)
- [PEAS and MAS concepts](docs/PEAS.md)
- [Future evaluation plan](docs/EVALUATION_PLAN.md)
- Original specifications: [blueprint](PROJECT_BLUEPRINT.md),
  [architecture analysis](ARCHITECTURE_AND_ANALYSIS.md)

API health: http://127.0.0.1:8000/api/health. Interactive API docs:
http://127.0.0.1:8000/docs. One in-memory session is shared by all local tabs.

## Assumptions and limitations

- Software-only grid model: no hardware, flight physics, battery, live data, real
  dispatch or rescue actions. Located does not mean rescued.
- Perfect local sensing; reliable synchronized broadcast; no packet loss or latency
  model. Agents are deterministic scheduled objects, not distributed processes.
- Connected accessible terrain and observable obstacles are generated. Custom
  unreachable targets are reported honestly; no dynamic terrain editor is included.
- All sectors have equal priority. Utility weights are illustrative and unoptimized.
- Coverage is observed accessible cells / true accessible cells. That denominator
  is an evaluation metric, not information supplied to drone reasoning.
- One active contract per drone. A failed contract may wait for an idle bidder;
  busy agents are not preempted. Drones may share a cell; collisions are not modeled.
- In-memory only. Live trace/history retain 300 entries each; export retains up to
  4,000 messages and 2,000 metric samples and identifies truncation. Trails and
  inboxes are bounded too. Export is evidence, not an import/replay format.
- Single localhost session without authentication. The debug switch separates
  educational views, not permissions. Refresh preserves the backend run; restarting
  the backend resets it.
- Independent/centralized baselines and comparative statistical evaluation are
  future work. No superiority or real-world effectiveness claim is made.
