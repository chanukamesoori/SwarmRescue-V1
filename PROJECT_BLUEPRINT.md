# SwarmRescue — Project Blueprint

## 1. Project identity
- **Project title:** SwarmRescue: A Decentralized Multi-Agent System for Cooperative Search and Rescue in Disaster Environments.
- **Domain:** Agent-based simulation of humanitarian search, loosely inspired by Sri Lankan flood response; not real aircraft control.
- **Academic scope:** Intermediate MAS: message passing, sector-level contracting, coordinated exploration, agent failure recovery.
- **Research question:** Can negotiated sector allocation enable a group of limited-knowledge search agents to maintain coverage when agents fail, and how does it compare with independent agents or a centralized allocator?
- **Deliverable:** Locally runnable interactive web app, tested MAS engine, reproducible experiments, short report/demo.

## 2. What is intentionally NOT included
Physical drone integration, real rescue dispatch, AI image-based survivor detection, flight physics, aerodynamic obstacles, live geodata, live incident tracking, autonomous emergency recommendations, LLM integrations, paid services, cloud deployment.

## 3. Define each agent before writing UI

### Drone Agent
- **Private state:** ID, position, active/disabled, assigned sector, observed terrain, known survivor observations, distance travelled.
- **Sensors/percepts:** 3×3 neighborhood terrain observations and incoming messages (limited visibility).
- **Actions:** choose sector bid, accept assignment, choose navigation step, observe local cells, report discovery.
- **Objective/utility:** prefer high-priority unexplored sectors with lower movement effort.
- **Messages received:** `CFP`, `ACCEPT_PROPOSAL`, `REJECT_PROPOSAL` (ignored), `CANCEL_TASK`, `INFORM_MAP`, `INFORM_SURVIVOR`.
- **Messages sent:** `PROPOSE`, `INFORM_MAP`, `INFORM_SURVIVOR`, `FAILURE` (environment-generated status report when manually disabled).

### Sector Agent
- **State:** ID, geographic cell list, public priority, current owner, completed flag, current bids.
- **Actions:** advertise unassigned task, receive bids, choose bidder, release task after failure/completion.
- **Objective:** ensure survey coverage in assigned sector with one responsible drone at a time.
- **Messages:** `CFP`, `PROPOSE`, `ACCEPT_PROPOSAL`, `REJECT_PROPOSAL`, `FAILURE`, `CANCEL_TASK`.

### Simulation environment
- Holds ground-truth obstacles and survivors and controls time and movement legality.
- Does **not** choose a sector for a drone or decide the drone's navigation target.
- Renders a global observation map, event log, and metrics for evaluation.

## 4. PEAS (Drone)
| Element | Definition |
|---|---|
| Performance | Accessible area mapped, survivors located, completion time, total movement, resilience and communication overhead |
| Environment | Discrete 2D grid with 9 sectors, hidden obstacles and hidden survivors, changing agent availability |
| Actuators | Simulated move one cell, advertise bid, send message, change task state |
| Sensors | Local 3×3 observation and incoming messages; no full-map/survivor access |

**Task environment:** Partially observable; sequential; dynamic because agents can fail and new information arrives; multi-agent and cooperative with competitive bidding. Initial environment rules and sensors are deterministic for a fixed seed, while generated initial scenarios vary by seed.

## 5. Initial task-auction protocol
1. Each open sector broadcasts `CFP` to eligible drones.
2. An idle drone evaluates received CFPs using *its own* current state and knowledge. It submits **at most one** `PROPOSE` per auction tick.
3. The sector evaluates bids; the best proposal receives `ACCEPT_PROPOSAL`; others are rejected.
4. The drone navigates to unknown locations within its assigned sector and broadcasts terrain observations (`INFORM_MAP`).
5. A sector closes when its cells are observed; the assigned drone becomes idle.
6. On a simulated failure, the assigned sector is released and bids are requested again.

### Example utility function
`utility = 30 × sector_priority + 20 × fraction_unexplored − 1.2 × Manhattan_distance_to_sector_center`

This is a transparent demonstration heuristic, **not an optimized or empirically justified utility function**. Change the weights only after testing; document any changes.

## 6. Scenarios and success conditions

### A. Negotiation demonstration
- Run a seeded scenario.
- Confirm that `CFP → PROPOSE → ACCEPT_PROPOSAL` occurs in the trace.
- Ensure an active drone owns at most one sector and a sector has at most one owner.

### B. Collective exploration
- Observe coverage rise over time.
- Drone only sees observed cells / messages, even though UI has access to hidden truth for evaluation.
- The display must not mark hidden survivors as discovered prematurely.

### C. Agent failure recovery
- Select and disable an **assigned** drone.
- Verify `FAILURE` is emitted and the sector is released.
- Verify the sector eventually receives a replacement owner if other eligible drones are available.
- Verify the disabled drone never moves again.

### D. Reproducibility
- Reset using same seed and parameters.
- Confirm the same map, obstacles, survivor placement and deterministic outcomes (unless interactive failure timing differs).

## 7. Scientific evaluation — NEXT development stage
Do **not** make quantitative improvement claims without running comparable baselines.

**Baselines:** (A) independent fixed-sector search without messaging, (B) centralized greedy sector allocator, (C) proposed decentralized Contract Net.

**Evaluation design:** same map, seeds, obstacles and survivor coordinates for all three; repeated runs across multiple seeds; both no-failure and identical-time agent-failure scenarios; same movement and sensing rules across systems.

**Metrics:**
- `coverage(t)` = discovered accessible cells / total accessible cells × 100.
- `survivor_detection_rate(t)` = discovered hidden survivors / total placed survivors.
- `distance` = all drone movement steps.
- `communication_cost` = number of transmitted logical messages (optionally byte volume).
- `failure_recovery_steps` = time from disable event to replacement sector assignment.
- `area_overlap` = redundant cell observations from multiple drones (requires per-agent observation history).
- `completion_time` = first time entire searchable area is mapped, with clear handling of unreachable cells.

**Statistical reporting:** show mean and standard deviation/median across seeds, paired differences, sensitivity to number of agents, obstacle ratio, and failure rate.

## 8. Software layout
```
SwarmRescue_starter/
  app.py                      # Streamlit UI and map
  swarmrescue/
    __init__.py
    core.py                   # Environment, agents, message bus, task auction
  tests/
    test_simulation.py        # Automated behavioural checks
  README.md                   # Setup and demo
  PROJECT_BLUEPRINT.md        # This file
  requirements.txt
```

## 9. Milestones
- **M0: Environment:** set up Python virtual environment; run tests; launch app.
- **M1: Correctness:** demonstrate local perceptions, autonomous target selection, and hidden survivors.
- **M2: Coordination:** show bidding and task award; verify unique ownership.
- **M3: Robustness:** inject failure and demonstrate task recovery.
- **M4: User experience:** improve animations, timeline controls and rich agent-log explanations.
- **M5: Evaluation:** implement independent and centralized baselines, batch experiments, metric dashboards.
- **M6: Submission:** architecture diagram, communication sequence diagram, PEAS, video demo, test results and report.

## 10. Limitations to state at presentation
- Grid cells are not actual aerial images.
- An observation of a survivor is instantaneous and perfectly accurate once nearby; no false positives or confidence calibration.
- Communication is reliable and synchronized by simulation ticks.
- No battery, 3D trajectories, weather dynamics or flight constraints.
- Simulated performance is not evidence of real-world safety or operational suitability.
- A separate evaluation is required before claiming that MAS is superior to centralized algorithms.

## 11. Suggested oral demonstration
1. Point out that each colored triangle is a **software agent**, not a physical drone.
2. Show limited initial visibility.
3. Run a few steps and open the message log to show sector invitation, bid, award.
4. Disable an assigned drone.
5. Run more steps until the task is awarded again.
6. Describe the difference between **global visualization for us** and **local knowledge available to agents**.
7. State what is simulated and what is not, then show experimental metrics.
