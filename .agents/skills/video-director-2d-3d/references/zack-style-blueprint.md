# Zack D. Films–Inspired 3D Explainer Blueprint (Original Productions Only)

Modular style guide for producing fast-paced, crystal-clear **4K `2160x3840` (`9:16`, `30fps`)** vertical 3D/visual explainers branded with the **`avi D. Flim`** watermark.

> **Reference Source Note**: The user provided `https://youtube.com/shorts/PmaT_REOamI` (*"How Vending Machines Work 🤯"*, Zack D. Films, `@zackdfilms`, duration `0:57`, vertical `9:16`). The remote browser session loaded metadata without sign-in/CAPTCHA, while video playback itself returned `"Video unavailable"`. Frame-by-frame playback could not be inspected; this blueprint combines verified metadata (`0:57`, `9:16`) with established principles of high-retention 3D cutaway explainer storytelling.
>
> **Originality Rule**: Recreate the **pacing, clarity, and cutaway storytelling grammar** only. Always write original scripts, generate original 3D scenes/artwork, and synthesize original audio. Never download, reuse, or copy third-party footage, voices, or verbatim scripts.

## 1. Story & Pacing Formula (`35–58s` Target)

| Beat | Timing Window | Narrative Role | Visual Action |
| --- | --- | --- | --- |
| **1. Hook** | `0.0–3.0s` | Direct physical *"What if..."* or *"How does..."* question | Immediate motion on frame 1; zero intro logo slate |
| **2. Setup** | `3.0–8.0s` | Show the familiar everyday/real-world object | Clean exterior 3D hero framing |
| **3–8. Mechanism** | `8.0–42.0s` | Chain of cause-and-effect steps (**1 idea per shot**) | **50–60% cutaway / cross-section shots** slicing open housings, bodies, machines, or planets |
| **9. Twist / Peak** | `42.0–50.0s` | Surprising edge case, limit, or climax | Slow-motion / dramatic camera push or scale shift |
| **10. Payoff** | `50.0–57.0s` | Crisp concluding fact + clean visual resolve | Hold clear end frame for `>= 0.8s` (avoid filler outro) |

- **Shot Cadence**: Aim for a visual cut or camera move every **`1.5–4.5s`** (for a `57s` short: `12–18` beats or `5–8` rich animated scenes with internal camera pushes).
- **Narration Voice & Pace**: Direct, crisp, matter-of-fact documentary delivery (`140–160 WPM`, zero fluff words). Write spoken numbers/formulas phonetically in `narration_text` (e.g., `"four hundred sixty meters per second"`).

## 2. Visual Direction (Clean 3D Cutaway Look)

Use a consistent visual style lock across every scene prompt (Option A keyframes) and Three.js material/lighting setup (Option B):

- **Look**: Clean stylized 3D CG explainer render (not cluttered noisy photography unless the user explicitly asks for photorealism). Smooth legible geometry, simple PBR materials, crisp silhouette separation.
- **Lighting**: Soft even key light + gentle ambient occlusion + subtle colored rim light to separate cutaway layers cleanly against a controlled slate/teal/dark studio backdrop.
- **Cutaways**: Explicitly state **which side is sliced open** and **which internal layers/mechanisms move** (e.g., coin rail, spring coil, ocean crust, planetary core).
- **No baked text**: Never put letters, numbers, labels, logos, or watermarks inside generated scene images; overlay typography, dynamic badges, captions, and the **`avi D. Flim`** watermark cleanly in the renderer.
- **Camera Grammar**: Treat the camera as an active narrator — macro-to-micro push-ins, smooth orbital reveals, tracking shots following the moving object (coin, airflow, wave, bullet, planet), and subtle impact micro-shake only at climax beats.

## 3. Standard 4K Vertical Specs & Watermark (`avi D. Flim`)

| Parameter | Default Standard (4K) | Draft / Legacy (1080p) |
| --- | --- | --- |
| Resolution | **`2160x3840`** (`9:16`) | `1080x1920` (`9:16`) |
| Frame Rate | **`30 fps`** | `30 fps` |
| Codec / Color | H.264 `yuv420p` (TV range), `+faststart` | Same |
| Audio | AAC `48000 Hz` stereo, `-14.0 LUFS`, `<= -1.0 dBTP` | Same |
| Safe Zone `top / bottom / left / right` | **`360 / 640 / 144 / 288 px`** | `180 / 320 / 72 / 144 px` |
| Caption Font Size | **`>= 112 px`** bold white, dark pill/shadow | `>= 56 px` |
| Caption Limits | `<= 28` chars/line, `<= 2` lines, `<= 17` CPS | Same |
| Watermark Text | **`avi D. Flim`** | **`avi D. Flim`** |
| Watermark Style | Top-left safe zone (`x=144, y=360` at 4K; `x=72, y=180` at 1080p), white at `65%` opacity, subtle shadow, `~46 px` at 4K (`~23 px` at 1080p) — never blocks captions or right-rail UI | Same (proportional) |

## 4. Production Delivery Flow

1. User supplies topic/story (and optional custom voice/tone notes).
2. **`video-director-2d-3d`** builds `manifest.json` using this blueprint (`2160x3840`, `30 fps`, `"watermark": {"enabled": true, "text": "avi D. Flim", "position": "top-left", "opacity": 0.65}`, `"upload_mode": "manual_download_only"`).
3. **`audio-sync-pipeline`** synthesizes/measures `48000 Hz` voiceover (`edge-tts` or user WAVs) + SFX + sidechain-ducked BGM, aligns exact frames, and passes `validate_sync.py --require-measured`.
4. **`cloud-render-gate`** renders the finished **4K `2160x3840` MP4** on the **Antigravity Cloud VM** (Option A `scripts/render_short.py` or Option B `studio-3d/` with `--scale=2`) and uploads it privately to **Google Drive** for manual S25 Ultra download and manual YouTube upload.
