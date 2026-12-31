---
name: cloud-render-gate
description: >-
  Prepares deterministic GitHub Actions (workflow_dispatch) cloud render configs
  that render 1080x1920 (9:16) H.264/AAC MP4 videos off-device to protect mobile
  thermal limits and upload final-short.mp4 (plus optional audio/scene previews)
  as downloadable workflow artifacts for manual upload by the owner. Contains zero
  YouTube Data API calls, OAuth flows, or auto-publish logic. Use this skill when
  configuring CI/cloud rendering or exporting final downloadable MP4 artifacts
  after audio-sync-pipeline validation passes.
---

# Cloud Render Gate (Manual Download Artifact Mode)

Moves all heavy 2D/3D/Manim rendering off mobile and local low-power devices onto GitHub Actions cloud runners, outputs standardized `1080x1920` (`9:16`) `final-short.mp4` files, and uploads downloadable workflow artifacts so the owner can review and upload to YouTube manually.

## Strict Prohibition

- **NO** YouTube Data API v3 upload scripts.
- **NO** OAuth flows, refresh tokens, client secrets, or `YOUTUBE_*` secrets.
- **NO** auto-publish code or programmatic visibility gates.
- **ALWAYS** keep top-level `"upload_mode": "manual_download_only"` and deliver outputs strictly via downloadable workflow/repo artifacts.

## Pre-Conditions (Hard Gate)

Before running a final cloud render, verify ALL checks pass:
1. `manifest.json` passes strict validation:
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured
   ```
2. `upload_mode == "manual_download_only"` (and no forbidden `publish` / `oauth` / `auto_publish` keys exist).
3. `render_target.mode == "cloud_only"` and `render_target.thermal_guard.allow_local_mobile_render == false`.
4. `render_target.output` matches `1080x1920`, `9:16`, `mp4`, `yuv420p`, `libx264`, `aac`, `48000 Hz`, `faststart: true`.
5. `render_target.artifacts.upload_as_workflow_artifact == true`.

## Thermal Protection Policy

- **Blocked on mobile / local low-power devices**: Full `1080x1920` Remotion, Three.js WebGL, or Manim renders and final multi-pass FFmpeg encodes.
- **Permitted locally (lightweight checks only)**:
  - Structural/sync validation (`validate_sync.py`)
  - Single-frame still screenshots
  - Draft previews capped at `<= 720p` height and `<= 15 fps` (`render_target.thermal_guard`)
- **Required for final render**: Remote runner (default: GitHub Actions `workflow_dispatch` via [.github/workflows/render-short.yml](../../../.github/workflows/render-short.yml)).

## Canonical Output Specification

| Parameter | Required Value | Flag / Setting |
| --- | --- | --- |
| Output File | `out/final-short.mp4` | Downloadable artifact (`final-short`) |
| Container | `mp4` | `-movflags +faststart` |
| Resolution | `1080x1920` (`9:16`) | `width: 1080, height: 1920` |
| Frame Rate | Matches `manifest.fps` (`30` default) | `24`, `30`, or `60` |
| Video Codec | H.264 (`libx264`) | `-c:v libx264 -pix_fmt yuv420p -crf 20` |
| Audio Codec | AAC (`48000 Hz`, stereo) | `-c:a aac -b:a 192k -ar 48000 -ac 2` |
| Loudness | `-14.0 LUFS`, `<= -1.0 dBTP` | Pre-normalized in `audio-sync-pipeline` |
| Delivery | GitHub Actions artifact | `actions/upload-artifact` (`retention-days: 14`) |

## Workflow Stages ([render-short.yml](../../../.github/workflows/render-short.yml))

Trigger manually from the repository **Actions** tab (`workflow_dispatch`):

1. **Gate 1 — Validate Manifest & Manual-Download Policy**: Runs `validate_sync.py` (`--require-measured` for `render` mode; structural check for `validate_only`), asserts `upload_mode == "manual_download_only"` and `render_target.mode == "cloud_only"`, and rejects forbidden upload keys.
2. **Engine Render Pass (Project Hook)**: Installs Python 3.12, Node.js 22, FFmpeg, and `jq`; runs Manim transparent overlay and Remotion / Three.js master composition render (`--gl=swangle` CPU fallback) to produce `out/video-raw.mp4`.
3. **Mux to `out/final-short.mp4`**: Combines `out/video-raw.mp4` with pre-mixed `out/master-audio.wav` (`libx264`, `yuv420p`, `aac 192k`, `48000 Hz`, `-movflags +faststart`).
4. **Gate 2 — Verify Output Specs & A/V Drift**: Runs `ffprobe` to verify `1080x1920`, `h264`, `yuv420p`, `aac`, `48000 Hz`, stereo, and A/V + timeline drift `<= sync_policy.max_total_drift_ms` (`50 ms`).
5. **Upload Downloadable Artifacts**:
   - Primary artifact (`final-short`): `out/final-short.mp4` and the validated `manifest.json`.
   - Optional preview artifact (`preview-assets`): `out/master-audio.wav` and `out/previews/` when present and `upload_preview_assets == true`.

## Manual Download & Upload Checklist

After the GitHub Actions run completes:
1. Open the completed run in **GitHub Actions -> Artifacts**.
2. Download `final-short` (contains `final-short.mp4` and `manifest.json`).
3. Play `final-short.mp4` locally to verify visual polish, mobile-readable captions, safe zones, and 3-layer audio balance.
4. Upload `final-short.mp4` manually through YouTube Studio or the YouTube mobile app.
