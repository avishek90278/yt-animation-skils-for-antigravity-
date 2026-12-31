# 2D/3D Explanation Video Studio for Antigravity (Public & Secret-Free)

A permanent, reusable Antigravity skill pack for producing deterministic `1080x1920` (`9:16`) 2D, 3D, and math explanation videos with synced 3-layer audio, rendered off-device in GitHub Actions as lean downloadable MP4 artifacts for **manual download and manual YouTube upload**.

## Public-Repo Security & Lean Billing Policy

- **Secret-free public repository**: Never commit or log API keys, tokens, credentials, `.env*`, `*.key`, `*.pem`, `credentials.json`, `token.json`, or personal data. Enforced by [.gitignore](.gitignore) and the automated secret-hygiene gate in [.github/workflows/render-short.yml](.github/workflows/render-short.yml).
- **Manual download only**: `"upload_mode": "manual_download_only"` everywhere. **No** YouTube Data API v3 upload scripts, **no** OAuth flows, and **no** auto-publish code.
- **Lean cloud runners**: Standard `ubuntu-latest` runner only (never macOS or larger runners), with `retention-days: 1` on every `actions/upload-artifact` upload.

## Included Skills (`.agents/skills/`)

| Skill | Path | Responsibility |
| --- | --- | --- |
| **`video-director-2d-3d`** | [.agents/skills/video-director-2d-3d/SKILL.md](.agents/skills/video-director-2d-3d/SKILL.md) | Topic -> scene-by-scene storyboard for `1080x1920` (`9:16`) Shorts using Remotion + Three.js + Manim, timing cues, and mobile-readable captions. |
| **`audio-sync-pipeline`** | [.agents/skills/audio-sync-pipeline/SKILL.md](.agents/skills/audio-sync-pipeline/SKILL.md) | 3-layer audio plan (narration/TTS, SFX cues, sidechain-ducked BGM) + exact frame-to-audio duration alignment and [validate_sync.py](.agents/skills/audio-sync-pipeline/scripts/validate_sync.py). |
| **`cloud-render-gate`** | [.agents/skills/cloud-render-gate/SKILL.md](.agents/skills/cloud-render-gate/SKILL.md) | Off-device `workflow_dispatch` render gate (`ubuntu-latest`, `retention-days: 1`) producing downloadable `final-short.mp4` artifacts with zero YouTube API calls. |

## Starter Template & Workflow

- [templates/explanation-video/manifest.json](templates/explanation-video/manifest.json): Sample 5-scene (`1080x1920`, `30 fps`, `36.0s`) manifest containing `scenes`, `voiceover`, `sfx`, `bgm`, `render_target`, and `"upload_mode": "manual_download_only"`.
- [templates/explanation-video/manifest.schema.json](templates/explanation-video/manifest.schema.json): JSON Schema (Draft 2020-12) contract.
- [.github/workflows/render-short.yml](.github/workflows/render-short.yml): Manual `workflow_dispatch` workflow on `ubuntu-latest` that verifies the repo has no secrets, validates `manifest.json`, muxes `out/final-short.mp4` (or renders a 5-second `1080x1920` FFmpeg starter test clip if the full project isn't scaffolded yet), verifies specs with `ffprobe`, and uploads `final-short.mp4` with `retention-days: 1`.

## Local Validation Commands

```bash
# Structural check on starter template (warns on pending_tts before audio generation)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/manifest.json

# Strict pre-render gate (fails unless all VO segments are measured & aligned)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured

# Optional live file duration check with ffprobe
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured --probe-files --base-dir path/to/project
```

## Automatic Reuse in Future Sessions

Antigravity automatically discovers `AGENTS.md` and `.agents/skills/*/SKILL.md` in this repository. Ask for any explainer topic and the agent will follow all three skills and public-repo invariants automatically.
