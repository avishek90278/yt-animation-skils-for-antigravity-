---
description: Default orchestration rules for this PUBLIC, secret-free 4K 9:16 explanation video studio (Cloud VM -> Google Drive, manual upload only).
---

# Explanation Video Studio — Workspace Rules (Public Repo)

Whenever a user asks to plan, script, storyboard, add audio/sync to, or render a 2D/3D/math explanation video (YouTube Short, Reel, or vertical explainer), automatically load and execute the three skills in `.agents/skills/` in strict order:

1. **`video-director-2d-3d`** (`.agents/skills/video-director-2d-3d/SKILL.md`)
   - Follow the house cutaway explainer style in `.agents/skills/video-director-2d-3d/references/zack-style-blueprint.md` (original scripts/visuals/audio only — never copy third-party clips or voices).
   - Convert the user's topic/story into a deterministic `manifest.json` at **4K `2160x3840` (`9:16`, `30fps`)** default (`1080x1920` allowed for fast drafts), contiguous frames, mobile-readable captions (`<= 28` chars/line, `<= 2` lines, `<= 17` CPS, safe-zone scaled proportionally from `1080x1920` `180/320/72/144` / `>= 56px` → `2160x3840` `360/640/144/288` / `>= 112px`).
   - Apply the default channel watermark **`avi D. Flim`** (`top-left` safe zone, subtle semi-transparent overlay).
2. **`audio-sync-pipeline`** (`.agents/skills/audio-sync-pipeline/SKILL.md`)
   - Enforce the 3-layer audio plan at `48000 Hz`: `voiceover` (mono TTS, e.g., free `edge-tts` measured with `ffprobe`), `sfx` (frame-anchored cues), and `bgm` (sidechain-ducked under narration).
   - Master to `-14.0 LUFS` / `-1.0 dBTP` and pass:
     ```bash
     python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py <manifest.json> --require-measured
     ```
3. **`cloud-render-gate`** (`.agents/skills/cloud-render-gate/SKILL.md`)
   - **Primary Default Backend (`cloud_vm_gdrive`)**: Render the full **4K `2160x3840` (`9:16`, `30fps`)** H.264 `yuv420p` (TV range) + AAC `48000 Hz` MP4 directly on this Antigravity Cloud VM (Option A: `scripts/render_short.py`, or Option B: `studio-3d/` Remotion + Three.js with `--scale=2` and auto-audio mux), verify specs/loudness/drift/frames, and upload privately to the user's connected **Google Drive** for manual phone download & YouTube upload.
   - Optional backup backends: `kaggle`, `termux_ffmpeg` (lightweight FFmpeg only), and `github_actions` (`workflow_dispatch`, standard `ubuntu-latest` only, `retention-days: 1`).

## Non-Negotiable Public-Repo Security & Billing Invariants

- **Public & secret-free**: Never write, commit, or log API keys, tokens, credentials, `.env*` files, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data.
- **Manual download and manual upload only**: Always keep `"upload_mode": "manual_download_only"`. Do NOT create YouTube Data API v3 upload scripts, OAuth flows, or auto-publish code.
- **Lean cloud billing**: If using GitHub Actions, run on standard `ubuntu-latest` only (never macOS or larger runners) and set `retention-days: 1` on every `actions/upload-artifact` step.
- **No heavy mobile/local 3D rendering**: Keep `thermal_guard.allow_local_mobile_render: false`. Heavy Remotion/Three.js/Manim passes run on the Cloud VM (or Kaggle/desktop), never Termux.
- **Single source of truth**: `manifest.json` drives scenes, timing, watermark, audio cues, captions, and render settings (`templates/explanation-video/manifest.schema.json`).
