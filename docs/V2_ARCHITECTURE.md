# SwarmRescue V2 architecture — Phase 0

Date: 8 December 2026 (Asia/Colombo). Status: proposal, not implemented.

## 1. Scope and evidence

This phase inspects V1 and prepares incremental extensions for BDI, dynamic
terrain, adaptive cooperation and reproducible experiments. It stops before
Phase 1 implementation. Application source, dependencies and runtime contracts
remain unchanged. The supplied Phase 1 requirements inform the BDI design below.

Reviewed the complete first-party source tree, backend tests, frontend tests and
configuration, startup scripts, README, PROJECT_BLUEPRINT.md,
ARCHITECTURE_AND_ANALYSIS.md, CODEX_IMPLEMENTATION_PROMPT.md and all existing docs:
ARCHITECTURE, PROTOCOL, PEAS, DEMO_GUIDE, EVALUATION_PLAN and VERIFICATION.
Generated builds, dependency trees and caches are not application source. No
AGENTS.md is present. Git status cannot be inspected: the exposed `.git` directory
is empty and Git reports that this directory is not a repository.

The blueprint's original Streamlit layout is historical. The implemented Python /
React split and documented protocol are the compatibility baseline. Proposed
folders in the original architecture are not all actual modules: metrics and
auctions currently live in scheduler.py and agents.py respectively.

## 2. Existing architecture

```mermaid
flowchart TD
    UI[React dashboard] -->|HTTP commands| API[FastAPI main.py / schemas.py]
    API --> Controller[RunController: lock and one clock]
    Controller --> Scheduler[Simulation: deterministic phases]
    Scheduler --> World[World: truth, sensing, move validation]
    Scheduler --> Drones[DroneAgent: private utility and BFS decisions]
    Scheduler --> Sectors[SectorAgent: auctions and task lifecycle]
    Drones <--> Bus[MessageBus: explicit delivery phases]
    Sectors <--> Bus
    Controller -->|WebSocket snapshots| UI
```

### Simulation and autonomy

- `simulation/models.py`: Cell alias, frozen ScenarioConfig and record conversion.
  Defaults: seed 42, size 30, five drones, eight survivors, 10% obstacles, 3×3 sectors.
- `world.py`: seeded connected traversable grid, protected base/spawns, hidden
  survivors; 3×3 sensors and adjacent-cell legal movement. Generation validates
  that even blocked cells have accessible sensing neighbors.
- `agents.py::DroneAgent`: private known_map, sensed cells, known survivors,
  inbox, pending auction, assignment, movement trail and explanations. `evaluate`
  scores public sector geometry using private unknown fraction and distance.
  `propose` selects at most one invitation per tick. `choose_action` requests BFS
  toward an unknown cell's sensing vantage. Agents receive no World reference.
- `navigation.py::path_to_observation`: deterministic BFS; unknown cells are
  provisionally free, known obstacles excluded. None means inaccessible; an empty
  path means the current position is already a sensing vantage.
- `agents.py::SectorAgent`: owns calls, proposals, award ranking, observed progress,
  failure release and completion. Utility ties resolve by drone ID; drone invitation
  ties resolve by sector ID. All V1 sectors have equal priority.
- V1 is BDI-inspired, not an explicit BDI interpreter. `known_map.update` overwrites
  terrain without provenance or freshness checks. Desires are implicit. Assignment
  persists, but BFS is recomputed rather than maintaining a committed plan.
  `intention` is readable text, updated after sensing to describe the next step;
  that final inspector correction and its regression test must be retained.

### Communication, time and failure

Message envelopes contain id, tick, sender, recipient, performative, auction_id and
immutable serialized payload. Broadcast counts as one logical transmission.
CFP/PROPOSE/REFUSE/ACCEPT_PROPOSAL/REJECT_PROPOSAL are actual agent messages.
INFORM_MAP and INFORM_SURVIVOR share direct observations; lifecycle includes
FAILURE, CANCEL_TASK and TASK_COMPLETE. Stale auction IDs do not win.

Tick order: increment tick → deliver previous sensor reports → sector update →
deliver lifecycle notices → advertise → deliver CFP → propose → deliver bids →
resolve → deliver awards → each drone moves once and senses → check invariants →
record metrics. Replies wait for the next explicit flush. Sensor reports normally
wait until the following tick. Sector completion can therefore lag sensing.

`Simulation.disable` is atomic between ticks: stop the drone, emit FAILURE, flush
pending reports, release its sector through SectorAgent.update, and deliver
CANCEL_TASK. Reauction is eligible next tick. Replacement may wait for an idle
agent; committed drones are not preempted. All-disabled and zero-drone states
terminate safely. Generated maps finish; custom inaccessible tasks can become
UNREACHABLE instead of falsely complete.

### API and presentation

`controller.py` owns a single in-memory run, one asyncio lock and clock, monotonic
revision and run_id. Slow clients skip frames through queues of capacity one.
`main.py` exposes health, snapshot, reset, step, play, pause, speed, disable, export
and WS routes; `schemas.py` validates requests. No API layer makes agent decisions.

React `App.tsx` assembles ScenarioPanel, Toolbar, DisasterMap, AgentInspector,
Performance and CommunicationTrace. `useSimulation.ts` sends real commands,
reconnects and handles a restarted server's revision counter. `lib/types.ts` is
the client contract; `lib/api.ts` handles HTTP and message filters. Konva interpolates
server positions; Recharts renders backend history. Default observed view, private
belief view and explicit debug truth are distinct. Selecting a drone shows its
belief map. Scenario edits survive streamed snapshots. Vite proxies /api and /ws.

Snapshot/export retention is bounded: live messages/history 300 each, export
messages 4,000/history 2,000, inbox 80, decisions eight, trails 100. Cumulative
counters survive truncation. These limits are unsuitable as the sole experiment
record. Export is not an import/replay format.

## 3. Compatibility requirements

Preserve these interfaces while introducing additive internals:

- DroneAgent constructor and receive/evaluate/propose/choose_action/sense/to_dict
  entry points; SectorAgent and MessageBus phase entry points. Existing tests also
  directly assign known_map and assigned_cells; avoid disconnected duplicate state.
- Existing ScenarioConfig defaults and validation, Cell tuples internally and
  `{x,y,terrain}` records externally, stable drone/sector IDs and status strings.
- One active contract per drone and one owner per sector, one bid and at most one
  adjacent move per tick, no disabled participation, stale-auction rejection.
- Current auction ranking, message timing and failure-release semantics for the
  default compatibility scenario. No hidden terrain, survivor coordinates, other
  agents' private maps or evaluation metrics in reasoning inputs.
- Existing HTTP paths and request bodies, snapshot envelope version 1, run_id and
  revision behavior, debug opt-in and existing Drone/Sector/Metrics fields.
  Keep `intention` a string and `known_map` a list externally; add optional `bdi`
  metadata rather than replacing existing fields. Additive compatible data can
  retain the envelope version; breaking schemas need explicit version negotiation.
- Same seed **plus same commands, policy version and configuration** reproduces
  the run. UUID run identity is not part of deterministic engine comparison.
- Default V1 policy should keep its golden behavior (seed 42 completion at tick
  148); opt-in experimental policies may produce different deterministic outcomes.

## 4. Proposed modules and exact extension points

Paths below are under `backend/app/` unless marked otherwise. Create modules only
in their owning phase; do not move working code simply to match a diagram.

| Proposed module | Responsibility | Existing modules affected |
| --- | --- | --- |
| simulation/bdi/beliefs.py | Revision, evidence provenance and map projection | agents.py receive/sense/to_dict; models.py record conversion |
| simulation/bdi/goals.py | Explicit eligible desires, priorities, stable tie-breaks | agents.py evaluate/propose/choose_action |
| simulation/bdi/intentions.py | Committed objective, plan validity, reconsideration reasons | agents.py assignment handlers, choose_action/sense; navigation.py reuse |
| simulation/bdi/reasoning.py | Inspectable local cycle; no world reference | agents.py delegation; scheduler.py only if observation/action hooks are needed |
| simulation/environment_events.py | Typed scheduled changes and deterministic application | world.py, scheduler.py step/terminal, models.py; schemas.py for validated optional scenario fields |
| simulation/cooperation.py | Assistance eligibility and policy, not a central allocator | agents.py both agent types; messages.py future performatives; scheduler.py invariant checks |
| simulation/metrics.py | Observer for streaming run metrics and revisions | scheduler.py metrics/record_metrics/export; world.py evaluation access only |
| experiments/{scenario,runner,policies,results}.py | Frozen scenarios, headless runs, controlled policies and results | World construction, Simulation optional policy/observer injection; no live controller dependency |
| experiments/cli.py | Local batch entry point | New optional scripts only; existing launchers unchanged |

Future API exposure: additive drone BDI summaries through existing snapshots;
`frontend/src/lib/types.ts` only when those fields are consumed, and a small
AgentInspector extension only in a later authorized UI phase. Dynamic display
support later touches DisasterMap, ScenarioPanel, Performance and CommunicationTrace.
The connection hook and dashboard architecture need no rewrite. No dependency
upgrade, database, LLM integration or agent threads are required.

## 5. Phase 1 BDI design (proposal only)

### Beliefs

Use a single authoritative BeliefStore; retain known_map compatibility through a
mapping interface or explicit property adapter, including whole-map assignment
used by tests. Do not keep independently mutable map copies. A belief record has
cell, terrain, observation_tick, source_id, evidence_kind and source sequence.
In Phase 1 use existing message tick/id as deterministic freshness evidence;
future dynamic reports must carry original observation time, not receipt time.

Revision policy: newer evidence wins; at equal observation tick direct local
sensing outranks received evidence; otherwise a documented stable source/sequence
tie-break applies. Older direct sensing must not override a newer valid report.
Duplicate/older evidence is ignored, contradictions and decisions are inspectable.
No confidence probabilities are invented for perfect sensors. Survivor detection
is historical evidence in V1; future current survivor presence/absence must be a
separate belief with explicit negative observations.

### Desires and intentions

Explicit goals: EXPLORE_ASSIGNED_SECTOR, ASSIST_PEER and PRESERVE_AVAILABILITY.
Each has eligibility, priority, evidence, status and reason. Disabled state is a
hard action guard. Existing commitments outrank optional assistance by default;
idle availability is an explicit fallback. Phase 1 can evaluate assistance from
received failure/task information, but must not invent a new cooperation protocol
or assistance missions. Preserve availability means refuse incompatible work and
wait when no valid objective exists; it does not imply batteries or return flights.

An Intention record stores stable identity, goal, sector/contract, selected tick,
plan/next cell, validity dependencies and last reconsideration reason. Retain a
valid commitment across ticks; advance its plan after movement. Reconsider when
an award/release/completion/failure arrives, route evidence changes, the next step
is rejected, or the objective becomes achieved/impossible. Routine repeated
observations must not replace intentions unnecessarily. Never switch contracted
sectors by merely changing a local intention; release must be acknowledged through
the existing lifecycle. Keep goal choice separate from the actual CNP award.

### Cycle and integration

Observe → revise beliefs → evaluate goals → select/retain intention → plan → act
→ reconsider. This is a cycle spanning the existing tick phases, not permission
to reorder message delivery. Deliver messages at current flushes; evaluate calls
for proposals; handle awards; plan and return one movement action. The world
validates/applies movement, senses at the resulting position, then updates local
beliefs and the next-action explanation. Initial sensing remains tick 0.

A proposed bounded `bdi` snapshot contains cycle phase, belief revision, goal
scores/eligibility, committed intention ID and reason, next planned cell and
reconsideration cause. It contains only agent-known evidence. Keep this local
reasoning trace separate from the inter-agent MessageBus log. Planning or snapshot
serialization must never send duplicate messages or mutate decisions.

Phase 1 acceptance: belief updates/conflicts/out-of-order/duplicate delivery;
explicit competing-goal priorities; intention identity persistence; route invalidation
and replanning; failed movement; no truth leaks; unchanged CNP/failure invariants;
fixed-seed determinism; post-movement explanation correctness; API additive fields.
Run every existing backend test, frontend checks and browser scenario before exit.

## 6. Dynamic environments — later phase

V1 assumptions that must be deliberately changed:

- DroneAgent.sense sends only `not in sensed` cells. Changed previously sensed
  terrain is currently never rebroadcast. Add changed-value reports with evidence
  timestamps; keep direct-versus-forwarded provenance explicit.
- SectorAgent.known and completion are monotonic; a COMPLETE sector cannot currently
  reopen. Define historical surveyed coverage separately from current valid survey.
- Simulation.observed merges maps by drone iteration order. With conflicting
  records it must use the same freshness policy, not arbitrary last-drone wins.
- World.free/blocked and legal_move assume static connected terrain. New obstacles
  must not appear on an occupied cell without a defined event policy. Prefer rejecting
  that event; never teleport an agent. Fragmentation and blocked sensing require
  honest incomplete states and explicit retry/reopen policy.
- Terminal and play stop when all tasks are complete/unreachable. Future scheduled
  events need an explicit finite horizon and termination rule so events are neither
  skipped nor awaited forever. Dynamic coverage need not be monotonic.

Apply events at a documented start-of-tick boundary before sensing/actions, with
stable event IDs and deterministic ordering. Changes remain hidden until sensed
or reported; a debug event feed is not an agent input. Event RNG must be separate
from layout RNG. Preserve empty event schedules as V1 behavior.

## 7. Adaptive cooperation and experiments — later phases

Assistance requests must be derived from observations/messages such as task
release or reported inability. They must not inspect another drone's private state.
Prefer reusing sector CNP for assignment. Any new assistance protocol needs
correlation IDs, deadlines, duplicate handling and explicit commitment release;
never allow an assistance action to create a second owner. Apply deterministic
cooldowns or switching costs to avoid oscillation; test starvation and no bidders.
Freeze the default utility until a policy change is justified by experiments.

Experiment runner operates directly on Simulation, not RunController or the GUI.
Store generated obstacle/survivor/spawn geometry once per scenario; reuse it across
policies, along with sensing/movement rules and tick-indexed failure schedules.
Declare how a fixed-time failure selects a drone and handle unassigned or already
failed agents consistently. Do not compare unrelated layouts produced by changed
RNG consumption. Policies (independent, centralized greedy, CNP, BDI/adaptive) must
be explicit and must not grant privileged observations to decentralized agents.

Use a finite max_ticks and classify complete, incomplete, unreachable and all-failed
runs. Stream per-tick samples and events to experiment-specific JSON/CSV; do not rely
on the bounded dashboard logs. Capture seed, full config, frozen scenario, commands,
policy/version and termination reason. Compare paired seeds, no-failure and matched
failure scenarios, reporting variation as well as means. Add measured overlap
counters before claiming overlap improvements. No comparative claims exist yet.

## 8. Main risks and mitigations

| Risk | Mitigation / gate |
| --- | --- |
| Two belief representations diverge | One store and tested compatibility projection; preserve test map assignment |
| BDI labels without causal reasoning | Assert goal choice, stable commitments and evidence-driven replanning |
| Goal selection bypasses contracts | Sector remains authority; every release/award still uses protocol |
| Observation-cycle refactor changes semantics | Retain flush order and golden default run; distinguish compatibility and experimental policy |
| Stale reports overwrite newer terrain | Original observation metadata, explicit revision tests |
| Completed/unreachable tasks never reopen | Dynamic lifecycle and event-aware terminal tests before enabling events |
| Hidden truth leaks through metrics/cooperation | Narrow inputs; isolation tests with modified hidden worlds |
| Route caching crosses newly blocked cells | Validate next step/dependencies and handle world rejection |
| Goal oscillation or starvation | Deterministic priority/ties, commitment rules and bounded-progress tests |
| Biased or truncated experiments | Frozen paired scenarios, explicit policies, independent full recorder |
| Inspector changes break existing client | Preserve strings/statuses; optional BDI field and API/client tests |
| BDI planning increases per-tick work | Bounded traces and profile before caching or changing algorithms |

## 9. Implementation sequence

See [V2_IMPLEMENTATION_CHECKLIST.md](V2_IMPLEMENTATION_CHECKLIST.md) for phase gates.
Proceed BDI → dynamic environments → adaptive cooperation → experiments → integration
and documentation. Keep each phase independently runnable. Phase 1 excludes dynamic
terrain, new cooperation missions and UI redesign. No V2 implementation is included
in this Phase 0 deliverable.

## 10. Phase 0 verification

Executed on 8 December 2026 using existing installed dependencies:

| Command (repository root unless stated) | Result |
| --- | --- |
| `.venv/bin/python -m pytest backend/tests -q` | 24 passed in 2.05s; one upstream Starlette/httpx TestClient deprecation warning |
| `npm --prefix frontend test` | Six passed |
| `npm --prefix frontend run typecheck` | Passed |
| `npm --prefix frontend run build` | Passed; no chunk-size warning |

Backend API tests require local asyncio/socket permissions beyond the restricted
sandbox; they ran with that permission. Frontend tests/build used the existing
lockfile installation. No package upgrades or fresh install were performed.
Browser verification and any limitations are recorded below after completion.

The existing Chromium integration test also passed (one test, 5.9s total), starting
real FastAPI/Vite services and checking negotiation, private views, failure
reassignment, controls, export and mobile layout. It used the already installed
Chromium build 1248 via PLAYWRIGHT_CHROMIUM_EXECUTABLE, as in the V1 verification
record. No browser download was needed. Windows was not tested. All executed
checks passed; no V2 features or application source changes were made.
