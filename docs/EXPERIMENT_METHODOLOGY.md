# SwarmRescue experimental methodology

## Scope and implemented conditions

Phase 4 provides a headless evaluation framework using the existing grid world,
local 3×3 sensing, BDI exploration, BFS movement and dynamic-event system. Each
experimental run has its own simulation state. The interactive application keeps
its existing default policy. Run the experiments through the CLI, Python API or the V2 Experiments workspace.

Phase 3's application-wide strategy integration was pending when this phase began.
The evaluation therefore introduces explicit experimental conditions in
`backend/app/experiments/policies.py`. The adaptive condition is a documented,
deterministic heuristic with lightweight outcome feedback. It is available to
this evaluation framework and the Phase 5 live strategy selector. Its name does not imply a demonstrated advantage.

| Condition | Task choice and information | Failure behavior |
| --- | --- | --- |
| Independent | Each drone has a round-robin partition of public sector geometry. It picks unfinished tasks in sector-ID order using its own sensing and BDI plan. No peer map sharing or task negotiation. Public environment notices remain available. | Its partition has no automatic replacement owner. Unfinished work remains incomplete and is counted. |
| Centralized | A central recipient receives terrain reports and per-tick position telemetry. A greedy allocator ranks open sector/drone pairs and sends assignments. Drones navigate using their own received maps. | Failed assignments release for centralized reassignment. |
| Decentralized fixed | Existing drone bids, sector-owned Contract Net auctions, broadcasts, BDI commitments and failure-release rules. | Idle eligible agents bid on released tasks. |
| Decentralized adaptive | Same Contract Net protocol and private information, with an explainable modified bid utility and bounded task-outcome feedback. | Existing BDI recovery goals and Contract Net reauction continue. |

Fixed cooperation includes the existing Phase 1 preference for a failed peer's
sector. It is the preserved implementation baseline. Independent agents receive
no other drone's private knowledge. Its fixed partition is deliberately limited
and its lack of takeover is an algorithmic property measured in failure runs.

The central allocator reads public sector geometry, priorities, ownership,
availability, delivered map evidence and delivered position telemetry. It has no
World reference in its allocation method and uses no undiscovered obstacle or
survivor locations. Its additional position telemetry is counted in communication
cost. The simulation's world validation and the evaluation observer can read truth.
Those observations never enter allocator or drone decisions.

## Utility and adaptive feedback

Fixed and centralized task utility is

`30 × sector_priority + 20 × unknown_fraction − 1.2 × estimated_distance`

Central unknown fraction uses delivered pooled terrain. Drone unknown fraction
uses the drone's private terrain. Estimated distance is Manhattan distance to the
public sector center. Central allocation greedily picks the highest-utility pair,
then removes its drone and sector from the current selection round. Ties use
sector ID followed by drone ID.

Adaptive drones add

`10 × private_unknown_fraction + feedback − 0.4 × estimated_distance`

Feedback starts at zero. A completion message for the drone's own task adds 0.5,
and cancellation subtracts 0.5, clamped to [-5, 5]. It resets for every run.
Availability, current commitment and recovery-goal eligibility use the existing
BDI/CNP guards. Each idle drone proposes to at most one sector. Busy and disconnected
drones cannot submit new proposals. The utility explanation is recorded by the
existing bid-reason and decision fields. This is an illustrative heuristic whose
weights require sensitivity analysis before general performance claims.

## Pairing and reproducibility

For each seed, the framework records a frozen reference scenario containing config,
obstacles, survivor coordinates and spawn positions. Each policy reconstructs the
scenario using the same generator, and its initial geometry is checked against the
reference before any action. A SHA-256 scenario ID identifies the serialized
reference. The same explicit event attempts and fixed-drone failure commands run
at the same tick boundaries under every policy. Policy version is recorded as 1.

Events retain Phase 2 tick/sequence ordering. Failures scheduled at tick T occur
at the boundary after T−1 and before T. The failure record includes both scheduled
and boundary ticks. Its target is the configured drone ID, regardless of which
sector it owns. An already disabled drone produces an unapplied failure record.
An unassigned drone has no unfinished sector to recover. These cases remain in
the raw records. Future events/failures that cannot execute after all drones fail
are recorded as pending or unapplied.

A BLOCK attempt can be rejected if that policy's drone occupies its target cell.
Thus identical event attempts can produce different realized terrain. Each run
records applied/rejected events and a final environment hash. The top-level
`paired_environment_consistent` field identifies seed groups whose realized
terrain/survivors differ. Such groups need explicit interpretation before a paired
performance claim. The supplied pilot avoids obstacle events and their occupancy
confound. Floodwater changes ground cover without changing aerial traversability.

`--seeds` supplies distinct independent scenarios. `--repetitions` repeats an exact
seed/configuration for reproducibility checks. Repeats are deterministic and are
averaged within seed for statistical inference. They do not increase the number
of independent scenario observations.

## Metrics and handling incomplete runs

| Metric | Definition |
| --- | --- |
| Coverage | Ever-observed accessible cells divided by currently accessible cells, ×100. The truth denominator is evaluation-only. |
| Survivors | Number of distinct located survivor coordinates, with actual current total separately recorded. |
| Completion | All sector surveys COMPLETE, all accessible cells observed, all survivors located, and configured event/failure schedules consumed. |
| Completion ticks | Tick at successful completion. Null for incomplete/error runs. Simulated seconds multiply this by base tick duration. |
| Restricted completion ticks | Successful completion tick, or configured max_steps for every unsuccessful run, including early all-failed runs and errors. |
| Movement | Sum of successful adjacent-cell moves across all drones. |
| Duplicate exploration | Number of distinct (drone, directly sensed cell) pairs minus the number of distinct directly sensed cells globally. Terrain obstacles are included. Repeated sensing by the same drone adds no duplicate. |
| Logical messages | Actual sends counted by the transport, including attempted transmissions during outages. A broadcast counts once. |
| Communication bytes | Sum of UTF-8 lengths of compact, sorted-key JSON serialized message envelopes. Includes IDs and payloads. This models message volume and excludes physical/network framing, fan-out and WebSocket dashboard traffic. |
| Bytes per move | Communication bytes divided by max(1, movement). Raw bytes and movement are retained for zero-movement interpretation. |
| Recovery handoff | Boundary ticks from a failure with an unfinished assigned sector to a different owner actually appearing. Null when no replacement is observed. |
| Task resolution | Failure delay until either a new owner appears or peer evidence completes the released task. The outcome distinguishes reassigned, completed_by_peer, unresolved and not_required. |
| Restricted recovery delay | Observed task-resolution delay, or the remaining configured step budget for unresolved assigned tasks. Unassigned failures are inapplicable. |
| Success rate | Successfully completed runs divided by all attempted policy runs. |

The runner retains complete, step_limit, all_failed, incomplete and error outcomes.
Expected simulation assertion/value/runtime errors become explicit unsuccessful
records with an error string. Invalid experiment configurations fail validation
before comparison. Terminal inaccessible tasks remain incomplete. There is no
silent removal of failed runs from coverage, movement, traffic, overlap or success
summaries. Completion-time summaries conditional on successful runs carry the
explicit label `completion_ticks_successful_only` and accompany the all-run
restricted metric and success rate.

No-recovery cases preserve censoring status and observed follow-up duration.
Peer-completed sectors have a resolution delay and no replacement handoff. The
raw `recovery_steps` field is only a measured reassignment. The chart and summary
restricted delay combine both forms of task resolution and penalties. This is
an explicit score, not an estimate of an unobserved true recovery time.

Per-tick samples are retained independently of the dashboard's 300/2,000-sample
retention. Cumulative message-type and byte counters update at every send, so the
4,000-message trace cap cannot truncate experiment totals. Full per-tick samples
are stored in memory until export. Very large batches should be divided into
smaller invocations to bound memory usage.

## Statistical analysis

For each condition, seed-level metrics receive mean, median and sample standard
deviation. Standard deviation and mean confidence interval are null for one seed.
Repeated copies of a seed are averaged first. Mean 95% intervals use a reproducible
2,000-resample percentile bootstrap over distinct seeds, with bootstrap RNG seed 42.
The sorted resample-mean endpoints are indices 49 and 1949. Small pilot intervals
can be coarse or degenerate and should not be interpreted as population guarantees.

Success intervals use the 95% Wilson score method over distinct seed outcomes.
Exact deterministic repeats receive one seed-level contribution. Summary JSON also
contains paired differences from fixed cooperation for coverage, messages and
movement, with the same seed-level bootstrap. No significance tests or multiplicity
corrections are claimed. Failed runs remain in those differences.

## Run commands

From the repository root on Linux, install the optional plotting dependency and run
all four policies on a chosen seed set.

```bash
.venv/bin/python -m pip install -r backend/requirements-experiments.txt
PYTHONPATH=backend .venv/bin/python -m app.experiments.cli \
  --agents 5 --size 30 --survivors 8 --obstacles 0.1 \
  --seeds 42 43 44 45 46 --max-steps 1000 --repetitions 1 \
  --output experiments/results/my-run
```

Add `--scenario experiments/failure-and-flood.json` for the controlled failure,
flood, priority and communication-interruption schedule. Custom scenario JSON has
`events` and `failures` arrays. Failures use `{"tick":8,"drone":"D03"}`.
Environment events use the documented Phase 2 schema. A step limit shorter than a
schedule deliberately produces an incomplete run with unconsumed events recorded.

In Windows PowerShell use the same flags after setting the module search path.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-experiments.txt
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.experiments.cli --size 30 --seeds 42 43 44 --max-steps 1000 --output experiments/results/my-run
```

Windows commands are documented but have not been executed on Windows.

## Outputs and pilot interpretation

Each output directory contains results.json, summary.json, runs.csv,
timeseries.csv, recoveries.csv, comparison.png and comparison.svg. JSON includes
configuration, frozen scenarios, actual event execution, pending commands, raw run
results, complete metric histories, summary statistics and paired differences.
PNG/SVG figures are standalone matplotlib artifacts generated from those results.
Missing failure observations are labeled N/A in the recovery chart.

The included pilots use seeds 42–46, a 12×12 grid, five drones, eight survivors,
10% obstacles, a 200-step cap and one run per seed/condition. The static pilot
completed 5/5 runs for every condition. Mean ticks were 34.6 independent, 20.6
centralized, and 24.6 for fixed and adaptive. Mean logical messages were 0,
211.2, 256.2 and 256.2 respectively. Cooperative allocation reduced movement and
duplicate exploration in this pilot while introducing communication overhead.

In the failure-and-flood pilot, independent completed 0/5 runs and averaged 96.15%
coverage at the cap. The other conditions completed 5/5 with full coverage. They
averaged 35 completion ticks because completion waits for the scheduled restoration
at tick 35. That time includes the event horizon and should not be interpreted as
pure search speed. Mean logical messages were 2 independent, 371 centralized and
364 for both CNP conditions. Adaptive bid explanations are longer, so its serialized
byte volume can exceed fixed cooperation even when logical message counts match.

Fixed and adaptive had identical search outcomes in both small pilots. These
samples establish that the framework runs and exposes tradeoffs. Larger paired
seed sets and sensitivity to map size, agent count, obstacles and failure timing
are needed before generalizing. The independent failure outcome partly reflects
its specified no-takeover policy. No claim that decentralized coordination or the
adaptive heuristic is universally superior follows from these results.
