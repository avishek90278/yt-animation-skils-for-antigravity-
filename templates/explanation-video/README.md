# Explanation Video Starter Template

Copy this folder when starting a new 2D/3D/Manim explanation video meant for **manual download and manual YouTube upload**.

## Files

- `manifest.json`: Sample 5-scene (`1080x1920`, `30 fps`, `36.0s`) manifest containing `scenes`, `voiceover`, `sfx`, `bgm`, `render_target`, and `"upload_mode": "manual_download_only"`.
- `manifest.schema.json`: JSON Schema (Draft 2020-12) defining the contract enforced across all three skills.

## Quick Start

1. Run structural validation (expected to pass with `pending_tts` warnings before audio generation):
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py templates/explanation-video/manifest.json
   ```
2. Generate per-scene mono `48000 Hz` narration WAVs, populate `measured_duration_sec`, align scene frame counts, and set `alignment_status: "aligned"`.
3. Pass the strict pre-render gate:
   ```bash
   python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/your/manifest.json --require-measured --probe-files
   ```
4. Trigger `.github/workflows/render-short.yml` manually (`workflow_dispatch`) on standard `ubuntu-latest` in GitHub Actions to run secret hygiene checks and produce `final-short.mp4` (`1080x1920`, `9:16`, or a 5s FFmpeg starter test clip if the full project isn't scaffolded yet) as a downloadable artifact (`retention-days: 1`). No YouTube API, OAuth, or secrets are used.
