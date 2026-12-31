# Running `studio-3d` (Remotion + Three.js + Manim) on Kaggle or Desktop

This project renders the **real animated 3D `1080x1920` (`30 fps`)** science documentary (*What If Earth Suddenly Stopped Rotating?*) off-device with zero external asset URLs, zero API keys, and manual download only.

> Do **not** run Remotion/Three.js/Manim on Termux mobile devices (`thermal_guard.allow_local_mobile_render: false`). Use a free Kaggle Notebook or a desktop computer.

## Option 1 — Free Kaggle Notebook (Turnkey Copy-Paste Cells)

Before running Cell 1 in Kaggle:
1. Click **Create → New Notebook** (at https://www.kaggle.com/code).
2. In the right sidebar under **Notebook options**:
   - Turn **Internet** **ON** (needed for `git clone`, `apt-get`, `npm install`, and `edge-tts`).
   - Accelerator: **None (CPU)** works cleanly with `--gl=swangle` (or **GPU T4 x2** if available; keep `--gl=swangle` on headless Linux unless EGL drivers are configured).

**Cell 1 — Clone repo & install Node 22 + FFmpeg + Chrome deps:**
```bash
!git clone https://github.com/avishek90278/yt-animation-skils-for-antigravity-.git /kaggle/working/studio
%cd /kaggle/working/studio/studio-3d
!apt-get update -qq && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1
!apt-get install -y --no-install-recommends libasound2t64 || apt-get install -y --no-install-recommends libasound2
!curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && apt-get install -y -qq nodejs
!npm install --no-audit --no-fund
```

**Cell 2 — Generate real neural voiceover + SFX + ducked drone WAVs:**
```bash
%cd /kaggle/working/studio
!pip install -q edge-tts
!mkdir -p assets/earth-stop/audio

import asyncio, json, pathlib, subprocess, edge_tts
manifest = json.loads(pathlib.Path("templates/explanation-video/manifest.json").read_text(encoding="utf-8"))
out_dir = pathlib.Path("assets/earth-stop/audio")
async def gen_vo():
    for sc in manifest["scenes"]:
        mp3 = out_dir / f"vo-{sc['id']}.mp3"
        wav = out_dir / f"vo-{sc['id']}.wav"
        await edge_tts.Communicate(sc["narration_text"], voice="en-US-ChristopherNeural", pitch="-2Hz").save(str(mp3))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
        mp3.unlink(missing_ok=True)
await gen_vo()

!ffmpeg -y -v error \
  -f lavfi -i "aevalsrc='0.75*sin(2*PI*(68*exp(-2.2*t)+26)*t)*exp(-1.15*t)+0.25*sin(2*PI*(34)*t)*exp(-0.7*t)':s=48000:d=2.2" \
  -f lavfi -i "anoisesrc=color=brown:r=48000:d=2.2:seed=42" \
  -filter_complex "[1:a]lowpass=f=240,volume=0.95,afade=t=in:st=0:d=0.015,afade=t=out:st=0.08:d=2.0[n];[0:a]lowpass=f=180,volume=1.1[s];[s][n]amix=inputs=2:normalize=0,aformat=sample_rates=48000:channel_layouts=stereo,alimiter=limit=0.89[out]" \
  -map "[out]" -ar 48000 -ac 2 -c:a pcm_s16le assets/earth-stop/audio/sfx_impact.wav

!ffmpeg -y -v error \
  -f lavfi -i "anoisesrc=color=brown:r=48000:d=4.5:seed=101" \
  -f lavfi -i "anoisesrc=color=pink:r=48000:d=4.5:seed=202" \
  -filter_complex "[0:a]bandpass=f=260:w=220,tremolo=f=0.35:d=0.55,volume=0.95[b];[1:a]bandpass=f=820:w=520,tremolo=f=0.55:d=0.65,volume=0.22[p];[b][p]amix=inputs=2:normalize=0,lowpass=f=1400,afade=t=in:st=0:d=0.35,afade=t=out:st=3.6:d=0.9,aformat=sample_rates=48000:channel_layouts=stereo,alimiter=limit=0.89[out]" \
  -map "[out]" -ar 48000 -ac 2 -c:a pcm_s16le assets/earth-stop/audio/sfx_wind.wav

!ffmpeg -y -v error \
  -f lavfi -i "sine=frequency=55.0:sample_rate=48000:duration=48" \
  -f lavfi -i "sine=frequency=82.41:sample_rate=48000:duration=48" \
  -f lavfi -i "sine=frequency=110.0:sample_rate=48000:duration=48" \
  -f lavfi -i "sine=frequency=130.81:sample_rate=48000:duration=48" \
  -f lavfi -i "anoisesrc=color=pink:r=48000:d=48:seed=7" \
  -filter_complex "[0:a]volume=0.34,tremolo=f=0.12:d=0.25[a0];[1:a]volume=0.22,tremolo=f=0.15:d=0.3[a1];[2:a]volume=0.16,tremolo=f=0.10:d=0.35[a2];[3:a]volume=0.10,tremolo=f=0.18:d=0.4[a3];[4:a]lowpass=f=220,volume=0.20,tremolo=f=0.13:d=0.4[an];[a0][a1][a2][a3][an]amix=inputs=5:normalize=0,lowpass=f=480,aecho=0.8:0.75:120|260:0.28|0.18,aformat=sample_rates=48000:channel_layouts=stereo,alimiter=limit=0.85[out]" \
  -map "[out]" -ar 48000 -ac 2 -c:a pcm_s16le assets/earth-stop/audio/bgm_drone.wav
print("Audio ready!")
```

**Cell 3 — Render the full 38.5s animated 3D video (`1080x1920`, `30 fps`, `H.264`):**
```bash
%cd /kaggle/working/studio/studio-3d
!npm run sync-manifest
!npx remotion render src/index.ts EarthStopsRotating /kaggle/working/video-3d-raw.mp4 \
  --codec=h264 --pixel-format=yuv420p --crf=20 --gl=swangle --concurrency=2
```

**Cell 4 — Auto-mix 3-layer ducked audio (`-14.0 LUFS`) onto the 3D video & verify:**
```bash
%cd /kaggle/working/studio
!python3 scripts/render_short.py templates/explanation-video/manifest.json \
  --video-raw /kaggle/working/video-3d-raw.mp4 \
  -o /kaggle/working/earth-stops-rotating-3d.mp4
```

**Download**: In Kaggle's right panel, open **Output → `/kaggle/working/` → `earth-stops-rotating-3d.mp4` → Download**, watch it, and upload manually in YouTube Studio.

## Option 2 — Desktop Computer

```bash
cd studio-3d
npm install
npm run sync-manifest
npm run typecheck
npm run studio        # Interactive 3D preview & scrub
npm run render        # Writes ../out/earth-stops-rotating-3d.mp4
```

On desktop GPUs, pass `--gl=angle` to `npx remotion render` for much faster rendering.

## Optional Manim Transparent Math Overlays

```bash
pip install manim
manim render --resolution 1080,1920 --fps 30 --transparent \
  studio-3d/manim/terminator_physics.py EquatorialVelocityMath
manim render --resolution 1080,1920 --fps 30 --transparent \
  studio-3d/manim/terminator_physics.py SixMonthTerminatorDiagram
```
