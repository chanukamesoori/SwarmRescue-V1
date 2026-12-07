You are my senior software architect, multi-agent-systems researcher, full-stack engineer, and UI/UX engineer working **directly in the currently opened VS Code workspace**.

# Project
Build **SwarmRescue**, a complete locally runnable, software-only, educational multi-agent cooperative search-and-rescue simulator, inspired by Sri Lankan flood-response scenarios. It must demonstrate real MAS concepts from my CM3630 lecture, not just animated dots and invented message logs. No physical drones, real-time dispatch, military operations, real sensing, LLM integrations, paid APIs, or cloud dependencies.

# First action: inspect what exists
1. Inspect the full workspace tree and read `PROJECT_BLUEPRINT.md` completely. Also read `ARCHITECTURE_AND_ANALYSIS.md` if present. The blueprint is the primary scope; the architecture document expands its implementation requirements.
2. The folder may contain only the blueprint; if so **create the complete codebase from scratch**. If an existing `app.py`, `swarmrescue/`, tests or starter implementation is present, **preserve working logic and tests**, then refactor carefully; do not blindly overwrite useful code.
3. Inspect installed tools and runtime versions (Python, Node/npm). Pick compatible, maintained dependency versions and avoid unnecessary packages.
4. Write a concise implementation plan and architecture decisions in the repository, then **immediately implement**. Do not stop after just giving a plan or asking for permission. Execute tests and keep fixing failures within this session.

# Non-negotiable software architecture
Use a clean monorepo:
- `backend/` — Python, FastAPI, WebSocket endpoints and pure-Python MAS simulation core.
- `frontend/` — React, TypeScript, Vite, Tailwind CSS, React Konva for 2D interactive map, Lucide icons, Recharts for metrics where useful.
- `docs/` — protocols, PEAS, architecture and demo guide.
- `scripts/` — easy development startup commands on Linux and Windows.
- `README.md`, `.gitignore`, automated tests.

Implement pure Python simulation classes independently of FastAPI. The backend owns the simulation state and time. UI receives server snapshots and sends commands; do **not** simulate agent behaviour in React or mock a working backend. No database is needed for MVP; use in-memory state and export JSON.

# Core functionality / realistic MVP
Defaults: 30×30 square grid, 5 virtual drone agents, 9 sectors (3×3), 8 hidden survivors, ~10% simulated no-fly cells, seed=42; configurable via the UI with validation. Use deterministic RNG and a connected-accessible scenario or explicit unreachable states.

1. **World:** owns ground-truth terrain and survivor locations, validates legal moves, produces local observations, increments discrete ticks. No-fly cells are aerial obstacles; flood-themed cells are visual ground conditions, not automatically no-fly. No physical drone simulation.
2. **DroneAgent:** independently maintains private knowledge of sensed terrain and incoming messages, current position, state, intention, sector assignment and distance. Its local 3×3 sensor footprint is the only way to directly discover terrain/survivors. Drone decisions must never read world truth, other drones' private states, or hidden survivors.
3. **SectorAgent:** owns sector progress, independent CNP auctions, bid evaluation, assignment, completion, and release/reauction after agent failure.
4. **MessageBus:** structured typed messages with `id`, `tick`, `sender`, `recipient`, `performative`, `auction_id`, `payload`; actual trace persisted in memory. Required performatives: `CFP`, `PROPOSE`, `REFUSE`, `ACCEPT_PROPOSAL`, `REJECT_PROPOSAL`, `INFORM_MAP`, `INFORM_SURVIVOR`, `FAILURE`, `CANCEL_TASK`, `TASK_COMPLETE`. Define delivery timing explicitly and make it deterministic.
5. **Negotiation:** Contract Net Protocol. Open sectors advertise task (`CFP`), eligible drones calculate utility privately and propose; sectors independently award, reject and record reasons. Do not place all bid decision-making in the central scheduler. Utility may start with the blueprint's transparent heuristic; document its assumptions and tie-break consistently.
6. **Navigation:** autonomy with frontier exploration and known-map BFS or A*. Unknown is provisionally traversable; if the world rejects a move, the drone observes the obstacle and replans. One adjacent-cell movement per tick; no teleportation; no hidden ground-truth pathfinding.
7. **Coordination invariants:** max 1 active sector per drone, max 1 owning drone per sector; no stale-auction accepted bids; disabled drones cannot move, bid or be assigned; no endless deadlocks. Sectors with no available drone remain OPEN/WAITING. Mark actual complete only when justified by observations; label inaccessible areas honestly.
8. **Failure recovery:** a UI control disables an assigned drone during a running scenario; agent stops, FAIL event is logged, current sector is released and eligible agents rebid. UI highlights the reassignment and explains it. Continue safely if all agents fail.
9. **Survivor discoveries:** hidden until sensed or reported by another agent. Show discovered survivor positions. Distinguish *located* from *rescued* (no rescue operation is simulated).
10. **Metrics:** tick, observed accessible coverage, located/total survivors, active drones, assigned/complete sectors, distance travelled, number of logical messages, optional redundant observations and time to reassignment. Never fabricate data or performance gains.

# Deterministic simulation loop
Document a precise tick schedule: process UI commands → deliver due messages → sector calls → drone proposals → resolve auctions → drone navigation/action → local sensing → events/observations → progress update → snapshot+metrics. Choose same-tick vs next-tick message delivery explicitly and use it consistently. Run server-authoritative play/pause/step without overlapping run loops. No uncontrolled thread races.

# Web API and streaming
- `GET /api/health`
- `POST /api/simulation/reset` with validated scenario configuration
- `GET /api/simulation/snapshot`
- `POST /api/simulation/step` with count 1 or 10
- `POST /api/simulation/play`, `POST /api/simulation/pause`
- `POST /api/simulation/drones/{id}/disable`
- `GET /api/simulation/export` to save run JSON
- `WS /ws/simulation` streaming versioned snapshots / real events

Frontend must gracefully handle disconnect/reconnect and reload snapshot. Restrict CORS to localhost dev origins. Clear API error handling; no credentials needed for local single-user MVP.

# Premium UI direction — avoid basic Streamlit/table demo
Create a polished responsive **dark mission-simulation dashboard**, not a generic admin template or an empty landing page. Visual hierarchy matters:

A. **Header:** SwarmRescue logo and subtitle; prominent `SIMULATION / SYNTHETIC DATA` badge, scenario seed, running/paused status, Play/Pause, Step +1/+10, Reset, speed 1×/2×/4×.
B. **Left scenario sidebar:** inputs for grid size, drone count, survivors, obstacle density and seed; regenerate button; active drone list; select and disable a drone; concise legend.
C. **Center stage:** dominant interactive React Konva canvas of the grid with subtle sector boundaries, no-fly cells, discovered cells, fog of war, discovered survivors, animated colored drone markers/labels, movement trails, hover tooltips, sector IDs, pan/zoom/reset view, selected drone highlight. Default view must not expose hidden truth. Include a clearly labelled `Ground truth (debug only)` toggle for examiner demonstration.
D. **Right intelligence panel:** selected agent's real `beliefs`, observations, assigned sector, intention and last bid reason; task ownership view; real-time message inspector filterable by sender, receiver and performative.
E. **Bottom analytics:** compact cards for coverage, located survivors, active agents, complete sectors, steps, distance and message volume, plus time-series chart for coverage and discovery.

Style: restrained graphite/navy with cyan/teal agent accents, amber auctions, green discoveries, red disabled status; legible fonts, spacing, responsive layout, informative empty/loading states and tooltips. Draw map legend clearly. Animate transitions between server-authoritative positions rather than using random client motion. Add a short first-run onboarding/help panel explaining how to demonstrate actual CNP and failure recovery. Prefer accessible controls and keyboard labels.

# UX must prove MAS, not only look attractive
- Click an individual drone and show its *private* known map/seen cells, separate from the UI's omniscient debug map.
- Show actual message exchange, with exact types such as CFP → PROPOSE → ACCEPT_PROPOSAL and the auction id.
- Include a visible sector ownership diagram/panel.
- When disabling an assigned drone, show the exact sector becoming available, real bids received, then new assignment. No hardcoded demo events.
- Show seed and tick, and make RESET with the same seed repeatable.
- Handle no available bidders, no drones, all sectors complete, and disconnected UI.

# Testing / proof of correctness
Implement and run pytest tests for:
- reproducibility for same seed and commands;
- agent knowledge isolation (no ground-truth leaks);
- true message sequence in CNP;
- max one sector per drone and max one owner per sector;
- failure produces stopped drone and viable sector reauction;
- coordinates never leave grid or move through no-fly cells;
- hidden survivor positions are not in agent beliefs before observation/message;
- empty/blocked/unreachable tasks do not falsely complete or deadlock;
- API command validation and WebSocket state publishing.

Run frontend typecheck and production build, basic component/control tests if feasible. Actually launch services, smoke-test the dashboard and relevant routes if tools allow; fix exceptions. Don't report tests as passed unless run and confirmed. Keep dependencies local/offline after install.

# Build order: implement, do not stop at planning
1. Read documents and code; create/update `docs/ARCHITECTURE.md` and `docs/PROTOCOL.md` with concise architecture, agent PEAS, messages, invariants, and delivery timing.
2. Build or refactor **working Python simulation core** and its tests first.
3. Build FastAPI control routes and WebSocket snapshots, then verify backend tests.
4. Build polished React dashboard using the real backend; connect controls and actual messages.
5. Run lint/typecheck/test/build, verify smoke scenario, fix errors.
6. Add README with exact commands for Linux and Windows, known limitations, and an examiner-friendly 3-minute demonstration script.

Keep a functional end-to-end vertical slice at every stage. Complete the **intermediate** features and visual polish before adding extras. Do not prioritize machine learning, battery/physics, GPS, real-world maps, live data, cloud, or comparative benchmarks yet; document those as possible later phases. Do not use decorative data pretending it came from the simulator.

# Final response expected from you
After implementing, show:
- files created/changed;
- architecture summary;
- commands to install/start backend and frontend on Ubuntu and Windows;
- tests actually executed with outputs/summaries;
- demonstration sequence (launch, step, inspect CNP messages, disable, watch reauction);
- remaining limitations or any incomplete work.

**Important:** Act as an implementation agent. Write the code into this workspace and run relevant terminal commands. Do not respond only with a design or instructions to the user.
