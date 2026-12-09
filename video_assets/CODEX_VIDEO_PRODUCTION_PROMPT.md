# CODEX CLI TASK — Produce a polished 3–5 minute SwarmRescue academic demonstration video

You are an experienced technical video producer, browser-automation engineer, FFmpeg editor, and Multi-Agent Systems presenter. Work in the existing SwarmRescue repository. The user has already implemented a software-only SwarmRescue MAS and has installed FFmpeg on Ubuntu. Your job is to **record actual working software, assemble an accurate 3–5 minute presentation video, and output a playable MP4**. DO NOT modify simulation semantics merely to make the recording look better.

## Files to read first
1. Read the repository's `README.md`, `PROJECT_BLUEPRINT.md`, `AGENTS.md` (if present), and architecture/protocol/demo docs.
2. Read `video_assets/NARRATION_SCRIPT.txt` and `video_assets/STORYBOARD.md` (copy from the supplied video kit if needed).
3. Locate the user's narration audio in `video_assets/`. Accept `.mp3`, `.wav`, or `.m4a` (name may be `narration.*` or `voiceover.*`). Use `ffprobe` to inspect actual duration. If no narration audio exists, still make a polished **silent preview** and leave the pipeline ready to add the voiceover; clearly report that a final narrated version requires the user's audio. Never invent a recording or claim that narration was added when absent.
4. The uploaded `COLOUR_AND_PLACE_PRESENTATION.mp4` is a stylistic reference: 1920×1080 at 30fps, around 4m29s, clean explanation slides + real app captures + verification + conclusion. If it is not available on disk, rely on this description. Do not copy its footage, soundtrack, logo, or project-specific claims.

## Mandatory evidence audit (before recording)
- Inspect actual features in the current code: which actions can be reached from the UI, expected commands and ports, exact WebSocket/API behaviour, controls, message types, agent-inspector fields, test commands, and run scenarios.
- Make a short evidence matrix in `video_work/EVIDENCE_MATRIX.md`: Narration claim / real software proof / evidence capture action / verified? / fallback.
- Show only what is implemented. Do not claim real drones, hardware, live rescue, physical survivor detection, machine learning, BDI reasoning, dynamic flood, adaptive cooperation, or comparative benchmark results unless the implementation is verified and footage is genuine.
- The narration refers to a software simulation and to the distinction between global ground truth and each agent's local observations. Preserve that distinction. In ordinary live footage, do not expose hidden survivor locations through debug overlays unless explicitly labelled as a ground-truth developer view.
- If narration and actual implemented features conflict, do not fake footage; log the discrepancy, adapt visual sections to truthful features, and report any lines needing a new voiceover.

## Production requirements
- Duration: **3:00–5:00** inclusive, ideally about **4:20–4:40** depending on user audio.
- Video: **1920×1080, 30 fps, H.264, yuv420p, CRF approximately 19–22, faststart**.
- Audio when supplied: **AAC**, synchronized with the user's exact recorded narration; clean level, no clipping, avoid harsh fade or cutting words. Optional low background music ONLY if its redistribution rights are clear; otherwise no music.
- Style: professional academic/technical, dark navy/charcoal with teal/cyan accents, modern readable text, restrained animations. The simulation map should be the visual hero. No fake UI mockups as substitutes for application footage.
- Clearly label any **illustrative diagrams** as diagrams. Live recordings must be recognizably from the real app.
- Use short, readable subtitles/callouts for important concepts, and avoid hiding agent IDs, logs, counters, or controls.
- Final output expected at `deliverables/SwarmRescue_Presentation_Final.mp4` (if voiceover exists); also `deliverables/SwarmRescue_Presentation_Preview.mp4` if useful.

## Work stages — execute them rather than stopping with a plan

### 1. Plan and prepare
- Confirm working tree status. Do not discard or overwrite user source changes. Create `video_work/` for scratch files, `video_assets/` for narration and static assets, and `deliverables/` for outputs; do not put recording tools inside production app modules unless strictly necessary.
- Reuse existing install/development environment. Check `ffmpeg`, `ffprobe`, Node/npm, Python, Playwright, the browser, and package scripts.
- Run or inspect the existing test commands to ensure baseline functionality. If a blocking failure exists, isolate it and report it; do not silently rewrite the MAS for a better-looking demo.

### 2. Launch app
- Follow the project's actual README/startup scripts; do not assume ports. Start the backend and frontend as needed. Confirm a healthy browser session, live API/WebSocket, and real state updates. Capture launch commands in `video_work/PRODUCTION_LOG.md`.

### 3. Browser record the REAL workflow
- Prefer browser automation with Playwright video recording (Chromium `recordVideo` / Playwright video support). Configure viewport/video size for readable 16:9 high-definition captures; use an actual browser window/context and close the context before collecting recorded file paths.
- If Playwright produces WebM, transcode with FFmpeg. If browser capture fails due to graphical environment restrictions, diagnose appropriately and use a compatible alternate capture method; on Ubuntu Wayland, don't assume `x11grab` works. Never substitute screenshots that merely imply an interactive action happened.
- Build a reproducible recording script in `video_work/record_demo.*`. Use stable selectors, proper waits for state transitions, seeded setup, and visible in-app controls where possible. Avoid fragile `sleep` timing when there are actual success conditions to await.
- Capture footage in short distinct clips and store originals under `video_work/raw/`, plus evidence screenshots under `video_work/screenshots/`:
  A. Actual application homepage/map with a selected seeded scenario.
  B. Start/running simulation: virtual agents moving and explored map growing.
  C. Actual agent communication sequence: `CFP` → `PROPOSE` → `ACCEPT_PROPOSAL` (or documented equivalent), accompanied by real sector assignment state.
  D. Actual failure recovery: choose a drone owning an unfinished sector, disable via application, record task release and new assignment. Verify the transition occurred, don't assume a hard-coded drone ID.
  E. Selected-agent inspector: local observations, current sector, reasoning/status/messages actually exposed. If explicit BDI is present, also record beliefs/desires/intentions; otherwise do not label as BDI.
  F. Performance metrics: real coverage, survivors located, sectors completed, movement and communication counters where present.
  G. Optional: scenario reset, an actual discovered survivor, and dynamic events / experiment comparisons **only if implemented and operating**.
- Record enough footage to avoid static screenshots becoming the majority. Show intentional cursor movements and zoom-ins, but hide unnecessary development windows/notifications.
- Confirm every recorded demo corresponds to a real reproducible software state. Save a capture manifest with time, source clip, seed, and state check.

### 4. Create editorial visuals
- Generate original title, problem, architecture, and closing cards using HTML/SVG/CSS/Python or FFmpeg. Use accurate labels informed by inspected code. Avoid heavy dependencies or paid asset providers.
- Use the `STORYBOARD.md` ten-section flow; clips should align to spoken paragraphs.
- Primary footage = real app screen captures; editorial cards/diagrams should total no more than about 30–35% of runtime.
- Use clean scene transitions, subtle zoom/pan, and callouts that highlight specific visible evidence. Do not obscure the critical information.

### 5. Edit and synchronize with FFmpeg
- Inspect source clip dimensions, durations, and frame rates with `ffprobe`.
- Construct a reproducible editing script, e.g. `video_work/render_video.sh` or `video_work/render_video.py`, using FFmpeg for trim, scale/pad/crop as necessary, title/callout overlays, concatenation, and audio muxing.
- Audio is the timing master once provided: align sections to actual voiceover paragraphs and audible pauses. Never speed up the user's narration just to fit a predefined timecode; trim or extend visuals instead.
- If needed, make a scene-timing manifest `video_work/EDIT_DECISIONS.md`. Preserve speech start/end; fade responsibly.
- Create optional SRT subtitles synced to recorded narration if timestamps can be validated. Never pretend automatically estimated timestamps are exact.
- Export `deliverables/SwarmRescue_Presentation_Final.mp4` only if narration audio is truly included. Otherwise export `deliverables/SwarmRescue_Presentation_Preview.mp4` without voiceover.

### 6. Quality assurance
- Use `ffprobe` to validate duration in [180, 300] seconds, 1920×1080, 30fps, and correct audio stream presence/absence.
- Extract and inspect representative frames around start, middle, end, and every important action. Confirm no clipped labels, blurry maps, cropped messages, missing frames, accidental black screens, or inappropriate desktop notifications.
- Verify that CNP and failure recovery are shown in recording and backed by observable app state/messages; if not, recapture rather than inventing visual evidence.
- Ensure final slides and narration match the implemented features. Re-run export after fixes.
- Deliver README-like `deliverables/VIDEO_README.md` with output paths, replay/render commands, tools used, actual app functionality demonstrated, unresolved limitations, and voiceover status.

## Explicit safeguards
- Do not install paid services or use an AI video-generation API.
- Do not use the reference video's original audio or claim it is SwarmRescue.
- Do not fabricate statistics, tests, agent messages, or features.
- Do not rewrite or break the application to improve the video.
- If required files, audio, browser permissions, or app functionality are missing, finish all possible work now; report exactly what blocks the narrated final export.
- Make a complete playable MP4 in this working session when assets and tools allow; do not stop after creating only a storyboard or a proposed command.

## Final response
State clearly: completed output path, exact duration, resolution, audio included or not, recorded real features, skipped unsupported features, and whether the video was validated.
