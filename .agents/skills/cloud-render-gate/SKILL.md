---
name: cloud-render-gate
description: >-
  Renders and verifies 4K 2160x3840 (or 1080x1920 draft) 9:16 H.264 yuv420p/AAC
  MP4 videos with the "avi D. Flim" watermark for manual download and manual YouTube
  upload. Uses Antigravity Cloud VM -> private Google Drive as the primary default
  backend, with Kaggle, Termux FFmpeg (lightweight only), and GitHub Actions
  (ubuntu-latest, retention-days: 1) as optional backups. Zero YouTube Data API calls,
  OAuth flows, or secrets.
---

# Cloud Render Gate (Primary: Cloud VM → Google Drive, 4K Manual Download)

Delivers finished, mobile-compatible **`2160x3840` (4K `9:16`, `30fps`)** MP4 files (with **`1080x1920`** allowed for fast drafts) stamped with the **`avi D. Flim`** watermark for manual download and manual YouTube upload.

## Supported Backends (Ordered by Reliability)

| Priority | `render_target.provider` | `render_target.mode` | Best For | Key Rule |
| --- | --- | --- | --- | --- |
| **1 (Default)** | **`cloud_vm_gdrive`** | `cloud_only` | Zero-setup delivery straight to the owner's phone (**Google Drive app**) | Render Option A (`scripts/render_short.py`) or Option B (`studio-3d/` `--scale=2`) on this VM, verify specs/loudness/frames, then `gdrive mutate upload` privately (no public link unless explicitly asked) |
| **2 (Backup)** | **`kaggle`** | `cloud_only` | Heavy Remotion/Three.js/Manim off-device when not using this VM | Run `studio-3d/KAGGLE_GUIDE.md` with `--concurrency=1` and **Save & Run All** |
| **3 (Lightweight)** | **`termux_ffmpeg`** | `offline_external` | Lightweight FFmpeg-only cards/muxing on Android | `-preset veryfast -threads 2 -crf >= 22`; never run heavy 3D/Chromium/Manim on phone |
| **4 (Backup CI)** | **`github_actions`** | `cloud_only` | Automated `workflow_dispatch` when CI billing is active | Standard `ubuntu-latest` only; `retention-days: 1` on every `actions/upload-artifact` |

## Strict Security & Billing Rules

- **Public & secret-free**: Never write, commit, or log API keys, tokens, credentials, `.env*` files, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data.
- **Manual upload only**: Always `"upload_mode": "manual_download_only"`. NO YouTube Data API v3 scripts, OAuth flows, or auto-publish code.
- **Google Drive privacy**: Upload finished MP4s strictly to the user's connected Drive (`gdrive mutate upload <file> --json`); never run `mutate share --type anyone` unless explicitly requested.
- **Lean CI caps** (if using `github_actions`): `ubuntu-latest` only, `retention-days: 1`.

## Pre-Conditions (Hard Gate)

1. Zero secrets or forbidden credential files in tracked repo files.
2. `manifest.json` passes:
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured
   ```
3. `upload_mode == "manual_download_only"` and zero forbidden publish/OAuth keys.
4. `thermal_guard.allow_local_mobile_render == false`.
5. `resolution` / `render_target.output` is `2160x3840` (4K default) or `1080x1920` (draft), `9:16`, `mp4`, `libx264`, `yuv420p` (limited TV range), `aac`, `48000 Hz`, stereo, `faststart: true`.
6. When `provider == "github_actions"`: `artifacts.upload_as_workflow_artifact == true` and `artifacts.retention_days == 1`.

## Canonical Output Specification

| Parameter | 4K Default | Draft / Legacy |
| --- | --- | --- |
| Resolution | **`2160x3840`** (`9:16`) | `1080x1920` (`9:16`) |
| Frame Rate | **`30 fps`** (`manifest.fps`) | `30 fps` |
| Video Codec | H.264 (`libx264`), **`yuv420p`** (`-color_range tv`, `-movflags +faststart`) | Same |
| Audio Codec | AAC `192k` (`256k` optional at 4K), `48000 Hz`, stereo | Same |
| Loudness | `-14.0 LUFS`, `<= -1.0 dBTP` | Same |
| Watermark | **`avi D. Flim`** (top-left safe zone, white `65%` opacity, shadow) | Same |

> **Remotion Color-Range Gotcha**: Remotion JPEG intermediate frames emit full-range `yuvj420p`. Always pass Remotion outputs through [scripts/render_short.py](../../../scripts/render_short.py) `--video-raw <raw.mp4>`, which automatically transcodes non-`yuv420p` inputs to standard limited-range `yuv420p` (`-color_range tv`) for universal phone and YouTube playback.

## Primary Workflow Commands (`cloud_vm_gdrive`)

**Option A — Stylized / Photorealistic `9:16` Keyframes + Ken Burns + 3-Layer Audio (4K):**
```bash
python3 scripts/render_short.py path/to/manifest.json --target-4k --watermark "avi D. Flim" -o out/final-short-4k.mp4
```

**Option B — Real Animated 3D (`studio-3d/`, Remotion + Three.js at 4K via `--scale=2`):**
```bash
cd studio-3d && npm run sync-manifest
npx remotion render src/index.ts EarthStopsRotating ../out/video-3d-4k-raw.mp4 \
  --codec=h264 --pixel-format=yuv420p --crf=20 --scale=2 --gl=swangle --concurrency=2
cd ..
python3 scripts/render_short.py path/to/manifest.json \
  --video-raw out/video-3d-4k-raw.mp4 -o out/final-short-4k.mp4
```

**Post-Render Verification & Drive Delivery:**
1. Confirm `ffprobe` prints `2160x3840` (or `1080x1920`), `h264`, `yuv420p`, `aac`, `48000 Hz`, `2` channels, drift `<= 50 ms`.
2. Confirm `ebur128` prints `~ -14.0 LUFS`, true peak `<= -1.0 dBFS`.
3. Extract and visually inspect sample frames (including watermark placement and caption legibility).
4. Upload privately to Google Drive:
   ```bash
   gdrive mutate upload out/final-short-4k.mp4 --json
   gdrive readonly url <FILE_ID>
   ```
5. Bookmark the Drive URL for one-tap download on the user's phone for manual YouTube upload.
