# V2 phased implementation checklist

Architecture: [V2_ARCHITECTURE.md](V2_ARCHITECTURE.md). This checklist distinguishes
completed analysis from proposed work. Phases 1 and 2 are implemented. See [Drone reasoning](BDI.md).

## Phase 0 — Analysis (current boundary)

- [x] Inspect first-party backend, frontend, tests, configs and startup scripts.
- [x] Read all project documentation and distinguish actual modules from proposals.
- [x] Map ownership, delivery timing, private knowledge and failure recovery.
- [x] Identify exact extension points, interfaces, compatibility gates and risks.
- [x] Run backend baseline: 24 passed; one upstream TestClient deprecation warning.
- [x] Run frontend baseline: six passed; TypeScript and production build passed.
- [x] Run Chromium baseline: one integration test passed against real services.
- [x] Write V2 architecture and this phased checklist.
- [x] Stop for Phase 0 review; no BDI implementation in this phase.

## Phase 1 — Explicit BDI (implemented)

- [x] Read architecture; rerun relevant baseline tests before edits.
- [x] Add one belief store with compatible known_map access and provenance.
- [x] Implement deterministic newer-evidence revision, local-sensing tie preference,
      duplicate/stale handling and observable contradiction explanations.
- [x] Represent exploration, assistance eligibility and availability as explicit
      competing goals; keep assistance protocol extensions out of this phase.
- [x] Represent committed intentions and retained plans separately from display text.
- [x] Preserve commitments until completed, released, invalidated or disabled.
- [x] Integrate inspectable Observe → Update Beliefs → Evaluate Goals → Select
      Intention → Plan → Act → Reconsider across existing tick phases.
- [x] Keep CNP award authority with sectors; preserve failure release and rebidding.
- [x] Add optional BDI snapshot metadata without replacing existing fields.
- [x] Test updates/conflicts/freshness, priorities, intention persistence,
      replanning, truth isolation, CNP and fixed-seed determinism.
- [x] Run full backend suite, frontend checks and browser compatibility scenario.
- [x] Document actual BDI implementation and stop with results before Phase 2.

## Phase 2 — Dynamic environments

- [x] Define finite event schedules, IDs, RNG streams and stable tick ordering.
- [x] Define occupied-cell and inaccessible-survivor policies before coding events.
- [x] Apply hidden world changes without leaking them through reasoning inputs.
- [x] Report changed previously sensed cells with original observation metadata.
- [x] Resolve global observed projections by freshness, not drone iteration order.
- [x] Revalidate plans and reopen stale complete/unreachable tasks when justified.
- [x] Define historical versus current coverage and event-aware termination.
- [x] Verify empty schedules retain V1 behavior; test stale reports, fragmentation,
      invalid moves, reopened sectors and repeatability.
- [x] Stop with protocol/metric documentation and regression results.

## Phase 3 — Adaptive cooperation

- [ ] Define message-derived assistance triggers and measurable policy objectives.
- [ ] Reuse sector auctions where possible; version any new protocol payloads.
- [ ] Preserve unique ownership and explicit release/acknowledgement boundaries.
- [ ] Add deterministic priorities/cooldowns; test oscillation, starvation,
      failure while assisting, stale requests and absent eligible bidders.
- [ ] Keep baseline policy selectable for fair evaluation.
- [ ] Stop with behavioral evidence; make no superiority claim yet.

## Phase 4 — Experiments

- [x] Freeze geometry, spawns, sensors and tick-indexed commands for paired runs.
- [x] Implement headless runner and explicit independent/centralized/CNP policies.
- [x] Define max_ticks and outcomes for incomplete, all-failed and unreachable runs.
- [x] Retain untruncated event/metric records independently of dashboard retention.
- [x] Record policy/version/config/seed/scenario and reproducible failure selection.
- [x] Measure coverage, detections, distance, communications, recovery and overlap.
- [x] Test reproducibility, identical scenarios across policies and output schemas.
- [x] Run paired multiple-seed experiments; report variation and incomplete runs.

## Phase 5 — Integration and presentation

- [x] Add only authorized inspector/settings/chart views for implemented features.
- [x] Preserve normal/private/debug view separation and keyboard controls.
- [x] Run complete engine/API/client/browser suite and local-service startup checks.
- [x] Update README, protocol, PEAS, limitations and demonstration guide.
- [x] Present measured outcomes with scope and assumptions stated clearly.
