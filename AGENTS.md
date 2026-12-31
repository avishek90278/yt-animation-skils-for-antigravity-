---
description: Default orchestration rules for this PUBLIC, secret-free 2D/3D explanation video studio (manual download only).
---

# Explanation Video Studio — Workspace Rules (Public Repo)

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
   - Render `1080x1920` (`9:16`) H.264/AAC `final-short.mp4` via any supported manual-download backend:
     - **Offline / External single script** (`scripts/render_short.py`): Kaggle Notebooks (`--profile kaggle`) or lightweight Termux FFmpeg (`--profile termux`).
     - **GitHub Actions** (`.github/workflows/render-short.yml`, `workflow_dispatch`, standard `ubuntu-latest` only, `retention-days: 1`).

## Non-Negotiable Public-Repo Security & Billing Invariants

- **Public & secret-free**: Never write, commit, or log API keys, tokens, credentials, `.env*` files, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data.
- **Manual download and manual upload only**: Always keep `"upload_mode": "manual_download_only"`. Do NOT create YouTube Data API v3 upload scripts, OAuth flows, or auto-publish code.
- **Lean cloud billing**: When using GitHub Actions, run on standard `ubuntu-latest` only (never macOS or larger runners) and set `retention-days: 1` on every `actions/upload-artifact` step.
- **No heavy mobile/local 3D rendering**: Keep `thermal_guard.allow_local_mobile_render: false` (heavy Remotion/Three.js/Manim passes run on Kaggle or cloud). Lightweight FFmpeg-only rendering/muxing is allowed under `provider: "termux_ffmpeg"` (`mode: "offline_external"`) with `-preset veryfast -threads 2`.
- **Single source of truth**: `manifest.json` drives scenes, timing, audio cues, captions, and render settings (`templates/explanation-video/manifest.schema.json`).
