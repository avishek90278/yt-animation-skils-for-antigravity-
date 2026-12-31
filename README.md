# YouTube 2D/3D Explanation Video Skill Pack for Antigravity

A permanent, reusable Antigravity skill pack for producing deterministic `1080x1920` (`9:16`) 2D, 3D, and math explanation videos with synced 3-layer audio, rendered off-device in GitHub Actions as downloadable MP4 artifacts for **manual download and manual YouTube upload**.

## Strict Policy

- `"upload_mode": "manual_download_only"` everywhere.
- **No** YouTube Data API v3 scripts, **no** OAuth flows, **no** auto-publish code, and **no** automated upload secrets.
- Every cloud render run uploads `final-short.mp4` (`1080x1920`, H.264/AAC, `yuv420p`) as a downloadable GitHub Actions artifact (plus optional audio/scene preview files).

## Included Skills (`.agents/skills/`)

| Skill | Path | Responsibility |
| --- | --- | --- |
| **`video-director-2d-3d`** | [.agents/skills/video-director-2d-3d/SKILL.md](.agents/skills/video-director-2d-3d/SKILL.md) | Topic -> scene-by-scene storyboard, Remotion + Three.js + Manim routing, timing cues, and mobile-readable 9:16 caption rules. |
| **`audio-sync-pipeline`** | [.agents/skills/audio-sync-pipeline/SKILL.md](.agents/skills/audio-sync-pipeline/SKILL.md) | 3-layer audio plan (narration/TTS, SFX cues, sidechain-ducked BGM) + exact frame-to-audio duration alignment and [validate_sync.py](.agents/skills/audio-sync-pipeline/scripts/validate_sync.py). |
| **`cloud-render-gate`** | [.agents/skills/cloud-render-gate/SKILL.md](.agents/skills/cloud-render-gate/SKILL.md) | Off-device `workflow_dispatch` cloud render gate producing downloadable `final-short.mp4` artifacts with zero YouTube API calls. |

## Starter Template & Workflow

- [templates/explanation-video/manifest.json](templates/explanation-video/manifest.json): Sample 5-scene (`30 fps`, `36.0s`, `1080x1920`) manifest containing `scenes`, `voiceover`, `sfx`, `bgm`, `render_target`, and `"upload_mode": "manual_download_only"`.
- [templates/explanation-video/manifest.schema.json](templates/explanation-video/manifest.schema.json): JSON Schema (Draft 2020-12) contract.
- [.github/workflows/render-short.yml](.github/workflows/render-short.yml): Manual `workflow_dispatch` workflow that validates `manifest.json`, renders `out/final-short.mp4` via project hooks, verifies specs with `ffprobe`, and uploads downloadable artifacts.

## Validation Commands

```bash
# Structural check on starter template (warns on pending_tts before audio generation)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/manifest.json

# Strict pre-render gate (fails unless all VO segments are measured & aligned)
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured

# Optional live file duration check with ffprobe
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured --probe-files --base-dir path/to/project
```

## Automatic Reuse in Future Sessions

Antigravity automatically discovers `AGENTS.md` and `.agents/skills/*/SKILL.md` in this repository. Simply ask for a topic (e.g., *"Create a 45-second explainer on how transformers use attention"*) and the agent will follow the 3-stage pipeline automatically and output a downloadable artifact plan.
