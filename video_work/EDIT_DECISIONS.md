# Edit decisions

The silent preview follows the ten narration paragraphs in their supplied order.
Scene start times are 00:00, 00:12, 00:39, 01:04, 01:34, 02:07, 02:42,
03:18, 03:43 and 04:13. Total runtime is 04:30. Original editorial cards account
for 86 seconds (31.9%). Actual browser recordings occupy 184 seconds (68.1%).

Every transition is a half-second cross-dissolve. Extra scene handles preserve
the 270-second timeline. Original cards use a restrained 1.4% push-in. Actual
application captures retain their aspect ratio inside a dark presentation frame,
with chapter title and evidence callout above the footage. The recorded application
includes genuine browser/map zooming, scrolling, filtering and UI interaction.

Raw Playwright captures are 1920×1080 at 25 FPS. FFmpeg converts them to constant
30 FPS for delivery. Each source starts with a two-second camera setup trim. A
short final-frame hold is allowed if a source needs extension. No fabricated
messages, replacement animations or simulated mouse actions are composited into
the app. Normal recordings never request the ground-truth debug view.

No narration audio was available. The preview has no audio stream, and no Final
file is labeled as narrated. Narration text and editable scene_timing.json are
preserved. Adding narration requires matching scene durations to the actual spoken
paragraph boundaries and verifying synchronization. No estimated subtitle file is
presented as exact speech alignment.

## Narrated final

The subsequent Roger recording runs 232.560 seconds. The final MP4 runs
232.566667 seconds at 30 FPS. Narration-aligned scene timing and source retiming
are specified in scene_timing_narrated.json and NARRATION_ALIGNMENT.md. The final
contains the complete supplied voice at its original speed with normalized AAC
audio. The earlier silent-preview timing above remains a production history.
