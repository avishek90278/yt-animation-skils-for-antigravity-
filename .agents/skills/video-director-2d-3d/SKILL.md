---
name: video-director-2d-3d
description: >-
  Directs 2D and 3D educational/explanation videos from a user topic or story by
  generating a deterministic scene-by-scene storyboard in the Zack D. Films-inspired
  cutaway explainer style, routing each scene to Remotion (2D motion graphics),
  Three.js (3D scenes and camera moves), Manim (diagrams and math), or a layered
  hybrid, defining exact timing cues, applying the "avi D. Flim" watermark, and
  enforcing mobile-readable 4K (2160x3840, 9:16, 30fps) caption rules. Use whenever
  planning, scripting, storyboarding, or creating an explainer video / YouTube Short.
---

# Video Director (2D / 3D / Math — 4K Cutaway Explainer Default)

Converts a user's topic or story into a deterministic, machine-validated `manifest.json` storyboard and multi-engine render plan before audio synthesis or video rendering begins.

Read the house style guide before scripting: [zack-style-blueprint.md](./references/zack-style-blueprint.md).

## Pipeline Contract

Always execute in this fixed order:
1. **`video-director-2d-3d`** (this skill): Topic/story → `manifest.json` storyboard, cutaway shot cadence, engine routing, `"avi D. Flim"` watermark, 4K `9:16` caption rules.
2. **`audio-sync-pipeline`**: Synthesize/measure 3-layer `48000 Hz` audio (VO, SFX, ducked BGM) and align exact frame counts to measured narration before rendering.
3. **`cloud-render-gate`**: Render full **4K `2160x3840` (`9:16`, `30fps`)** MP4 on the **Antigravity Cloud VM** (Option A `scripts/render_short.py` or Option B `studio-3d/` with `--scale=2`) and deliver privately to **Google Drive** for manual download and manual YouTube upload.

Start from [manifest.json](../../../templates/explanation-video/manifest.json) and validate against [manifest.schema.json](../../../templates/explanation-video/manifest.schema.json).

## Step-by-Step Procedure

### 1. Define Core Video Parameters

Lock these defaults unless the user explicitly overrides them:
- **Canvas**: **`2160x3840` (4K `9:16` vertical)**, **`fps: 30`** (`1080x1920` allowed for fast drafts; allowed `fps`: `24`, `30`, `60`).
- **Duration Budget**: `35–58s` for Shorts/Reels (`1050–1740` frames at `30 fps`); keep `hook` under `3.5s` (`105` frames).
- **Speaking Rate Target**: `140–160` WPM (`~2.3–2.65` words/sec), brisk, direct, active-voice documentary tone.
- **Cutaway Rule**: Aim for `50–60%` cutaway/cross-section shots showing hidden internal mechanisms, forces, or structures (see [zack-style-blueprint.md](./references/zack-style-blueprint.md)).
- **Channel Watermark**: Always include top-level:
  ```json
  "watermark": {
    "enabled": true,
    "text": "avi D. Flim",
    "position": "top-left",
    "opacity": 0.65
  }
  ```
- **Distribution Mode**: Always `"upload_mode": "manual_download_only"`. Never configure automated YouTube uploads, OAuth flows, or publish scripts.
- **Originality**: Original scripts, original 3D/generated visuals, and original synthesized/licensed audio only.

### 2. Build the Scene-by-Scene Storyboard

Use the deterministic narrative arc (`scene-01`, `scene-02`, ..., 1-based `order`):

| Purpose | Typical Share | Role | Required Visual Beat |
| --- | --- | --- | --- |
| `hook` | 5–10% (`<= 3.5s`) | Immediate *"what if / how does"* physical question | Motion on frame 1; zero intro logo card |
| `concept` | 15–20% | Establish familiar object/context | Clean 3D hero view; zero equations |
| `mechanism` | 30–40% | Step-by-step internal cause-and-effect | Cutaway/cross-section views synced to clauses |
| `proof` / `example` | 15–25% | Peak consequence, twist, or edge case | Dramatic camera push, scale shift, or slow-mo hit |
| `recap` / `cta` | 10–15% | Crisp concluding takeaway | Clean static end frame for `>= 24–30` frames (`0.8–1.0s`) |

Rule: One core idea per scene. Write spoken numbers/formulas phonetically in `narration_text` (no unpronounceable math symbols inside TTS text).

### 3. Route Each Scene to the Right Rendering Engine

| Need | `engine` | Recommended Stack / Workflow |
| --- | --- | --- |
| Fast photorealistic/stylized 3D keyframe renders + Ken Burns + crisp overlays | `remotion` / `threejs` | Option A: Generate clean text-free `9:16` 3D CG stills + `scripts/render_short.py --target-4k` |
| True continuous 3D camera moves, rotating globes, particle/wave simulations, vector ribbons | `threejs` | Option B: `studio-3d/` (`@remotion/three` + procedural textures + `--scale=2` for 4K) |
| Equations, derivations, geometric proofs, cutaway diagram callouts | `manim` | Manim CE (`--resolution 2160,3840 --fps 30 --transparent`) |
| Spatial 3D + diagram/HUD overlay in the same shot | `hybrid` | Remotion master compositing ordered `layers` (e.g., `["threejs", "remotion"]`) |

Determinism rules: drive Remotion/Three.js strictly from `useCurrentFrame() / fps`, use seeded PRNG (no `Math.random()`), specify `visual_spec.camera` for every `threejs` or `hybrid` scene containing `threejs`, and keep generated images completely free of baked text or watermarks.

### 4. Enforce Exact Timing Cues

1. Start `scene-01` at `start_frame: 0`; `end_frame = start_frame + duration_frames`; contiguous with zero gaps/overlaps.
2. `duration_frames = round(duration_sec * fps)`; `duration_sec = round(duration_frames / fps, 3)`.
3. Reserve `pad_start_sec: 0.15` and `pad_end_sec: 0.25` in `voiceover.segments[]`, leaving `measured_duration_sec: null` and `alignment_status: "pending_tts"` until `audio-sync-pipeline` measures actual audio.
4. Anchor `sfx.cues` strictly inside `[scene.start_frame, scene.end_frame)`.

### 5. Enforce Proportional Mobile-Readable 9:16 Safe Zones

Scale safe zones cleanly by `scale = width / 1080`:

| Rule | 4K (`2160x3840`, default) | 1080p (`1080x1920`, draft) |
| --- | --- | --- |
| `top_px` | `>= 360` | `>= 180` |
| `bottom_px` | `>= 640` | `>= 320` |
| `left_px` | `>= 144` | `>= 72` |
| `right_px` | `>= 288` | `>= 144` |
| `min_font_size_px` | `>= 112` | `>= 56` |
| `max_chars_per_line` / `max_lines` / `max_cps` | `<= 28` / `<= 2` / `<= 17.0` | Same |

Contrast ratio `>= 7:1` (white `#FFFFFF` bold text with dark pill/shadow). Captions match `scenes[].narration_text` verbatim.

### 6. Validate Before Hand-off

```bash
python3 .agents/skills/audio-sync-pipeline/scripts/validate_sync.py path/to/manifest.json
```

Do not start final rendering until `--require-measured` exits `0`.
