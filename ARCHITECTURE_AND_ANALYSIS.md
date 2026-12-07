# SwarmRescue — Architecture, Analysis and MVP Acceptance Specification

**Product:** SwarmRescue — cooperative software-agent search simulation  
**Scope:** University CM3630 intermediate MAS project; software-only, educational, no real drone control or rescue dispatch  
**Primary reference:** `PROJECT_BLUEPRINT.md` (read this first; this document expands and refines the implementation)

## 1. Problem, thesis and success criteria

Problem: In a partially observable, evolving disaster simulation, independent search agents can duplicate effort and leave sectors unfinished when an agent fails. We want autonomous software agents to distribute search work via structured communication and Contract Net Protocol (CNP), explore with private knowledge, share verified observations, and reauction work after failures.

Research question: **Can decentralized, negotiated sector allocation maintain effective coverage and resilience after agent failures, compared with independent fixed-sector and centralized greedy allocation under identical simulated conditions?** Do not claim an advantage until baselines are experimentally compared.

An MVP is **successful** only if a user can launch the app locally, see agents move on a grid, inspect actual CFP/PROPOSE/ACCEPT messages, observe detection of previously hidden survivors, disable an active assigned agent and watch its uncompleted sector be reauctioned, and repeat the simulation with the same seed to reproduce results.

## 2. Explicit boundaries

- Software agents represent *virtual* search drones on a discrete grid. No robotics, drones, hardware, camera models, aviation constraints, weapons, real-time military action or dispatch.
- Use reproducible synthetic Sri Lankan flood-inspired *scenarios*, not live incidents or claimed geographic accuracy.
- A cell marked `no_fly` means simulated airspace inaccessible to a virtual drone. A floodwater visual theme does **not** itself make the cell untraversable (a drone flies above water). Use unambiguous legends.
- Survivor identification occurs when the sensor footprint observes a survivor cell; assume perfect sensing for MVP and state that assumption.
- Ground truth (terrain and survivor positions) belongs exclusively to the simulation world. Only the presentation layer, evaluation code, and the world's action-validation logic may read it; individual drone decisions MUST NOT.
- No LLM, external API, paid service, real-time dispatch, authentication or database requirement for MVP.

## 3. Key lecture concepts mapped to software

| MAS concept | Demonstrable behaviour |
|---|---|
| Situatedness | Agents own position and receive only observations of nearby cells. |
| Autonomy | Each agent computes its own bid and navigation step from its beliefs. |
| Sociability | Explicit peer information messages and sector-agent auction messages. |
| Coordination | Unique ownership per sector, no double booking, no duplicate commitments. |
| Negotiation | CNP `CFP → PROPOSE/REFUSE → ACCEPT_PROPOSAL/REJECT_PROPOSAL`. |
| Adaptation | Agent rebids and replans as new terrain, failures and tasks appear. |
| Decentralization | The world schedules ticks but never chooses drone bids/destinations; sector agents independently select winners. |
| Self-organization | Sectors become unassigned and are assigned to other agents after failure. |
| BDI-inspired behaviour | Beliefs=known map/received events; Desire=cover search sectors; Intention=active assignment and next planned cell. |
| PEAS | Performance=coverage, discoveries, movements, messages, recovery; Environment=grid; Actuators=move/send; Sensors=local 3×3 observations and incoming messages. |

## 4. Architecture decision records

### ADR-01 — Separate Python engine and TypeScript UI
The MAS core is pure Python (no web or UI imports). The Python API exposes commands and state snapshots. The React/TypeScript UI is only a client of the simulation, not the source of truth.

### ADR-02 — Server-authoritative deterministic discrete ticks
Only the backend changes the environment. Use a single simulation instance for localhost demonstration. A simulation tick must be atomic, have a documented deterministic order and seeded RNG. Avoid threading each agent; agents are concurrent *conceptually* via turn-scheduled interleaving, preserving reproducibility.

### ADR-03 — Decentralized CNP, not central assignment disguised as MAS
A sector agent owns its auction; drone agents independently calculate their bids. The message transport does not select winners. The simulation loop only routes messages and validates actions.

### ADR-04 — Better UI requires canvas visualization
Use React + Vite + TypeScript + Tailwind CSS + React Konva for a responsive animated map, FastAPI for Python server, and native WebSockets for state/events. Optionally use lightweight Zustand for UI state, Recharts for analytics, Lucide icons. Avoid 3D or unnecessary external services.

### ADR-05 — In-memory MVP with JSON export
Persist nothing by default. Allow user to export settings, seed, agent events and results as JSON. A database can be added later if justified.

## 5. Component boundaries

```text
frontend (React/Vite/Tailwind/Konva)
  ScenarioPanel   SimulationToolbar   DisasterMap   AgentInspector
  SectorPanel     CommunicationTrace  PerformanceCards  Timeline
         | commands (HTTP) / state & events (WebSocket)
         v
backend (FastAPI; thin adapters; no decision logic)
  API routes   WS fan-out   SimulationRunController   Snapshot schemas
         |
         v
core (pure Python)
  SimulationWorld (ground truth and action validation)
  SimulationScheduler (deterministic phases, pause/step/reset)
  AgentRegistry (lifecycle)
  MessageBus (delivery and immutable message log)
  DroneAgent (own belief map, bidding and planning)
  SectorAgent (independent auction and task state)
  Contracts (typed messages/commands/events)
  MetricsCollector (read-only observer)
```

The `DroneAgent` does not import FastAPI; the frontend does not calculate search decisions. The simulator never silently overwrites drone intentions; commands such as disabling a drone trigger events which drive rebidding.

## 6. Proposed file tree

```text
SwarmRescue/
  PROJECT_BLUEPRINT.md
  ARCHITECTURE_AND_ANALYSIS.md
  README.md
  .gitignore
  backend/
    pyproject.toml  # or requirements.txt with reproducible install
    app/
      main.py
      api/{routes.py,websocket.py,schemas.py}
      simulation/{world.py,scheduler.py,agents.py,messages.py,auctions.py,navigation.py,metrics.py,models.py}
    tests/
      test_determinism.py
      test_observation_isolation.py
      test_cnp.py
      test_assignment_invariants.py
      test_failure_recovery.py
      test_navigation.py
      test_api.py
  frontend/
    package.json
    vite.config.ts
    src/
      App.tsx
      main.tsx
      components/{ScenarioPanel,SimulationToolbar,DisasterMap,AgentInspector,SectorPanel,CommunicationTrace,PerformanceCards,Legend}.tsx
      hooks/{useSimulation.ts,useSimulationSocket.ts}
      lib/{api.ts,types.ts,colors.ts}
      styles.css
    tests/
  scripts/{run-dev.sh,run-dev.ps1}
  docs/{PROTOCOL.md,PEAS.md,DEMO_GUIDE.md,EVALUATION_PLAN.md}
```

Codex may simplify folders if it reduces complexity, but must keep core/server/UI separation and tests.

## 7. Environment data model

- ScenarioConfig: `{seed, size:30, drone_count:5, survivor_count:8, obstacle_fraction:0.1, sector_rows:3, sector_cols:3, tick_ms:300}`.
- World: grid dimensions, actual airspace obstacles (`no_fly`), hidden survivor locations, search cells, agent spawn positions, clock tick.
- Preserve a connected accessible component from each operational base for a simple MVP, or mark unreachable sectors accurately. Prefer generate-and-validate maps.
- Drone: `id`, `(x,y)`, `status` (`IDLE|BIDDING|TRAVELLING|SEARCHING|DISABLED`), `assigned_sector`, *private* `known_map`, `seen_survivors`, local inbox, distance, current intention.
- Sector: `id`, `cell_ids`, priority, `state` (`OPEN|AUCTION|ASSIGNED|COMPLETE|UNREACHABLE`), owner, bids, auction id, exploration progress.
- Messages: immutable `{id,tick,sender,recipient,type,correlation_id,payload}` with validated types and bounded log.
- Enforce exactly one owner per sector and at most one sector per drone. A disabled drone must never move or win a bid.

## 8. Deterministic tick lifecycle

One tick follows a clearly specified phase ordering; avoid hidden recursion and accidental same-tick auctions:

1. Apply queued UI commands for the tick (disable / step / reset).
2. Deliver messages due at this tick, preserving deterministic order; update agent beliefs and inboxes.
3. Sector agents issue CFPs for OPEN sectors eligible for auction.
4. Eligible idle drone agents independently evaluate CFPs and produce at most one bid per round.
5. Sector agents close auctions, deterministically accept highest valid bid, reject others; validate mutual ownership / no stale or duplicate awards.
6. Assigned drone agents independently choose one adjacent movement action using **only their known map**, optimism about unknown cells, and their current sector intention; world validates moves against truth.
7. Simulated sensors produce at most one observation per newly sensed cell per drone (local 3×3), enqueue map and survivor messages.
8. Agents/sectors update completion state based on observed accessible cells; if a sector is unreachable, mark it explicitly instead of looping forever.
9. Record immutable event + metrics snapshot; publish state to WebSocket subscribers.

Ensure message timestamps and delivery semantics match implementation (e.g. messages emitted at tick T are delivered at T+1 unless the phase explicitly routes same-tick auction messages). Publish the real protocol trace, not fabricated decorative logs.

## 9. Contract Net Protocol

`CFP` (sector -> eligible drones): sector id, auction id, priority, known summary, reply deadline.  
`PROPOSE` (drone -> sector): auction id, utility, estimated route cost, reason.  
`REFUSE` (drone -> sector): auction id, reason.  
`ACCEPT_PROPOSAL` / `REJECT_PROPOSAL` (sector -> drone): auction id and reason.  
`INFORM_MAP` / `INFORM_SURVIVOR` (drone -> peers): direct observations only, source id.  
`FAILURE` (system event -> sector / agents): disabled agent, released task.  
`CANCEL_TASK` / `TASK_COMPLETE`: lifecycle updates.

Example transparent utility (document illustrative weights):
`utility = 30*priority + 20*(1-known_fraction) - 1.2*estimated_manhattan_distance - 8*current_workload`

Do not use world truth for unknown_fraction or distance through unknown obstacles. Tie-break deterministically by ID. Reject stale bids by auction id and reauction with no available bidders only when an agent becomes idle or after an explicit backoff.

## 10. Navigation and exploration

- Local perceptions: cells in a 3×3 neighborhood at the *current* location. Unknown cells may be traversable until observed otherwise.
- Drone chooses a frontier cell within assigned sector; BFS/A* plans over known-free plus unknown map, never over privileged world truth.
- If world rejects a move into a newly discovered no-fly cell, the agent observes it and replans next tick; it must not teleport, cross obstacles, or repeatedly retry the same impossible action.
- When no reachable target remains, record `UNREACHABLE` or a reasoned sector status, not falsely completed.
- A survivor remains unknown to that drone until within its sensor footprint or a received valid observation. UI should offer **Observed view** by default, plus a clearly labeled **Ground truth (debug)** mode for examiner demonstrations.

## 11. API and WebSocket contract

Single locally hosted simulation, no auth for MVP:

- `GET /api/health` — service status.
- `POST /api/simulation/reset` with `ScenarioConfig` — deterministically rebuild scenario.
- `POST /api/simulation/step` with `{count: 1|10}` — process tick(s).
- `POST /api/simulation/play` with `{speed: 1|2|4}` — run loop (one owner).
- `POST /api/simulation/pause` — pause.
- `POST /api/simulation/drones/{id}/disable` — simulated failure; explicitly confirm assigned agent.
- `GET /api/simulation/snapshot` — state snapshot.
- `GET /api/simulation/export` — JSON run information.
- `WS /ws/simulation` — backend publishes `snapshot`, `event`, `error` envelopes with `version`, `tick`, and `payload`.

Prevent concurrent play loops, invalid counts and unhandled disconnects; reconnect and GET snapshot on the frontend. Strict typing/validation; CORS for localhost dev origins only.

## 12. UI requirements (polished, classroom-ready)

Visual language: contemporary dark operations dashboard, professional—not an imitation of real rescue command software. Use deep charcoal/navy background, subdued grid, cyan/teal for active agents, amber for open contracts, red for failures, green for discoveries. All labels readable with contrast. Show **TRAINING SIMULATION / SYNTHETIC DATA** banner.

Desktop layout (1440x900 target):

1. **Header:** brand, scenario label/seed, simulation status, Start/Pause/Step/Reset, speed selector.
2. **Left panel:** scenario settings (size, drone count, survivors, obstacles, seed), spawn controls and disable-agent action.
3. **Main map (dominant):** responsive canvas zoom/pan, hover tooltip, sector borders/labels, agent markers with heading or movement animation, explored terrain, no-fly cells, discovered survivors, assigned sector highlights, fog-of-war overlay and clear legend.
4. **Right panel:** selected agent's status, local belief map or knowledge overlay, assigned sector, utility/bid reason, current intention, per-sector task ownership, and transparent message log.
5. **Bottom strip:** coverage %, survivors located, active drones, sectors complete, messages count, aggregate steps/distance, latest events and optionally time-series mini-chart.

Polish: smooth tick interpolation, skeleton/empty states, concise instructional onboarding, informative tooltips, keyboard accessibility, clean typography, disabled control states, responsive small screens (stacked panels). Avoid heavy background images and decorative elements that obscure science.

Critical UX: clicking a drone must show its **private knowledge**, not simply ground truth. Toggling truth is explicitly labelled debug; hidden survivors should not leak in normal view.

## 13. Testing / acceptance criteria

`pytest` backend verifies:
- Same seed + settings produces identical world, messages and metrics across complete identical runs.
- Each agent sees only sensed/received cells; no impossible survivor knowledge.
- CNP lifecycle occurs with actual `CFP`, `PROPOSE`, `ACCEPT_PROPOSAL` message events.
- No double owner and no agent assigned to two simultaneous sectors.
- Disabled assigned drone stops moving; its sector is released and can be reassigned after bids.
- Zero active drones causes safe idle state rather than infinite loop.
- No agent teleports, traverses `no_fly` cells, or leaves grid.
- Unreachable or blocked sectors are not falsely marked complete.
- REST command validation, stepping, reset, and WebSocket snapshot.

Frontend: TypeScript build succeeds, critical UI controls issue correct API calls, map and logs display actual backend state, handles socket disconnect gracefully.

Manual smoke test: start backend + frontend; launch seed=42; see actual auction; advance 10 ticks; select assigned drone; disable; step until another bids; inspect log and sector owner; reset to same seed and compare the map.

## 14. Evaluation design (after MVP)

Use fixed scenario seeds and identical survivor/obstacle layouts across: (A) no-communication independent allocation, (B) centralized greedy assignment, (C) decentralized CNP. Vary agent count and failure events. Report coverage/time, found/time, redundant observations, distance, messages, completion percentage and recovery steps. Include means and variation over repeated runs. Log all assumptions and limitations. Do not claim success from invented benchmark percentages.

## 15. Practical phases for Codex

- **Phase 0:** inspect workspace, read `PROJECT_BLUEPRINT.md`, choose no-destruction migration path if code exists; create design notes and plan.
- **Phase 1:** pure Python simulation core + deterministic unit tests.
- **Phase 2:** FastAPI command endpoint + WebSocket contract + API tests.
- **Phase 3:** React app + polished map, dashboard and real controls connected to backend.
- **Phase 4:** run both servers, smoke-test real user paths, fix defects, document run commands.
- **Later:** reproducible baselines, event playback, dynamic environmental changes, sophisticated energy models.

## 16. Risk register

| Risk | Mitigation |
|---|---|
| UI shows invented actions or hidden survivor positions | Render only server snapshots; default observed-only map; separate debug mode. |
| 'MAS' is really central scheduler | Unit-test that sector decisions and drone bids happen in agent objects, not FastAPI or orchestration. |
| Two auctions assign same drone | Correlation IDs, one bid per round, explicit reservations and invariant checks. |
| Search loops on unreachable targets | Reachability handling and bounded-progress test. |
| Play creates multiple competing loops | Single authoritative run controller. |
| Tests pass but app fails locally | Start both services; browser smoke test and documented commands. |
| Overengineering delays usable project | Complete one vertical slice before advanced extras. |
| Local truth leaks into agent planning | Private belief maps, API contract tests, clear separation of truth from observation. |

**Definition of done:** Runnable local app; functional map and controls; real traceable CNP; autonomous, private-belief agents; failure recovery; passing tests; reproducible demo; documented limitations. This is a university simulator, not a field-ready rescue tool.
