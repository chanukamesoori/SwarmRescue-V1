# Phase 2 dynamic environment

The existing dashboard includes an Environmental events panel below the map.
Choose an event and its parameters, enter a positive tick delay, and click
Schedule event. Step or resume to execute it. Events use absolute backend ticks,
so playback speed has no effect on their order. Scheduling also allows a completed
run to resume for a future event.

## Event semantics

| Event kind | Parameters | Effect |
| --- | --- | --- |
| FLOOD | x, y, radius from 0 to 5 | Add a clipped Manhattan-radius flood footprint. Expand an existing flooded area by scheduling a larger or neighboring footprint. Water is ground cover and remains traversable by virtual drones. |
| BLOCK | x, y | Create an aerial obstacle. Application is rejected if a drone, including a disabled drone, or survivor occupies the cell. |
| SURVIVOR_REPORT | x, y | Add a survivor on accessible terrain and send a validated public location report. Existing positions are deduplicated. Offline recipients receive the report upon restoration. |
| PRIORITY | sector, priority from 1 to 10 | Update sector priority and broadcast it. Future bids use the new priority. Existing contracts stay committed. |
| DISCONNECT | drone | Interrupt incoming and outgoing agent communication. Local sensing and movement continue. |
| RESTORE | drone | Restore delivery, reconcile deferred contract notices and exchange direct observations with their original timestamps. |

The scheduler validates geometry, identifiers, required parameters and future
ticks. Events are executed at the start of a tick in tick/sequence-ID order.
Same-tick events are evaluated in that order. Rejections are recorded with reasons.
No random numbers are consumed, preserving the seeded layout generator. At most
1,000 events can be pending, ticks range from 1 to 10,000, and a run using events
has a 10,000-tick safety horizon. Zero active drones terminate the run immediately.

Ordinary snapshots show event type, tick and application result. Full coordinates,
pending schedule and rejection reasons appear in the debug snapshot or run export.
These presentation records are never agent reasoning inputs.

## Knowledge and plans

Obstacle and flood changes become known through local 3×3 sensing or received
reports. Observed floodwater appears blue on the existing map. An offline drone
has an amber marker with an OFF suffix and is listed in the event panel. Debug
mode can show hidden floodwater. Public survivor reports and sector-priority
messages explicitly communicate their information to connected agents.

Changed previously sensed terrain is rebroadcast through INFORM_MAP. Evidence
uses original observation ticks during synchronization, so old reports cannot
overwrite fresher terrain. The collective map uses evidence precedence across
agents. The existing BDI planner invalidates its route after a terrain revision or
rejected movement. Flood observations have a separate belief set because water
does not change aerial passability.

A sector can reopen a completed survey when a changed terrain report arrives.
Its new call and award carry a resurvey_since tick, requiring fresh observations
of sector cells. An inaccessible sector can retry after receiving map information.
The sector learns through transport messages. Hidden world events do not directly
reopen tasks. A complete label describes the sector's received survey evidence,
which can lag the actual world.

## Communication recovery

Ordinary map and flood transmissions during outages are dropped. Lifecycle notices,
priority notices and survivor reports are deferred for disconnected recipients.
The message log records logical sends, including transmissions whose recipients
were offline. A dropped map is replaced through observation synchronization.

Ownership remains reserved while its drone is offline. If a sector closes from
peer reports, the offline drone can temporarily retain an obsolete local intention.
It cannot bid for another task. Deferred completion/cancellation notices are applied
before its first connected action, restoring matching sector/drone ownership.
There is no forced takeover of an offline active contract in this phase.

On restoration, active connected peers exchange their directly sensed maps grouped
by observation tick, plus known survivors and floodwater. Completed/rejected auction
messages are reconciled before new auctions. No stale CFPs or proposals are replayed.
The simulator retains queued lifecycle notices through an outage to model reliable
reconciliation after restoration.

## API

POST /api/simulation/events schedules one validated event and returns the ordinary
snapshot. For example, schedule this body while the simulation is before tick 10.

```json
{"kind":"FLOOD","tick":10,"x":15,"y":20,"radius":3}
```

Use GET /api/simulation/snapshot?debug=true to inspect the pending schedule and
execution records. Reset clears all events. Export includes pending and executed
events. The existing play, step, pause and speed commands also apply to dynamic runs.

The legacy coverage metric measures ever-observed currently accessible cells.
The additive current_coverage metric requires a matching free-cell belief observed
at or after its latest terrain change. Since this phase adds obstacles without
clearing them, the two coverage values usually coincide. Survivor locations remain
historical detections. New reports increase the actual survivor total.

## Verification

Tests cover fixed event ordering and repeatability, hidden flood/obstacle state,
public reports, occupied-cell rejection, changed-cell broadcasts, BDI replanning,
legal movement, disconnected local search, deferred notices, sole-agent restoration,
evidence freshness, completed-sector reopening, finite schedules, API validation
and unreachable fragmented terrain. The browser suite exercises event controls
and the existing simulation demonstration. Phase 3 strategies remain pending.

Final execution results for this phase were 40 backend tests passed, six frontend
tests passed, TypeScript and production build passed, and two Chromium integration
tests passed. Five additional default-seed runs with repeated outages on each of
the five drones completed with full coverage and ownership invariants intact.
The seed-42 static regression retains tick 148, eight discoveries, 529 movement
steps and 733 logical messages. One upstream TestClient deprecation warning remains.
