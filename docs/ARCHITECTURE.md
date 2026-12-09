# Implementation plan and decisions

At the start of this implementation pass the workspace contained the three
specifications, a Python engine/API and tests, and partial React components.
No `AGENTS.md` was present. Working code and the specifications are preserved.

## Delivery plan
1. Audit the existing deterministic engine, agents, auctions and API.
2. Verify isolation, navigation, negotiation, invariants and failure recovery;
   fix defects with focused regression tests.
3. Preserve the server-authoritative API and complete command handling.
4. Complete the React dashboard with canvas, private-knowledge inspection, actual
   protocol traces, scenario controls and metrics.
5. Run backend, frontend and browser checks; document setup and demonstration.

## Decisions
- React/TypeScript/Vite/Tailwind/Konva/Recharts; Python/FastAPI. The blueprint's
  original Streamlit tree is superseded by the requested frontend/backend split.
- No agent threads. Ordered phases and seeded randomness make replay repeatable.
- Drone methods accept public geometry, their own beliefs and messages only.
  The scheduler cannot choose bids, winners or navigation targets.
- Sector agents own auctions and progress, using delivered observations. The world
  alone holds hidden terrain/survivors and validates movement and local sensing.
- Generate connected free space; every blocked cell has a free sensor neighbor.
  Thus the normal generated scenario is fully observable. Custom inaccessible
  tasks produce an explicit UNREACHABLE report instead of false completion.
- Reliable broadcast is one logical message, irrespective of receiver count.
  Logs, metric history and movement trails are bounded; export includes retention
  metadata. No database, remote services or persistent run history.
- A single asyncio controller serializes commands and ticks. Every client sees
  the same local demonstration session. WebSocket reconnect sends a fresh state.
- Normal snapshots contain observed cells only. Debug truth requires a separate
  explicit request/subscription. Individual belief maps remain separately visible.
- Python 3.11+ and Node 22.12+; dependency locks record the versions validated.

See [PROTOCOL.md](PROTOCOL.md) for timing, messages, utility and invariants.

## Implementation notes

The completed dashboard retains the initial Toolbar, ScenarioPanel and
AgentInspector components. App, DisasterMap, CommunicationTrace and Performance
complete the end-to-end presentation. Selected-drone state and canvas navigation
are local UI state; positions, beliefs, ownership, messages and metrics always
come from backend snapshots. Konva interpolates positions without making decisions.

Speed uses a separate command to preserve pause state. Scenario edits are reset
only when the backend run changes, not on each streamed config object. Reconnect
accepts a new server's initial revision before returning to ordered updates.
The API provides explicit debug snapshots; normal commands and exports omit truth.

Canvas and charts are separate build chunks. No fonts, map tiles, image assets,
analytics or other remote resources are required by the running frontend.

## V2 final integration

RunController now uses the Phase 4 policy factory on reset. ScenarioRequest accepts
an optional strategy with fixed as the default. Snapshots expose both the selected
strategy and config.strategy. Existing drone fields and message envelopes continue
to drive the map, controls, inspector and communication trace.

AgentInspector renders the backend bdi record and optional adaptive feedback.
ExperimentDashboard displays saved or newly measured results with Recharts,
seed-level summaries, recovery outcomes, individual runs and CSV export.
ExperimentService owns one background batch task, reports progress and keeps the
latest three completed local results. It runs the existing headless evaluator via
asyncio.to_thread. The simulation clock and WebSocket controller keep their own
session. Browser jobs use bounded settings and remain local to the backend process.

Research endpoints are GET/POST /api/experiments, GET /api/experiments/{id}, and
GET /api/experiments/{id}/csv. Pilot IDs come from a fixed catalog. Local jobs use
server-generated IDs. The browser projection omits frozen truth and full per-tick
samples, which remain available in the CLI's experiment artifacts. CSV includes
one row per run, including unsuccessful runs. No plotting dependency is required
by the browser research route.
