---
name: audio-sync-pipeline
description: >-
  Enforces a deterministic 3-layer audio plan (narration/TTS track, SFX cues, and
  sidechain-ducked background music) plus exact frame-to-audio duration alignment
  before cloud rendering. Use this skill whenever generating voiceovers, planning
  SFX/BGM mixing, aligning scene lengths to audio durations, running FFmpeg audio
  mastering, or validating manifest.json before handing off to cloud-render-gate.
---

# Audio Sync Pipeline

Enforces a 3-layer broadcast-ready audio mix and verifies exact frame-to-audio alignment in `manifest.json` before any video render is permitted on the Antigravity Cloud VM (`cloud_vm_gdrive`), Kaggle, Termux FFmpeg (`scripts/render_short.py`), or GitHub Actions.

## The 3-Layer Audio Architecture

Every video MUST contain all three layers at `48000 Hz` sample rate:

| Layer | Manifest Key | Channels | Nominal Target | Purpose & Rule |
| --- | --- | --- | --- | --- |
| **Layer 1: Narration / TTS** | `voiceover` | `1` (mono, centered) | `-16.0 LUFS` | Primary timing master. Exact text matches `scenes[].narration_text`. |
| **Layer 2: SFX Cues** | `sfx` | `1–2` | Peak `<= -6.0 dBFS`, cue gain `-12` to `-3 dB` | Frame-anchored hits (`scene_enter`, `reveal`, `equation_write`, `camera_move`, `emphasis`, `transition`, `cta`). |
| **Layer 3: Background Music** | `bgm` | `2` (stereo) | Base `-18.0 dB`, ducked `<= -28.0 dB` | Verified license only (CC0 / royalty-free). Sidechain-ducked under Layer 1. |

**Final Master Mix Target**:
- Integrated loudness: `-14.0 LUFS` (`loudnorm=I=-14:TP=-1.0:LRA=7`)
- True peak: `<= -1.0 dBTP`
- Loudness range: `~7.0 LU`
- Sample rate: `48000 Hz` AAC `192k` inside MP4 container.

## Mandatory Pre-Render Alignment Rules

Never guess audio durations from word counts when rendering. Follow this exact loop:

1. **Synthesize Layer 1 (Per-Scene TTS)**
   - Generate one lossless WAV (`48000 Hz`, mono, PCM `s16le`) per scene using `voiceover.provider` and `voiceover.voice_id`: `audio/vo/<scene_id>.wav`.
   - Measure exact duration with `ffprobe`:
     ```bash
     ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 audio/vo/scene-01.wav
     ```
   - Write the exact float (rounded to 3 decimals) into `voiceover.segments[i].measured_duration_sec`.

2. **Align Scene Frame Count to Measured Narration**
   - Compute required minimum duration:
     ```text
     required_sec = offset_in_scene_sec + measured_duration_sec + pad_end_sec
     required_frames = ceil(required_sec * fps)
     ```
   - Defaults: `offset_in_scene_sec = voiceover.pad_start_sec` (`0.15s`), `pad_end_sec = voiceover.pad_end_sec` (`0.25s`).
   - If `scene.duration_frames < required_frames`: **expand** `scene.duration_frames = required_frames` (never speed up or clip speech past `1.15x`).
   - If `scene.duration_frames` exceeds `required_frames` by more than `1.5s` (outside `recap`/`cta` holds), tighten the scene to `required_frames + round(0.35 * fps)` to keep pacing crisp.
   - Recompute contiguous frames sequentially from frame `0`:
     - `scene.start_frame = prev_end_frame` (`0` for first scene)
     - `scene.end_frame = scene.start_frame + scene.duration_frames`
     - `scene.duration_sec = round(scene.duration_frames / fps, 3)`
     - `segment.start_sec = round(scene.start_frame / fps + segment.offset_in_scene_sec, 3)`
     - `segment.end_sec = round(segment.start_sec + segment.measured_duration_sec, 3)`
     - Confirm `segment.end_sec <= scene.end_frame / fps`.
   - Mark `segment.alignment_status = "aligned"`.
   - Re-anchor any `sfx.cues` whose `at_frame` fell outside the updated `[scene.start_frame, scene.end_frame)` and recompute `at_sec = round(at_frame / fps, 3)`.

3. **Verify Layer 2 (SFX) Hygiene**
   - Every cue references an existing `scene_id` and `at_frame` strictly satisfies `scene.start_frame <= at_frame < scene.end_frame`.
   - Every cue has `gain_db <= -3.0` and `fade_out_sec >= 0.02` (prevents clicks/pops).
   - Avoid stacking more than 2 SFX cues within 4 frames of each other unless intentional.

4. **Verify Layer 3 (BGM) Ducking**
   - `bgm.ducking.enabled` MUST be `true`.
   - `bgm.ducking.mode` MUST be `"sidechaincompress"`.
   - `bgm.ducked_gain_db <= bgm.base_gain_db - 8.0` (recommended: `-28.0` vs `-18.0`).
   - `bgm.fade_in_sec >= 0.25` and `bgm.fade_out_sec >= 1.0`.
   - `bgm.license` MUST be non-empty and explicitly cleared (never `"unknown"` or unlicensed tracks).

5. **Run Deterministic Gate Before Rendering**
   - Draft / pre-TTS structural check:
     ```bash
     python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json
     ```
   - Strict pre-render gate (blocks if any segment lacks `measured_duration_sec`, is not `"aligned"`, overflows its scene, violates `upload_mode == "manual_download_only"`, contains forbidden auto-upload config, or exceeds drift tolerance `sync_policy.max_total_drift_ms` / `±50 ms`):
     ```bash
     python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured
     ```
   - Optional live media check (verifies actual WAV durations via `ffprobe` match `manifest.json` within `±50 ms`):
     ```bash
     python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json --require-measured --probe-files --base-dir path/to/project
     ```

## Canonical FFmpeg 3-Layer Ducking & Master Mix Recipe

Once validated, build `out/master-audio.wav` matching exact total timeline duration `TOTAL_SEC = last_scene.end_frame / fps`:

1. Place each VO WAV onto the timeline with `adelay=<start_ms>|<start_ms>` and `amix=normalize=0`, pad with `apad=whole_dur=<TOTAL_SEC>`, trim with `atrim=0:<TOTAL_SEC>` -> `vo_bus.wav` (`48000 Hz`, mono, normalized to `-16 LUFS`).
2. Place each SFX cue with `volume=<gain_db>dB`, `afade=t=out:st=<fade_start>:d=<fade_out_sec>`, and `adelay=<at_ms>|<at_ms>`, mix with `amix=normalize=0`, trim to `<TOTAL_SEC>` -> `sfx_bus.wav` (`48000 Hz`, stereo).
3. Loop/trim BGM to `<TOTAL_SEC>` with `volume=<base_gain_db>dB`, `afade=t=in`, `afade=t=out`, then sidechain-duck using `vo_bus.wav`:
   ```bash
   ffmpeg -y -i bgm_pre.wav -i vo_bus.wav \
     -filter_complex "[0:a][1:a]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=250:makeup=1[bgm_ducked]" \
     -map "[bgm_ducked]" -ar 48000 -ac 2 bgm_ducked.wav
   ```
4. Sum all three buses and loudness-normalize to exact video length:
   ```bash
   ffmpeg -y -i vo_bus.wav -i sfx_bus.wav -i bgm_ducked.wav \
     -filter_complex "[0:a]pan=stereo|c0=c0|c1=c0[vo];[vo][1:a][2:a]amix=inputs=3:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.0:LRA=7,apad=whole_dur=${TOTAL_SEC},atrim=0:${TOTAL_SEC}[out]" \
     -map "[out]" -ar 48000 -ac 2 out/master-audio.wav
   ```
5. Verify master duration matches `last_scene.end_frame / fps` within `sync_policy.max_total_drift_ms` (`<= 50 ms`). Keep `out/master-audio.wav` available as an optional preview artifact alongside `out/final-short.mp4`.

## Helper Script

- [validate_sync.py](./scripts/validate_sync.py): Zero-dependency Python 3 validator covering schema fields, contiguous frames, mobile caption CPS/safe zones, 3-layer audio rules, BGM ducking, `ffprobe` media verification, cloud-only thermal guard, and strict `"upload_mode": "manual_download_only"` enforcement.
