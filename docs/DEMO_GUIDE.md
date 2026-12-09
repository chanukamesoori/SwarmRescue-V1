# Three-minute demonstration

1. **0:00 — Environment.** Open http://127.0.0.1:5173. Keep seed 42, grid 30,
   five drones, eight survivors, 10% no-fly terrain. Explain that these are software
   agents in a synthetic scenario. The map initially shows only local observations.
2. **0:30 — Negotiation.** Click Step once. In Communication trace, filter for CFP,
   then PROPOSE, then ACCEPT_PROPOSAL. Expand rows and compare auction IDs.
   Sector tiles show unique owners. Every row was sent by an agent or the failure
   event source; none is a decorative log.
3. **1:00 — Intelligence.** Select an assigned drone in the fleet or canvas.
   The map switches to its private beliefs. Inspect its utility calculation,
   intention, direct-sensing count and received reports. Shared information explains
   why beliefs can extend beyond the immediate 3×3 sensor footprint.
4. **1:30 — Failure.** Click Disable for the assigned drone. Inspect FAILURE and
   CANCEL_TASK; its sector releases immediately. Use +10 (or Resume at 4×) until
   a replacement accepts the task. Inspect the recovery notice and new correlated
   CFP/PROPOSE/ACCEPT sequence. Replacement may wait until a busy drone becomes idle.
   The failed drone remains stationary. Avoid disabling the last drone unless
   demonstrating the safe no-active-agent state.
5. **2:15 — Evidence.** Return to Observed view. Coverage and located survivors
   come from backend sensing. Toggle Ground truth (debug) to illustrate hidden
   state; that toggle never changes the agents' inputs. Pause and export run JSON.
6. **2:45 — Reproducibility.** Reset and step once to reproduce the same initial
   auction and map. Open the guide (?) if needed. State the limitations below.

## What to say accurately

Located is not rescued. Perfect sensing and reliable synchronized communication
are assumptions. No physics, batteries, live incidents, hardware or real deployment
are modeled. No comparative baseline experiments have been performed, so these
results do not demonstrate superiority over centralized allocation. Metric time is
simulation ticks × base tick duration; speed changes wall-clock playback only.

## Controls

- Start/Resume/Pause: server-owned clock; +1/+10 pause and step.
- 1×/2×/4×: change clock speed without starting a paused run.
- Generate: apply edited settings and reset; Reset: repeat current settings.
- Drag/scroll or +/−/center: canvas pan, zoom, and reset.
- Fleet buttons: keyboard-accessible agent selection; belief view follows selection.
- Observed / Agent beliefs / Ground truth (debug): explicitly different information.
- Message filters: sender/recipient/broadcast relevance and performative. Expand a
  row for the complete payload; live trace is bounded to the latest 300 messages.

## V2 research demonstration

1. In Simulation, use Fixed cooperative MAS, seed 42 and the default map.
   Generate and Step once. Expand an award in the communication trace and follow
   its auction ID through the call, proposal and acceptance.
2. Select an assigned drone. Read its belief revision, desire priorities, committed
   intention and route. Expand Reasoning cycle to show the actual agent trace.
3. Disable that drone and advance until the recovery notice appears. The failed
   drone remains stationary. Switch strategy to Adaptive cooperative MAS and
   Generate, then step and inspect the adaptive bid adjustment and feedback.
4. Expand Environmental events. Interrupt a drone's communication for the next
   tick and Step. Its marker turns amber with OFF. Schedule restoration and Step.
   Trigger flood expansion near the base and show sensed water in blue. A hidden
   obstacle appears only when observed, or through the explicit debug view.
5. Open Experiments and select the failure-and-flood saved results. Show the exact
   seeds/settings, completion percentages, coverage, message/byte cost and failure
   task-resolution statistics. Switch chart metrics and download comparison CSV.
6. Run a small new batch using grid 12, seeds 42 and 43, and 200 steps. Wait for
   Comparison complete. Inspect individual successful and incomplete outcomes.
   Explain that fixed/adaptive had equal search outcomes in the included pilot.
7. Return to Simulation, reset to Fixed cooperation, and show that the normal
   observed/private/debug map controls and seeded search still operate.

For a short browser-job demonstration, use one seed and a two-step limit. All four
runs are intentionally incomplete, making the all-run accounting visible. This
short limit tests the workflow and is not a performance benchmark.
