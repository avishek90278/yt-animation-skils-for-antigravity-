---
name: cloud-render-gate
description: >-
  Prepares deterministic, secret-free off-device or lightweight offline render
  configs supporting GitHub Actions (workflow_dispatch on ubuntu-latest,
  retention-days: 1), Kaggle Notebooks (free external cloud CPU/GPU), and
  Termux FFmpeg (offline lightweight FFmpeg-only rendering/muxing with thermal
  caps). Outputs 1080x1920 (9:16) H.264/AAC final-short.mp4 for manual download
  and manual YouTube upload. Contains zero YouTube Data API calls, OAuth flows,
  or secrets. Use this skill when configuring CI/cloud rendering, Kaggle or
  Termux FFmpeg rendering, or exporting final downloadable MP4 files after
  audio-sync-pipeline validation passes.
---

# Cloud Render Gate (Public, Multi-Backend, Manual Download Only)

Produces standardized `1080x1920` (`9:16`) `final-short.mp4` files for manual download and manual YouTube upload without relying on a single CI provider. Supports three backends:

| Backend (`render_target.provider`) | `render_target.mode` | Best For | Key Guardrail |
| --- | --- | --- | --- |
| **`github_actions`** | `cloud_only` | Automated remote `ubuntu-latest` runs when CI billing is active | Standard `ubuntu-latest` only; `retention-days: 1` on every `actions/upload-artifact` step |
| **`kaggle`** | `cloud_only` | Heavy Remotion / Three.js / Manim / FFmpeg renders off-device with no GitHub Actions billing lock | Run `scripts/render_short.py` inside a Kaggle Notebook; write output to `/kaggle/working/final-short.mp4` for manual download |
| **`termux_ffmpeg`** | `offline_external` (or `cloud_only`) | Lightweight FFmpeg-only renders, caption-card shorts, smoke tests, and final muxing on Android Termux | Thermal-safe preset (`veryfast`), `-threads 2`, `crf >= 22`; no heavy headless Chromium / Three.js / Manim on phone |

Additional cloud providers (`cloud_run_job`, `remotion_lambda`, `modal`) are also accepted with `render_target.mode: "cloud_only"`.

## Strict Public-Repo Security & Billing Rules

- **Public & secret-free**: Never write, commit, or log API keys, tokens, credentials, `.env*` files, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data.
- **No automated uploads**: NO YouTube Data API v3 upload scripts, NO OAuth flows, NO auto-publish code, and NO upload secrets. Always keep top-level `"upload_mode": "manual_download_only"`.
- **Lean GitHub Actions caps (when using `github_actions`)**:
  - Runner MUST be standard `ubuntu-latest` only (never macOS, Windows, or larger runners).
  - Every `actions/upload-artifact` step MUST set `retention-days: 1`.

## Pre-Conditions (Hard Gate)

Before running a production render on any backend, verify ALL checks pass:
1. Repository contains zero secrets or forbidden credential files.
2. `manifest.json` passes validation:
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured
   ```
3. `upload_mode == "manual_download_only"` (no forbidden `publish` / `oauth` / `auto_publish` / `api_upload` keys).
4. `render_target.thermal_guard.allow_local_mobile_render == false` (blocks heavy Remotion/Three.js/Manim mobile rendering across all backends).
5. `render_target.mode` is `"cloud_only"` (or `"offline_external"` when `provider == "termux_ffmpeg"`).
6. `render_target.output` matches `1080x1920`, `9:16`, `mp4`, `yuv420p`, `libx264`, `aac`, `48000 Hz`, `faststart: true`.
7. When `provider == "github_actions"`: `artifacts.upload_as_workflow_artifact == true` and `artifacts.retention_days == 1`.

## Thermal Protection Policy

- **Blocked on mobile / Termux devices**: Full `1080x1920` Remotion/Chromium, Three.js WebGL, or Manim renders (`allow_local_mobile_render: false`). Offload those passes to `kaggle` or `github_actions`.
- **Allowed on Termux (`termux_ffmpeg`)**: Structural/sync validation (`validate_sync.py`), lightweight FFmpeg-only card/caption/test-clip renders, and final A/V muxing using [render_short.py](../../../scripts/render_short.py) with `--profile termux` (`-preset veryfast -threads 2 -crf >= 22`).
- **Allowed on Kaggle (`kaggle`)**: Full `1080x1920` FFmpeg mixes, Manim renders, headless Three.js/Remotion builds, and final H.264/AAC encoding with `--profile kaggle`.

## Canonical Output Specification

| Parameter | Required Value | Flag / Setting |
| --- | --- | --- |
| Output File | `out/final-short.mp4` | Downloadable file/artifact (`final-short`) |
| Container | `mp4` | `-movflags +faststart` |
| Resolution | `1080x1920` (`9:16`) | `width: 1080, height: 1920` |
| Frame Rate | Matches `manifest.fps` (`30` default) | `24`, `30`, or `60` |
| Video Codec | H.264 (`libx264`) | `-c:v libx264 -pix_fmt yuv420p -crf 20` (`>= 22` on Termux) |
| Audio Codec | AAC (`48000 Hz`, stereo) | `-c:a aac -b:a 192k -ar 48000 -ac 2` |
| Loudness | `-14.0 LUFS`, `<= -1.0 dBTP` | `loudnorm=I=-14:TP=-1.0:LRA=7` |

## Single-Script Renderer (Works Offline, on Termux, and on Kaggle)

Use [scripts/render_short.py](../../../scripts/render_short.py) to validate, render/mux all 3 audio layers (or synthesized ducked smoke-test audio when WAV files aren't checked into this public repo), verify specs/drift with `ffprobe`, and emit `final-short.mp4`:

```bash
# Auto-detects Termux, Kaggle, or desktop Linux:
python3 scripts/render_short.py templates/explanation-video/test-manifest.json

# Termux FFmpeg (install once: pkg install python ffmpeg ttf-dejavu):
python3 scripts/render_short.py templates/explanation-video/test-manifest.json --profile termux
# Optional copy to Android Downloads for manual YouTube upload:
cp out/final-short.mp4 ~/storage/downloads/final-short.mp4

# Kaggle Notebook (install if needed: !apt-get update && apt-get install -y ffmpeg fonts-dejavu-core):
python3 scripts/render_short.py templates/explanation-video/test-manifest.json \
  --profile kaggle -o /kaggle/working/final-short.mp4

# Mux pre-rendered project outputs (Remotion/Three.js/Manim + 3-layer master WAV):
python3 scripts/render_short.py path/to/manifest.json \
  --video-raw out/video-raw.mp4 --master-audio out/master-audio.wav
```

## GitHub Actions Backend ([render-short.yml](../../../.github/workflows/render-short.yml))

When GitHub Actions is available, trigger manually (`workflow_dispatch`):
1. **Gate 0 — Secret & Credential Hygiene** (prints only path and rule name).
2. **Gate 1 — Validate Manifest & Policies** (`validate_sync.py`, `manual_download_only`, `cloud_only`, `retention_days == 1`).
3. **Render or Starter Test Clip** on `ubuntu-latest`.
4. **Gate 2 — Verify `final-short.mp4`** via `ffprobe` (`1080x1920`, `h264`, `yuv420p`, `aac`, `48000 Hz`, stereo, drift `<= 50 ms`).
5. **Upload Artifact (`retention-days: 1`)**: Download `final-short` within 1 day and upload manually to YouTube.

## Manual Download & Upload Checklist

1. Retrieve `final-short.mp4` from Kaggle Output, Termux (`out/` or `~/storage/downloads/`), or GitHub Actions Artifacts (within 1 day).
2. Play `final-short.mp4` locally to verify visual polish, mobile-readable captions, safe zones, and 3-layer audio balance.
3. Upload `final-short.mp4` manually through YouTube Studio or the YouTube mobile app.
