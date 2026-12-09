# PEAS and MAS concepts

| Agent | Performance | Environment | Actuators | Sensors |
| --- | --- | --- | --- | --- |
| Drone | Survey assigned unknown cells; locate survivors; minimize illustrative travel cost | Partially observed synthetic grid, peer drones, sector agents | Bid/refuse, accept contract, move one neighboring cell, transmit observations, report inaccessibility | Own 3×3 local terrain/survivor footprint and delivered messages |
| Sector | Survey all its cells, keep a unique responsible drone, recover failed contracts | Public sector geometry and incoming reports/proposals | Advertise CFP, rank bids, award/reject, release/complete task | Delivered map reports, bids and failure notifications |

Situatedness is represented by local positions and sensing. Autonomy lives in
DroneAgent.evaluate/propose/choose_action and SectorAgent.advertise/resolve/update.
Communication uses a real transport with explicit phase delivery. Negotiation uses
Contract Net; coordination enforces unique ownership. Private maps and survivor
beliefs provide partial observability. Adaptation is visible in replanning and
reauction. Recovery is self-organization through local task advertisements, not a
scheduler selecting the replacement.

Drone agents now maintain explicit beliefs, competing goals and persistent intentions.
See [Phase 1 drone reasoning](BDI.md) for the decision cycle and snapshot fields.
