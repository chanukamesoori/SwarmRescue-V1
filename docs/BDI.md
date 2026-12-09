# Drone reasoning in Phase 1

Each DroneAgent owns a Beliefs and a Reasoner instance from
`backend/app/simulation/bdi.py`. The drone supplies its position, contract,
invitations, local sensor results and delivered messages. The sector still decides
who wins its auction. Beliefs, goals, commitment and reasoning history are private
to the drone.

## Evidence

Terrain occupies one map, also available through the existing known_map interface.
Each observed cell has a precedence tuple of observation tick, direct-sensing flag,
source ID and sequence number. The lexicographically greater tuple wins. Sequence
is the message ID for reports. Direct sensing wins a tie at the same tick. A fresh
report can correct an older local observation. Repeated evidence with the same
terrain can advance freshness without changing the planning revision. The last
eight contradictions record the incoming value and whether the agent accepted it.
Survivor sightings remain historical positive observations under the existing
perfect-sensor assumption.

## Goals and commitment

| Goal | Eligible condition | Priority and effect |
| --- | --- | --- |
| Explore | Active with a sector award or valid invitation | 100 for a contract, 40 for an invitation. Survey the assigned sector or bid using private utility. |
| Assist peer | Active, eligible to bid and aware of a failure with a matching recovery invitation | 70. Prioritize bidding on the released sector. |
| Preserve availability | Always available as a fallback | 10. Wait for work. A disabled drone ceases actions. |

A sector marks a reauction CFP with the optional field `recovery: true`. The drone
also checks its received failure evidence. Bidders rank eligible calls within the
selected goal by the existing utility, with sector ID breaking ties. Assistance
uses the regular proposal and award sequence. Active owners finish their contracts.

A commitment has a drone-local ID, sector, goal, selection tick, reason and route.
Repeated selection retains the commitment while the goal, sector and reason match.
An award converts a bidding objective to a survey commitment. Release, rejection,
completion and disable clear obsolete objectives. The drone can change its route
while keeping its intention ID. Auction IDs continue to correlate the CNP messages.

## Decision cycle and inspection

A sensor observation or map delivery updates the terrain evidence. The drone ranks
goals when considering invitations and before selecting movement. Its planner uses
the current position, remaining targets and private belief revision as the cache
key for the existing BFS. Movement consumes at most one legal step. A rejected
step invalidates the plan. The post-action sensor phase reconsiders the route and
refreshes the inspector's next-step explanation. Sensor reports reach peers on
the existing delivery schedule.

Step a run with `POST /api/simulation/step` and body `{"count":1}`. Inspect
`drones[].bdi` in the response, the ordinary snapshot or a WebSocket snapshot.
It includes goal eligibility and priorities, commitment and planned path, belief
revision, conflicts, reconsideration reason and the last 14 reasoning events.
A null path means no reachable sensing vantage. An empty path means no movement
is currently planned. The existing intention string remains available to the UI.

The default no-failure seed-42 scenario is a regression fixture with 148 ticks,
eight located survivors, 529 movement steps and 733 logical messages. Recovery
runs can yield different bids because a drone can now prioritize a failed peer's
sector over a nearer ordinary invitation.
