# Zack D. Films–Inspired 3D Explainer Blueprint (Original Productions Only)

Modular style guide for producing fast-paced, crystal-clear **4K `2160x3840` (`9:16`, `30fps`)** vertical 3D/visual explainers branded with the **`avi D. Flim`** watermark.

> **Reference Source Note**: The user provided `https://youtube.com/shorts/PmaT_REOamI` (*"How Vending Machines Work 🤯"*, Zack D. Films, `@zackdfilms`, duration `0:57`, vertical `9:16`). Remote sandbox playback returned `"Video unavailable"`, so the user subsequently supplied the full pixel-level visual, camera, shader, lighting, audio, and viral engineering specification directly. This blueprint now documents **two reusable production modes**: **Mode A** (educational cutaway explainer with VO/SFX/ducked BGM + captions) and **Mode B** (deadpan-absurdist continuous "oner" with zero VO/BGM/captions and 100% diegetic Foley).
>
> **Originality Rule**: Recreate the **pacing, shader contrast, continuous camera grammar, tonal whiplash, and deadpan storytelling structure** only. Always write original scripts, invent original parody brands/worlds, generate original 3D/AI visuals, and synthesize original audio. Never download, reuse, or copy third-party footage, voices, characters, or verbatim scripts.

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
| Frame Rate | **`30 fps`** (`30–60 fps` allowed in Mode B) | `30 fps` |
| Codec / Color | H.264 `yuv420p` (TV range), `+faststart` | Same |
| Audio | AAC `48000 Hz` stereo, `-14.0 LUFS`, `<= -1.0 dBTP` | Same |
| Safe Zone `top / bottom / left / right` | **`360 / 640 / 144 / 288 px`** | `180 / 320 / 72 / 144 px` |
| Caption Font Size | **`>= 112 px`** bold white, dark pill/shadow (Mode A only) | `>= 56 px` |
| Caption Limits | `<= 28` chars/line, `<= 2` lines, `<= 17` CPS (Mode A only) | Same |
| Watermark Text | **`avi D. Flim`** | **`avi D. Flim`** |
| Watermark Style | Top-left safe zone (`x=144, y=360` at 4K; `x=72, y=180` at 1080p), white at `65%` opacity, subtle shadow, `~46 px` at 4K (`~23 px` at 1080p) — never blocks captions or right-rail UI | Same (proportional) |

## 4. Production Delivery Flow (Mode A — Educational Explainer)

1. User supplies topic/story (and optional custom voice/tone notes).
2. **`video-director-2d-3d`** builds `manifest.json` using this blueprint (`2160x3840`, `30 fps`, `"watermark": {"enabled": true, "text": "avi D. Flim", "position": "top-left", "opacity": 0.65}`, `"upload_mode": "manual_download_only"`).
3. **`audio-sync-pipeline`** synthesizes/measures `48000 Hz` voiceover (`edge-tts` or user WAVs) + SFX + sidechain-ducked BGM, aligns exact frames, and passes `validate_sync.py --require-measured`.
4. **`cloud-render-gate`** renders the finished **4K `2160x3840` MP4** on the **Antigravity Cloud VM** (Option A `scripts/render_short.py` or Option B `studio-3d/` with `--scale=2`) and uploads it privately to **Google Drive** for manual S25 Ultra download and manual YouTube upload.

## 5. Mode B — Deadpan Seamless "Oner" DNA (Absurdist Micro-Cinema)

Use **Mode B** whenever the user explicitly asks for the **Zack D. Films seamless "oner" / zero-cut / no-VO / no-BGM / deadpan-absurdist** style (superseding Mode A's VO/BGM/caption defaults for that production package):

- **Stylized-Photorealism Hybrid (UE5 / Blender Cycles Aesthetic)**:
  - **Environments, metals, plastics, fluids, scales, dirt**: 100% photorealistic PBR (bump/normal maps, roughness variation, wet mud specular highlights, metallic anisotropy, fluid/foam sims, condensation droplets).
  - **Humans**: Semi-stylized slightly uncanny-valley 3D (lean/lanky limbs, matte SSS skin with rosy flush on cheeks/ears/nose, sculpted hair clumps/cards, expressive slightly exaggerated facial blendshapes).
  - **Comic workers**: Disproportionate stout/dwarf-like men with oversized heads, scruffy beards, shirtless lean-stocky torsos.
  - **Cute critters**: High-detail Pixar-style furry animals (groomed fur strands, huge glossy eyes, oversized ears, playful buck teeth).
- **Color Grading Architecture (Teal/Cyan vs. Warm Gold/Amber/Red)**:
  - Cool backdrop anchors: Deep volumetric teal fog (`#184B63` to `#2B7A99`), crisp azure midday sky (`#1E84C9`), cool slate-grey stone (`#4E5B66`).
  - Warm focal pops: 24k reflective gold (`#F5C33B`), flickering orange-amber fire (`#FF7A1A`), reddish-brown scales/dirt, neon red dispenser glow (`#E62217`).
- **Lens & Post-Processing**:
  - `24–32mm` wide-angle for kinetic chase/tracking shots; snap to `50–85mm` telephoto with heavy creamy circular bokeh for comedic reaction close-ups.
  - Strong directional motion blur on fast tracking, whip-pans, and falls; aggressive physical camera shake on heavy impacts; subtle vignette, faint bloom/halation, crisp rim lighting.
- **#1 Signature Camera Rule — Zero Hard Cuts ("Oner")**:
  - Entire `~55–60s` short is a **single unbroken miniature FPV cinema drone shot**.
  - Physical transitions only: dive directly into slots, tunnels, dark shafts, or holes; pull seamlessly back out of real-world openings.
  - Signature moves: tight lateral tracking, `180°` high-speed orbital sweeps, aggressive whip-pans to punchlines, vertical cranes along ropes, gravity-synced tilt-drops.
- **5-Beat Seamless Loop Structure**:
  1. **Beat 1 (`0–3s`) — Real-World Trigger & Portal Entry**: Mid-action on frame 1 (no static intro/title/fade-in), crisp `0.5s` ASMR anchor sound, camera flies physically into a tiny everyday opening.
  2. **Beat 2 (`3–20s`) — Epic Hidden World & Dark-Slapstick Twist**: High-stakes cinematic tension shattered by a sudden slapstick gag + emotional fake-out + **Easter Egg #1** (~`0.8s` background micro-gag).
  3. **Beat 3 (`20–42s`) — Giant Deadpan Boss & Absurd Manufacturing**: Enormous boss/creature wearing **one tiny ironic accessory** delivers a tense verdict followed by a bizarre/gross-out tactile product-creation process + **Easter Egg #2** (~`0.8s` corner gag).
  4. **Beat 4 (`42–52s`) — Whimsical Tonal Whiplash**: Unexpectedly cute Pixar-style critter finishes packaging → nonsensical riderless-vehicle or Rube Goldberg outdoor journey → plunge down a dark shaft/chute.
  5. **Beat 5 (`52–57s`) — Seamless Exit & Infinite Loop (`>100%` AVD)**: Emerge into mundane real world where oblivious human calmly uses/consumes the cursed-brand parody product (`"ruined forever"` payoff), bridging `00:55.5–00:57.0` physically and sonically right back into Frame 1 (`00:00.0`).
- **Audio Rules (Mode B)**: **ZERO background music**, **ZERO voiceover narration**, **ZERO explanatory on-screen captions**. 100% layered diegetic SFX/Foley shifting acoustic space with the camera (`dry close-mic -> cavernous reverb -> open-air roar -> sub-bass thud -> wet creature foley -> tactile fluid/mechanical FX -> hollow shaft -> crisp real-world payoff`). Minimal dialogue: raw grunts, crowd roars, sighs, at most one whispered 1-word plea (e.g., `"Please..."`).
- **Viral Engineering Checklist**:
  - `3–5s` pattern interrupts (scale, lighting, tone shifts).
  - Continuous open loops + deadpan zero-explanation delivery.
  - Memeable parody product branding + 2 hidden `~0.8s` rewatch Easter eggs.
  - Deliverables always include: 3 curiosity titles (zero spoilers), 1 pinned comment strategy, exact highest-contrast thumbnail frame, and timestamped Easter egg check.
