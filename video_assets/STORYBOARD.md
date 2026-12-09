# SwarmRescue — ~4:30 presentation video storyboard

The supplied reference `COLOUR_AND_PLACE_PRESENTATION.mp4` is 269.13 seconds, 1920×1080, 30 fps. Its visual approach: restrained title/explanation slides, then live application demos, evidence/metrics, and a closing slide. Use as pacing inspiration only; do not insert its frames, narration, music, or project claims into the SwarmRescue video.

These timecodes are targets, not rigid narration cuts. Adjust to the actual uploaded voiceover using ffprobe and audible pauses. Total must be 180–300 seconds.

| Approx. time | Narration section | Visual / exact evidence needed |
|---|---|---|
| 00:00–00:12 | Title | Designed title card: `SWARMRESCUE` and `Cooperative Multi-Agent Search and Rescue Simulator`; small note `Software simulation · Academic project`. |
| 00:12–00:39 | Problem | Minimal original diagram of uncoordinated vs cooperative coverage; *conceptual graphic*, clearly separate from real application. |
| 00:39–01:04 | Environment | REAL app footage: new seeded scenario, map, unexplored area, obstacles, visible agent markers. Callout `Virtual drones — no hardware required`. |
| 01:04–01:34 | Architecture | Original accurate diagram based on repo: React UI ↔ FastAPI / real-time stream ↔ simulation engine ↔ Drone Agents / Sector Agents ↔ actual message bus. Correct if repo differs. |
| 01:34–02:07 | Exploration | REAL app video: Start and step/run, agents moving, revealed terrain and discovered survivor if it appears. Zoom/crop map legibly. |
| 02:07–02:42 | Communication and CNP | REAL recording: filter/scroll agent messages showing CFP, PROPOSE, ACCEPT_PROPOSAL, and assignment. Highlight actual message rows. |
| 02:42–03:18 | Failure/recovery | REAL recording: identify an assigned active drone, disable using UI, show released task and new bid/award/assignment. Cross-check log and ownership. |
| 03:18–03:43 | Agent inspector | REAL recording: select a drone and show observable local state / decisions and messages. Only add explicit BDI labels if code verified BDI implemented. |
| 03:43–04:13 | Metrics and verification | REAL app metrics/counters and optionally test output screenshot from fresh test run. Don't assert an improvement over baselines unless experiment executed. |
| 04:13–04:30 | Summary | Closing slide with 5 supported MAS principles and `Thank you`. |

**Narration synchronization:** Use the paragraphs in `NARRATION_SCRIPT.txt` in this sequence. The 10 paragraphs map to these 10 scenes. Do not read timestamps or captions aloud. Trim and adjust clips to voiceover cadence rather than unnaturally speeding speech.

## Optional V2 insert (only if present and verified)
If BDI, dynamic flood changes, adaptive cooperation or experiments are implemented and work, you may replace part of scenes 8–9 with a recording of that feature, and revise narration *only after user approves revised audio*. If user audio has already been recorded from the default script, do not silently change the spoken claims.
