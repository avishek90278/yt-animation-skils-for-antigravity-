# 2D/3D Explanation Video Studio for Antigravity (Public & Secret-Free)

A permanent, reusable Antigravity skill pack for producing original Zack D. Films–inspired **`2160x3840` (4K, `9:16`, `30 fps`)** 2D/3D cutaway explanation videos with synced 3-layer audio and the **`avi D. Flim`** watermark — rendered primarily on the **Antigravity Cloud VM** and delivered privately to **Google Drive** for manual download and manual YouTube upload (`1080x1920` remains supported for drafts/legacy).

## Public-Repo Security & Lean Billing Policy

- **Secret-free public repository**: Never commit or log API keys, tokens, credentials, `.env*`, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data. Enforced by [.gitignore](.gitignore) and the automated secret-hygiene gate in [.github/workflows/render-short.yml](.github/workflows/render-short.yml).
- **Manual download only**: `"upload_mode": "manual_download_only"` everywhere. **No** YouTube Data API v3 upload scripts, **no** OAuth flows, and **no** auto-publish code. Drive uploads remain private (`gdrive mutate upload`) unless you explicitly ask to share.
- **Lean cloud runners**: Primary backend is `cloud_vm_gdrive`. Backup backends are **Kaggle Notebooks**, lightweight **Termux FFmpeg**, and **GitHub Actions** (`ubuntu-latest` only with `retention-days: 1`).

## Included Skills (`.agents/skills/`)

| Skill | Path | Responsibility |
| --- | --- | --- |
| **`video-director-2d-3d`** | [.agents/skills/video-director-2d-3d/SKILL.md](.agents/skills/video-director-2d-3d/SKILL.md) | Topic -> scene-by-scene storyboard for **4K `2160x3840`** (`9:16`, `30 fps`) Shorts using Remotion + Three.js + Manim, [zack-style-blueprint.md](.agents/skills/video-director-2d-3d/references/zack-style-blueprint.md), timing cues, `avi D. Flim` watermark, and mobile-readable captions. |
| **`audio-sync-pipeline`** | [.agents/skills/audio-sync-pipeline/SKILL.md](.agents/skills/audio-sync-pipeline/SKILL.md) | 3-layer audio plan (narration/TTS, SFX cues, sidechain-ducked BGM) + exact frame-to-audio duration alignment and [validate_sync.py](.agents/skills/audio-sync-pipeline/scripts/validate_sync.py). |
| **`cloud-render-gate`** | [.agents/skills/cloud-render-gate/SKILL.md](.agents/skills/cloud-render-gate/SKILL.md) | Multi-backend render gate prioritizing `cloud_vm_gdrive` (private Drive delivery), with backups `kaggle`, lightweight `termux_ffmpeg`, and `github_actions` (`ubuntu-latest`, `retention-days: 1`). |

## Render Commands (`Cloud VM -> Google Drive` / `Kaggle` / `Termux`)

```bash
# Option A (FFmpeg keyframes + Ken Burns + 3-layer audio) in 4K with avi D. Flim watermark
python3 scripts/render_short.py templates/explanation-video/test-manifest.json \
  --target-4k --watermark "avi D. Flim" -o out/final-short-4k.mp4

# Option B (Remotion + Three.js WebGL 3D studio) in 4K raw, then mux 3-layer audio (no double watermark)
npm --prefix studio-3d run render:4k
python3 scripts/render_short.py templates/explanation-video/manifest.json \
  --video-raw out/earth-stops-rotating-4k-raw.mp4 --target-4k -o out/earth-stops-rotating-4k.mp4

# Legacy / lightweight Termux FFmpeg (once: pkg install python ffmpeg ttf-dejavu)
python3 scripts/render_short.py templates/explanation-video/manifest.json \
  --profile termux --allow-unmeasured -o out/earth-stops-rotating.mp4

# Kaggle Notebook (if needed: !apt-get update && apt-get install -y ffmpeg fonts-dejavu-core)
python3 scripts/render_short.py templates/explanation-video/test-manifest.json \
  --profile kaggle -o /kaggle/working/final-short.mp4
```

## Starter Template & Workflow

- [templates/explanation-video/test-manifest.json](templates/explanation-video/test-manifest.json): Aligned 1-scene (`1080x1920`, `30 fps`, `5.0s`) smoke-test manifest that passes `--require-measured` with `0` warnings.
- [templates/explanation-video/manifest.json](templates/explanation-video/manifest.json): 5-scene (`1080x1920`, `30 fps`, `38.5s` aligned) *What If Earth Suddenly Stopped Rotating?* documentary manifest with keyframes (`assets/earth-stop/scenes/`), 3-layer audio paths (`assets/earth-stop/audio/`), Termux target `out/earth-stops-rotating.mp4`, and `"upload_mode": "manual_download_only"`.
- [templates/explanation-video/manifest.schema.json](templates/explanation-video/manifest.schema.json): JSON Schema (Draft 2020-12) contract supporting `1080x1920` and `2160x3840`, optional `watermark`, and `cloud_vm_gdrive`.
- [.github/workflows/render-short.yml](.github/workflows/render-short.yml): Manual `workflow_dispatch` workflow on `ubuntu-latest` (`retention-days: 1`).

## Local Validation Commands

```bash
# Structural check on starter template
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/manifest.json

# Strict pre-render gate
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/test-manifest.json --require-measured
```

## Automatic Reuse in Future Sessions

Antigravity automatically discovers `AGENTS.md` and `.agents/skills/*/SKILL.md` in this repository. Provide any topic or story and the agent will follow the Zack D. Films–inspired blueprint, render at 4K `2160x3840` (`9:16`, `30 fps`) with the `avi D. Flim` watermark, and deliver the finished MP4 privately to Google Drive.
