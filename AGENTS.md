---
description: Default orchestration rules for the 2D/3D explanation video skill pack (manual download only).
---

# Explanation Video Skill Pack — Workspace Rules

Whenever a user asks to plan, script, storyboard, add audio/sync to, or render a 2D/3D/math explanation video (YouTube Short, Reel, or vertical explainer), automatically load and execute the three skills in `.agents/skills/` in strict order:

1. **`video-director-2d-3d`** (`.agents/skills/video-director-2d-3d/SKILL.md`)
   - Convert the topic into a deterministic `manifest.json` based on `templates/explanation-video/manifest.json`.
   - Route each scene to `remotion`, `threejs`, `manim`, or `hybrid`, enforce contiguous frames, and enforce mobile-readable 9:16 caption rules (`top >= 180`, `bottom >= 320`, `left >= 72`, `right >= 144`, `min_font_size_px >= 56`, `<= 28` chars/line, `<= 2` lines, `<= 17` CPS).
2. **`audio-sync-pipeline`** (`.agents/skills/audio-sync-pipeline/SKILL.md`)
   - Enforce the 3-layer audio plan at `48000 Hz`: `voiceover` (mono TTS), `sfx` (frame-anchored cues), and `bgm` (sidechain-ducked under narration).
   - Measure actual narration WAV durations, align exact frame counts, and pass:
     ```bash
     python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py <manifest.json> --require-measured
     ```
3. **`cloud-render-gate`** (`.agents/skills/cloud-render-gate/SKILL.md`)
   - Use `.github/workflows/render-short.yml` (`workflow_dispatch`) to render `1080x1920` (`9:16`) H.264/AAC `final-short.mp4` off-device and upload it as a downloadable artifact (plus optional audio/scene preview files).

## Non-Negotiable Invariants

- **Single source of truth**: `manifest.json` drives scenes, timing, audio cues, captions, and render settings (`templates/explanation-video/manifest.schema.json`).
- **Manual download and manual upload only**: Always keep `"upload_mode": "manual_download_only"`. Do NOT create YouTube Data API v3 upload scripts, OAuth flows, auto-publish code, or public upload gates.
- **No heavy mobile/local rendering**: Keep `render_target.mode: "cloud_only"` and `thermal_guard.allow_local_mobile_render: false`.
- **No unmeasured renders**: Never run final cloud rendering before `validate_sync.py --require-measured` exits `0`.
- **Downloadable artifact output**: Every render run must upload `final-short.mp4` (`1080x1920`, `9:16`) as a workflow artifact via `actions/upload-artifact`.
