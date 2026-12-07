# Agent communication protocol

The message trace is the actual in-memory transport log. It contains no generated
example events. All decisions are deterministic for a configuration and sequence
of commands. A single process schedules autonomous agent objects; agents are not
separate operating-system processes.

## Envelope and delivery

Each immutable message stores `id`, `tick`, `sender`, `recipient`, `performative`,
`auction_id` (nullable), and a JSON payload. Reading a payload decodes a fresh copy.
`*` addresses all agents except the sender. A broadcast counts as **one logical
message**, not one message per recipient. Disabled drones ignore delivery.

Initial sensors emit at tick 0; these reports are delivered at tick 1. Each tick:

1. Deliver pending reports from the previous tick in send order.
2. Sectors independently process failures, inaccessible reports and completion;
   deliver lifecycle notifications.
3. Open sectors with eligible idle drones advertise calls. Deliver the CFP phase.
4. Each drone independently ranks invitations from its private beliefs and emits
   at most one proposal. Deliver proposals and refusals.
5. Each sector resolves its own auction. Deliver awards and rejections.
6. Assigned drones choose a BFS action. The world validates a maximum of one
   adjacent movement per drone, then returns a local 3×3 observation.
7. Direct observations emit map/survivor messages, pending until the next tick.
8. Check ownership/movement invariants, collect metrics, publish a snapshot.

There is no implicit recursive delivery: each flush takes a batch, and replies
wait for the next explicit flush. End-of-tick metrics reflect local sensing;
sector completion may lag by one tick until its report is delivered.

Disable is an atomic command between ticks. It stops the drone, emits `FAILURE`,
delivers queued observations, lets the sector release ownership, and delivers
`CANCEL_TASK`. Its next auction is eligible on the following tick. If all remaining
drones are committed, reassignment waits until one becomes idle. It does not
interrupt another agent's existing contract.

## Messages

| Performative | Sender → recipient | Payload / effect |
| --- | --- | --- |
| CFP | Sector → broadcast | Public sector geometry, center, priority, deadline; correlated auction ID |
| PROPOSE | Drone → sector | Private utility, estimated cost, readable reasoning |
| REFUSE | Drone → sector | Already committed or a higher-utility invitation chosen |
| ACCEPT_PROPOSAL | Sector → winner | Sector cells, winning utility, decision reason |
| REJECT_PROPOSAL | Sector → other bidders | Winning reason; releases pending proposal |
| INFORM_MAP | Drone → broadcast | Only newly **directly sensed** terrain, with source |
| INFORM_SURVIVOR | Drone → broadcast | Directly sensed survivor position and source |
| FAILURE | Environment → broadcast | Disabled drone, released sector, operator-injected cause |
| CANCEL_TASK | Sector → broadcast | Failed owner or inaccessible-task release |
| CANCEL_TASK | Drone → assigned sector | No reachable sensing vantage using optimistic beliefs |
| TASK_COMPLETE | Sector → broadcast | All sector cells have reported observations |

## Utility and Contract Net

`utility = 30 × priority + 20 × private_unknown_fraction − 1.2 × Manhattan_distance_to_center`

These are illustrative, unoptimized heuristic weights. Only idle drones propose,
so there is no workload term. Unknown fraction uses the drone's own map; distance
uses public geometry, not hidden terrain. Sector ties use lexicographic drone ID;
drone invitation ties use sector ID. Each sector rejects stale auction IDs. No-bid
auctions reopen with a three-tick backoff. All priorities are 1 in the MVP.

Invariants: one proposal per drone per auction tick; one sector per drone; one
owner per sector; disabled drones never move or accept; completion requires
reported observations. Sector progress includes observed obstacle cells; coverage
metrics use accessible cells only. Custom unreachable tasks receive UNREACHABLE,
not COMPLETE. Generated worlds guarantee connected, observable space.

## Retention and observability

The live snapshot includes the last 300 messages and 300 metric samples. Export
includes up to 4,000 messages and 2,000 samples, with truncation metadata. Each drone
keeps 80 inbox messages, eight decisions, and 100 trail positions. Total message and
distance counters are not truncated. Reassignment records identify released
sector, failure tick, replacement tick, replacement agent and elapsed ticks.

The default HTTP/WS snapshot excludes truth. `?debug=true` explicitly adds hidden
terrain and survivor positions for visual debugging only. This localhost MVP has
no authentication: debug separation is an educational boundary, not access control.
Neither agent class receives a World reference.

## HTTP and WebSocket contract

| Route | Request / result |
| --- | --- |
| GET /api/health | Service status |
| GET /api/simulation/snapshot | Current snapshot; optional debug=true |
| POST /api/simulation/reset | Scenario fields; omitted fields use defaults |
| POST /api/simulation/step | `{ "count": 1 }` or 10; pauses before stepping |
| POST /api/simulation/play | `{ "speed": 1 }`, 2 or 4 |
| POST /api/simulation/pause | Pause |
| POST /api/simulation/speed | `{ "speed": 1 }`, 2 or 4; preserves pause/run state |
| POST /api/simulation/drones/{id}/disable | Atomic simulated failure; idempotent |
| GET /api/simulation/export | Observed run JSON with retention metadata |
| WS /ws/simulation | Initial and subsequent versioned snapshot envelopes |

WS envelope: `{ "type": "snapshot", "version": 1, "tick": 1, "payload": {...} }`.
Each payload has `run_id` and monotonic controller `revision`. Events are the real
message list inside snapshots; there is no separate event stream. Commands and
clock ticks share one lock. Slow clients skip intermediate snapshots via bounded
queues. Reconnecting clients receive fresh state; the UI handles restarted revision
counters and disables commands while disconnected. Multiple tabs share one run.
