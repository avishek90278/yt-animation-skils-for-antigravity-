---
name: cloud-render-gate
description: >-
  Prepares lean, secret-free GitHub Actions (workflow_dispatch) cloud render configs
  on standard ubuntu-latest runners that render 1080x1920 (9:16) H.264/AAC MP4 videos
  off-device (or an FFmpeg starter test clip if un-scaffolded) and upload
  final-short.mp4 as a downloadable artifact with retention-days: 1 for manual
  YouTube upload. Contains zero YouTube Data API calls, OAuth flows, or secrets.
  Use this skill when configuring CI/cloud rendering or exporting final downloadable
  MP4 artifacts after audio-sync-pipeline validation passes.
---

# Cloud Render Gate (Public, Lean, Manual Download Only)

Moves all heavy 2D/3D/Manim rendering off mobile and local low-power devices onto standard `ubuntu-latest` GitHub Actions runners, outputs standardized `1080x1920` (`9:16`) `final-short.mp4` files, and uploads downloadable workflow artifacts with `retention-days: 1` for manual download and manual YouTube upload.

## Strict Public-Repo Security & Billing Rules

- **Public & secret-free**: Never write, commit, or log API keys, tokens, credentials, `.env*` files, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data.
- **No automated uploads**: NO YouTube Data API v3 upload scripts, NO OAuth flows, NO auto-publish code, and NO upload secrets. Always keep top-level `"upload_mode": "manual_download_only"`.
- **Lean runner & storage caps**:
  - Runner MUST be standard `ubuntu-latest` only (never macOS, Windows, or larger runners).
  - Every `actions/upload-artifact` step MUST set `retention-days: 1`.

## Pre-Conditions (Hard Gate)

Before running a production render, verify ALL checks pass:
1. Repository contains zero secrets or forbidden credential files (automated in Gate 0 of `render-short.yml`).
2. `manifest.json` passes validation:
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured
   ```
3. `upload_mode == "manual_download_only"` (no forbidden `publish` / `oauth` / `auto_publish` keys).
4. `render_target.mode == "cloud_only"` and `render_target.thermal_guard.allow_local_mobile_render == false`.
5. `render_target.output` matches `1080x1920`, `9:16`, `mp4`, `yuv420p`, `libx264`, `aac`, `48000 Hz`, `faststart: true`.
6. `render_target.artifacts.upload_as_workflow_artifact == true` and `render_target.artifacts.retention_days == 1`.

## Thermal Protection Policy

- **Blocked on mobile / local low-power devices**: Full `1080x1920` Remotion, Three.js WebGL, or Manim renders and final multi-pass FFmpeg encodes.
- **Permitted locally (lightweight checks only)**: Structural/sync validation (`validate_sync.py`), single-frame still screenshots, and draft previews capped at `<= 720p` height and `<= 15 fps`.
- **Required for final render**: Remote `ubuntu-latest` runner triggered manually via [.github/workflows/render-short.yml](../../../.github/workflows/render-short.yml) (`workflow_dispatch`).

## Canonical Output Specification

| Parameter | Required Value | Flag / Setting |
| --- | --- | --- |
| Runner | `ubuntu-latest` only | No macOS or larger runners |
| Output File | `out/final-short.mp4` | Downloadable artifact (`final-short`) |
| Container | `mp4` | `-movflags +faststart` |
| Resolution | `1080x1920` (`9:16`) | `width: 1080, height: 1920` |
| Frame Rate | Matches `manifest.fps` (`30` default) | `24`, `30`, or `60` |
| Video Codec | H.264 (`libx264`) | `-c:v libx264 -pix_fmt yuv420p -crf 20` |
| Audio Codec | AAC (`48000 Hz`, stereo) | `-c:a aac -b:a 192k -ar 48000 -ac 2` |
| Loudness | `-14.0 LUFS`, `<= -1.0 dBTP` | Pre-normalized in `audio-sync-pipeline` |
| Artifact Retention | `1` day | `retention-days: 1` |

## Workflow Stages ([render-short.yml](../../../.github/workflows/render-short.yml))

Trigger manually from the repository **Actions** tab (`workflow_dispatch`):

1. **Gate 0 — Secret & Credential Hygiene**: Scans tracked filenames and file contents for forbidden secret/credential patterns (prints only path and rule name, never matched content).
2. **Gate 1 — Validate Manifest & Policies**: Runs `validate_sync.py` (`--require-measured` for strict production renders; structural check for starter test clip / `validate_only`), checks `upload_mode == "manual_download_only"`, `render_target.mode == "cloud_only"`, and `retention_days == 1`.
3. **Render or Starter Test Clip**:
   - If `out/video-raw.mp4` and `out/master-audio.wav` are produced by the project's Manim/Remotion/Three.js hook, muxes them into `out/final-short.mp4`.
   - If the full video project is not scaffolded yet (`run_mode: auto` or `starter_test`), generates a deterministic 5-second `1080x1920` (`30 fps`, H.264/AAC, `48000 Hz`) starter test clip with safe-zone guides using FFmpeg.
4. **Gate 2 — Verify `final-short.mp4`**: Uses `ffprobe` to verify `1080x1920`, `h264`, `yuv420p`, `aac`, `48000 Hz`, stereo, and A/V drift `<= sync_policy.max_total_drift_ms` (`50 ms`).
5. **Upload Artifact (`retention-days: 1`)**: Uploads `out/final-short.mp4` and `manifest.json` via `actions/upload-artifact@v4` with `retention-days: 1` (plus optional `preview-assets` with `retention-days: 1` when present).

## Manual Download & Upload Checklist

1. Open the completed run in **GitHub Actions -> Artifacts** within **1 day** before expiry.
2. Download `final-short` (contains `final-short.mp4` and `manifest.json`).
3. Play `final-short.mp4` locally to verify visual polish, mobile-readable captions, safe zones, and 3-layer audio balance.
4. Upload `final-short.mp4` manually through YouTube Studio or the YouTube mobile app.
