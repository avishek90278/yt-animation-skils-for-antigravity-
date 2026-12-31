# 2D/3D Explanation Video Studio for Antigravity (Public & Secret-Free)

A permanent, reusable Antigravity skill pack for producing deterministic `1080x1920` (`9:16`) 2D, 3D, and math explanation videos with synced 3-layer audio, rendered via **Kaggle Notebooks**, **Termux FFmpeg**, or **GitHub Actions** for **manual download and manual YouTube upload**.

## Public-Repo Security & Lean Billing Policy

- **Secret-free public repository**: Never commit or log API keys, tokens, credentials, `.env*`, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data. Enforced by [.gitignore](.gitignore) and the automated secret-hygiene gate in [.github/workflows/render-short.yml](.github/workflows/render-short.yml).
- **Manual download only**: `"upload_mode": "manual_download_only"` everywhere. **No** YouTube Data API v3 upload scripts, **no** OAuth flows, and **no** auto-publish code.
- **Lean cloud runners**: When using GitHub Actions, standard `ubuntu-latest` only with `retention-days: 1`. If GitHub Actions is unavailable (e.g., billing hold), run [scripts/render_short.py](scripts/render_short.py) directly on **Kaggle** or **Termux FFmpeg**.

## Included Skills (`.agents/skills/`)

| Skill | Path | Responsibility |
| --- | --- | --- |
| **`video-director-2d-3d`** | [.agents/skills/video-director-2d-3d/SKILL.md](.agents/skills/video-director-2d-3d/SKILL.md) | Topic -> scene-by-scene storyboard for `1080x1920` (`9:16`) Shorts using Remotion + Three.js + Manim, timing cues, and mobile-readable captions. |
| **`audio-sync-pipeline`** | [.agents/skills/audio-sync-pipeline/SKILL.md](.agents/skills/audio-sync-pipeline/SKILL.md) | 3-layer audio plan (narration/TTS, SFX cues, sidechain-ducked BGM) + exact frame-to-audio duration alignment and [validate_sync.py](.agents/skills/audio-sync-pipeline/scripts/validate_sync.py). |
| **`cloud-render-gate`** | [.agents/skills/cloud-render-gate/SKILL.md](.agents/skills/cloud-render-gate/SKILL.md) | Multi-backend render gate supporting `github_actions` (`ubuntu-latest`, `retention-days: 1`), `kaggle`, and lightweight `termux_ffmpeg` via [render_short.py](scripts/render_short.py). |

## Single-Script Render (`Termux FFmpeg` / `Kaggle` / `Linux`)

```bash
# Auto-detects Termux, Kaggle, or desktop Linux and outputs out/final-short.mp4
python3 scripts/render_short.py templates/explanation-video/test-manifest.json

# Termux FFmpeg (once: pkg install python ffmpeg ttf-dejavu)
python3 scripts/render_short.py templates/explanation-video/test-manifest.json --profile termux
python3 scripts/render_short.py templates/explanation-video/manifest.json --profile termux --allow-unmeasured -o out/earth-stops-rotating.mp4

# Kaggle Notebook (if needed: !apt-get update && apt-get install -y ffmpeg fonts-dejavu-core)
python3 scripts/render_short.py templates/explanation-video/test-manifest.json \
  --profile kaggle -o /kaggle/working/final-short.mp4
```

## Starter Template & Workflow

- [templates/explanation-video/test-manifest.json](templates/explanation-video/test-manifest.json): Aligned 1-scene (`1080x1920`, `30 fps`, `5.0s`) smoke-test manifest that passes `--require-measured` with `0` warnings.
- [templates/explanation-video/manifest.json](templates/explanation-video/manifest.json): 5-scene (`1080x1920`, `30 fps`, `36.0s`) *What If Earth Suddenly Stopped Rotating?* documentary manifest with external 3D clip placeholders (`assets/earth-stop/scenes/`), 3-layer audio paths (`assets/earth-stop/audio/`), Termux target `out/earth-stops-rotating.mp4`, and `"upload_mode": "manual_download_only"`.
- [templates/explanation-video/manifest.schema.json](templates/explanation-video/manifest.schema.json): JSON Schema (Draft 2020-12) contract.
- [.github/workflows/render-short.yml](.github/workflows/render-short.yml): Manual `workflow_dispatch` workflow on `ubuntu-latest` (`retention-days: 1`).

## Local Validation Commands

```bash
# Structural check on starter template (warns on pending_tts before audio generation)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/manifest.json

# Strict pre-render gate (passes with 0 warnings on test-manifest.json)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/test-manifest.json --require-measured
```

## Automatic Reuse in Future Sessions

Antigravity automatically discovers `AGENTS.md` and `.agents/skills/*/SKILL.md` in this repository. Ask for any explainer topic and the agent will follow all three skills and public-repo invariants automatically.
