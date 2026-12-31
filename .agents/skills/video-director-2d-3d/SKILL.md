---
name: video-director-2d-3d
description: >-
  Directs 2D and 3D educational/explanation videos from a raw topic by generating a
  deterministic scene-by-scene storyboard, routing each scene to Remotion (2D motion
  graphics), Three.js (3D scenes and camera moves), Manim (math and diagrams), or a
  layered hybrid, defining exact timing cues, and enforcing mobile-readable 9:16
  caption rules. Use this skill whenever the user asks to plan, script, storyboard,
  architect, or create a 2D/3D explainer video, YouTube Short, reel, or animated
  educational clip for manual download and upload.
---

# Video Director (2D / 3D / Math)

Converts a topic into a deterministic, machine-validated `manifest.json` storyboard and multi-engine render architecture before any audio generation or cloud video rendering begins.

## Pipeline Contract

Always execute in this fixed order:
1. **`video-director-2d-3d`** (this skill): Topic -> `manifest.json` storyboard, engine routing, timing cues, mobile-readable caption rules.
2. **`audio-sync-pipeline`**: Enforce the 3-layer audio plan (VO, SFX, ducked BGM) and align exact frame counts to measured narration audio before rendering.
3. **`cloud-render-gate`**: Configure off-device rendering (GitHub Actions `workflow_dispatch`, Kaggle Notebook, or lightweight Termux FFmpeg via `scripts/render_short.py`) to produce a downloadable `1080x1920` (`9:16`) `final-short.mp4` for manual download and manual upload by the owner.

Start from the repository template at [manifest.json](../../../templates/explanation-video/manifest.json) and validate against [manifest.schema.json](../../../templates/explanation-video/manifest.schema.json).

## Step-by-Step Procedure

### 1. Define Core Video Parameters

Lock these defaults unless the user explicitly overrides them:
- **Canvas**: `1080` × `1920` (`9:16` vertical), `fps: 30` (allowed: `24`, `30`, `60`).
- **Duration Budget**: `30–60s` for Shorts/Reels (`900–1800` frames at `30 fps`); keep `hook` under `5.0s` (`150` frames).
- **Speaking Rate Target**: `135–155` WPM (`~2.25–2.6` words/sec) so narration breathes naturally and stays readable on mobile screens.
- **Scene Cadence**: `5–7` contiguous scenes for a 30–60s video (`4–10s` per scene).
- **Distribution Mode**: Always set top-level `"upload_mode": "manual_download_only"`. Never configure automated YouTube uploads, OAuth flows, or publish scripts.
- **Output Contract**: Record top-level `schema_version`, `project_id` (kebab-case), `title`, `topic`, `language` (BCP-47), `fps`, `resolution`, `upload_mode`, `sync_policy`, `scenes`, `voiceover`, `sfx`, `bgm`, and `render_target`.

### 2. Build the Scene-by-Scene Storyboard

Use the deterministic narrative arc below. Assign each scene a unique `id` (`scene-01`, `scene-02`, ...), 1-based `order`, and `purpose`:

| Purpose | Typical Share | Role | Required Visual Beat |
| --- | --- | --- | --- |
| `hook` | 10–15% (≤ 5s) | Pattern interrupt + open question | High-contrast headline + motion in first 12 frames (0.4s) |
| `concept` | 15–25% | Establish mental model / intuition | Single focal metaphor; zero equations yet |
| `mechanism` | 20–30% | Step-by-step causal or math breakdown | Progressive reveal synced to spoken clauses |
| `proof` / `example` | 15–25% | Visual payoff / concrete verification | Side-by-side or morph confirming the hook |
| `recap` / `cta` | 10–15% | One-line takeaway + optional action | Clean static end frame for ≥ 30 frames (1.0s) |

Rule: Never exceed one core idea per scene. Keep `narration_text` conversational, active-voice, and free of unpronounceable symbols (write `"four over pi n"`, not `"4/(πn)"`, while placing the rendered math in `visual_spec` / Manim).

### 3. Route Each Scene to the Right Rendering Engine

Select `engine` deterministically using this routing matrix:

| Need | `engine` | Recommended Stack / Pattern | Output Format for Composition |
| --- | --- | --- | --- |
| Kinetic typography, UI cards, charts, callouts, hook, recap, captions | `remotion` | Remotion React components (`useCurrentFrame`, `spring`, `interpolate`) | Master timeline composition (`1080x1920`, `30 fps`) |
| Spatial geometry, rotating assemblies, physics intuition, depth parallax, camera moves | `threejs` | `@remotion/three` (`ThreeCanvas`) or headless Three.js WebGL pass with deterministic frame clock | Master layer or RGBA PNG/ProRes 4444 pass |
| Equations, derivations, vector fields, geometric proofs, graph morphing | `manim` | Manim Community Edition (`--resolution 1080,1920 --fps 30 --transparent`) | Transparent `.mov` (ProRes 4444 / `qtrle`) or `.webm` overlay |
| Spatial 3D + equation overlay + kinetic labels in the same shot | `hybrid` | Remotion master compositing ordered `layers` (e.g., `["threejs", "manim", "remotion"]`) | Stacked z-index layers in Remotion |

#### Determinism Rules for Engines
- **Remotion**: Drive all motion strictly from `useCurrentFrame()` and `useVideoConfig()`. Never use `requestAnimationFrame`, `Date.now()`, unseeded `Math.random()`, or CSS transitions/animations.
- **Three.js**: Advance animation strictly by `frame / fps`. Disable unseeded physics jitter. Always specify `visual_spec.camera` (`move`, `fov`, `from`, `to`, `easing`) for every `threejs` or `hybrid` scene containing `threejs`.
- **Manim**: Use exact `run_time` values summing to `scene.duration_sec` (within `±0.001s`). Match background transparency (`-t`) when composited over Remotion/Three.js, or lock hex background color to the scene palette.

### 4. Enforce Exact Timing Cues

1. Start `scene-01` at `start_frame: 0`.
2. For every scene `i`:
   - `duration_frames = round(duration_sec * fps)` (must be integer > 0).
   - `duration_sec = round(duration_frames / fps, 3)`.
   - `end_frame = start_frame + duration_frames`.
   - For `i > 1`: `scene[i].start_frame == scene[i-1].end_frame` (no gaps, no overlaps).
3. Record `transition_out` (`type`: `"cut" | "crossfade" | "whip" | "zoom"`, `duration_frames`: `0` for `cut`, `6–12` frames otherwise). Transitions must never shorten spoken narration windows.
4. Set `voiceover.segments[i]` initial timing with `pad_start_sec: 0.15` and `pad_end_sec: 0.25` reserved inside the scene window, leaving `measured_duration_sec: null` and `alignment_status: "pending_tts"` until `audio-sync-pipeline` measures the actual audio files.
5. Attach `sfx.cues` trigger frames strictly inside `[scene.start_frame, scene.end_frame)` at visual beats (`scene_enter`, `reveal`, `equation_write`, `camera_move`, `emphasis`, `transition`, `cta`).

### 5. Enforce Mobile-Readable 9:16 Caption & Safe-Zone Rules

Mobile short-form players overlay chrome over the frame edges. Every scene's `caption_cue` MUST enforce:

- **Safe Zone (`1080x1920`)**:
  - `top_px >= 180` (status bar, search/title chrome)
  - `bottom_px >= 320` (channel handle, description, scrub bar)
  - `left_px >= 72` (edge bleed)
  - `right_px >= 144` (right-side interaction icon rail)
- **Mobile Typography & Readability Caps**:
  - Minimum font size: `56 px` bold sans-serif on the `1080x1920` canvas (`line-height: 1.15`).
  - `max_chars_per_line <= 28`
  - `max_lines <= 2`
  - `max_cps <= 17.0` characters per second (`len(narration_text) / scene.duration_sec <= 17.0`)
  - Contrast ratio >= `7:1` (e.g., `#FFFFFF` text on `#000000` pill at ≥ 65% opacity, or ≥ 4px dark stroke).
- **Caption Source of Truth**: Derive displayed captions strictly from `scenes[].narration_text` (or word-level timestamps aligned to the TTS file from `audio-sync-pipeline`). Never paraphrase captions differently from spoken narration.

### 6. Validate Before Hand-off

Run the structural validator before handing `manifest.json` to `audio-sync-pipeline`:

```bash
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json
```

Do NOT hand off to `cloud-render-gate` for final rendering until both structural validation and `--require-measured` audio sync validation exit `0`.

## Output Deliverables

When invoked for a new topic, produce:
1. Project-local `manifest.json` adhering strictly to [manifest.schema.json](../../../templates/explanation-video/manifest.schema.json) with `"upload_mode": "manual_download_only"`.
2. A concise storyboard summary table (`Scene | Engine | Frames | Sec | Visual Beat | Narration`) for human review.
3. Explicit hand-off to `audio-sync-pipeline` next.
