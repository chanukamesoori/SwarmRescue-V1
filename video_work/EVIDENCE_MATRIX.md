# Presentation evidence matrix

| Narration claim | Software proof | Capture action | Verification | Fallback |
| --- | --- | --- | --- | --- |
| Synthetic 30×30 world, five virtual drones, nine sectors, eight survivors | ScenarioConfig, World, actual snapshots | Reset seed 42 and show observed map | Verified against initial capture | Show scenario form |
| Private local knowledge | DroneAgent.sense, Beliefs, 3×3 World.observe | Select agent and compare private view | Code and baseline tests | Keep ground truth closed |
| Autonomous exploration | Reasoner.plan and belief-map BFS | Start real clock and observe movement/coverage | Verified in capture manifest | Use actual UI steps |
| Architecture | React, FastAPI, RunController, Simulation, Drone/Sector agents, MessageBus | Original explicitly labeled architecture diagram | Inspected actual source | No hypothetical modules |
| Real communication | MessageBus sends and logged IDs/payloads | Filter and expand CFP/PROPOSE/ACCEPT_PROPOSAL | Verified matching IDs and send ordering | Re-record seeded first auction |
| Contract Net and unique sector ownership | DroneAgent.propose, SectorAgent.resolve, invariants | Show task award and sector ownership | Verified unique award and owner | No decorative message examples |
| Failure recovery | disable, FAILURE, CANCEL_TASK, reauction, recovery records | Disable an assigned drone through UI and step to replacement | Verified D03 stopped, S08 released, D01 replacement | Re-record if no actual replacement |
| Inspector and BDI | Actual drones[].bdi and explanations | Select awarded drone, show goals and plan | Verified private beliefs and BDI trace in inspector recording | Display only exposed fields |
| Actual metrics | Simulation.metrics and backend history | Run fixed seed 42 to completion and inspect counters | Exact observed output retained, no comparative superiority claim | Show measured partial metrics |
| Supported conclusion | Autonomy, communication, coordination, negotiation, recovery | Original closing card | Supported by preceding captures | No real-world operational claims |

The initial capture pass had no narration and produced the authorized silent preview.
The latest supplied ElevenLabs Roger recording is now synchronized in the narrated
final export. Its timing and source hash are recorded in NARRATION_ALIGNMENT.md
and NARRATION_SOURCE.json. The supplied narration text is preserved.
Its phrase “position and workload” corresponds to position-based utility and the
one-contract eligibility guard. The fixed utility has no numeric workload term.
Optional V2 experiments and dynamic events are omitted from this ten-scene edit
because the supplied spoken script centers on fixed cooperative search.
