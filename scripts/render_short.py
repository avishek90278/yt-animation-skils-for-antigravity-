#!/usr/bin/env python3
"""Render an explanation-video manifest.json into out/final-short.mp4 (1080x1920, 9:16).

Single zero-dependency Python 3.9+ script supporting:
  - Desktop / Linux CI (default)
  - Kaggle Notebooks (--profile kaggle, e.g. -o /kaggle/working/final-short.mp4)
  - Termux FFmpeg (--profile termux, thermal-safe -preset veryfast -threads 2)

Strict invariants:
  - Enforces upload_mode == "manual_download_only" (zero YouTube API / OAuth / secrets)
  - Validates manifest via validate_sync.py before rendering
  - Mixes real WAV assets when present, or synthesizes a deterministic 3-layer
    sidechain-ducked smoke-test audio track (48000 Hz) for public manifests without WAVs
  - Verifies final-short.mp4 with ffprobe (1080x1920, h264, yuv420p, aac, 48000 Hz, drift)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR_PATH = REPO_ROOT / ".agents" / "skills" / "audio-sync-pipeline" / "scripts" / "validate_sync.py"
DEFAULT_MANIFEST = REPO_ROOT / "templates" / "explanation-video" / "test-manifest.json"
DEFAULT_OUTPUT = REPO_ROOT / "out" / "final-short.mp4"
FORBIDDEN_PUBLISH_KEYS = {"publish", "youtube_upload", "auto_publish", "oauth", "api_upload"}


def detect_profile(requested: str) -> str:
    if requested != "auto":
        return requested
    if os.environ.get("TERMUX_VERSION") or Path("/data/data/com.termux").exists():
        return "termux"
    if os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or Path("/kaggle/working").exists():
        return "kaggle"
    return "desktop"


def check_ffmpeg_tools() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        sys.exit(
            "ERROR: ffmpeg/ffprobe not found on PATH.\n"
            "  - Termux:        pkg install -y python ffmpeg ttf-dejavu\n"
            "  - Ubuntu/Kaggle: sudo apt-get update && sudo apt-get install -y ffmpeg fonts-dejavu-core"
        )
    return ffmpeg, ffprobe


def find_fonts() -> tuple[Path, Path]:
    prefix = Path(os.environ.get("PREFIX", "/usr"))
    bold_candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
        prefix / "share/fonts/TTF/DejaVuSans-Bold.ttf",
        prefix / "share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        Path("/system/fonts/Roboto-Bold.ttf"),
    ]
    regular_candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
        prefix / "share/fonts/TTF/DejaVuSans.ttf",
        prefix / "share/fonts/truetype/dejavu/DejaVuSans.ttf",
        Path("/system/fonts/Roboto-Regular.ttf"),
    ]
    bold = next((p for p in bold_candidates if p.is_file()), None)
    regular = next((p for p in regular_candidates if p.is_file()), None)
    if not bold or not regular:
        sys.exit(
            "ERROR: Could not locate DejaVuSans/Roboto TTF fonts.\n"
            "  - Termux:        pkg install -y ttf-dejavu\n"
            "  - Ubuntu/Kaggle: sudo apt-get install -y fonts-dejavu-core"
        )
    return bold, regular


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_sync", VALIDATOR_PATH)
    if spec is None or spec.loader is None:
        sys.exit(f"ERROR: Could not load validator at {VALIDATOR_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ff_path(path: Path) -> str:
    """Escape a filesystem path safely for FFmpeg filter option values."""
    s = str(path.resolve()).replace("\\", "/")
    return s.replace(":", r"\:").replace("'", r"\'")


def run(cmd: list[str], label: str) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(f"ERROR during {label}:\nCommand: {' '.join(cmd)}\n{proc.stderr}\n")
        sys.exit(proc.returncode)


def chunk_caption_lines(text: str, max_chars: int, max_lines: int) -> list[list[str]]:
    wrapped = textwrap.wrap(text.strip(), width=max_chars, break_long_words=False, break_on_hyphens=True)
    if not wrapped:
        return []
    return [wrapped[i : i + max_lines] for i in range(0, len(wrapped), max_lines)]


def write_text_file(tmp_dir: Path, name: str, content: str) -> Path:
    p = tmp_dir / name
    p.write_text(content, encoding="utf-8")
    return p


def build_audio_track(
    ffmpeg: str,
    manifest: dict[str, Any],
    base_dir: Path,
    tmp_dir: Path,
    total_sec: float,
    out_wav: Path,
) -> str:
    """Build exact-duration 48 kHz stereo 3-layer master audio (VO + SFX + ducked BGM)."""
    vo_cfg = manifest["voiceover"]
    sfx_cfg = manifest["sfx"]
    bgm_cfg = manifest["bgm"]
    duck_cfg = bgm_cfg["ducking"]
    fps = int(manifest["fps"])

    mix_targets = manifest["render_target"]["mix_targets"]
    target_lufs = float(mix_targets.get("integrated_lufs", -14.0))
    true_peak = float(mix_targets.get("true_peak_dbtp", -1.0))
    lra = float(mix_targets.get("loudness_range_lu", 7.0))

    # --- Layer 1: Voiceover bus (mono -> 48000 Hz) ---
    vo_segs = vo_cfg["segments"]
    vo_paths = [base_dir / s["audio_file"] for s in vo_segs]
    real_vo = all(p.is_file() for p in vo_paths)
    vo_bus = tmp_dir / "vo_bus.wav"

    if real_vo:
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, (seg, p) in enumerate(zip(vo_segs, vo_paths)):
            cmd += ["-i", str(p)]
            delay_ms = max(0, round(float(seg["start_sec"]) * 1000))
            filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=mono,adelay={delay_ms}|{delay_ms}[v{idx}]")
        mix_ins = "".join(f"[v{i}]" for i in range(len(vo_segs)))
        filters.append(
            f"{mix_ins}amix=inputs={len(vo_segs)}:duration=longest:normalize=0,"
            f"loudnorm=I={vo_cfg.get('target_lufs', -16.0)}:TP=-1.5:LRA=7,"
            f"aresample=48000,apad=whole_dur={total_sec:.3f},atrim=0:{total_sec:.3f}[vo]"
        )
        cmd += ["-filter_complex", ";".join(filters), "-map", "[vo]", "-ar", "48000", "-ac", "1", str(vo_bus)]
        run(cmd, "VO bus (real WAVs)")
    else:
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, seg in enumerate(vo_segs):
            start_s = float(seg.get("start_sec") or 0.0)
            dur_s = float(seg.get("measured_duration_sec") or 0.5)
            dur_s = max(0.2, min(dur_s, max(0.2, total_sec - start_s)))
            delay_ms = max(0, round(start_s * 1000))
            freq = 330 + (idx % 3) * 55
            fade_out_st = max(0.0, dur_s - 0.12)
            cmd += ["-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={dur_s:.3f}"]
            # Gentle modulated tone marks the narration window and drives BGM sidechain ducking.
            filters.append(
                f"[{idx}:a]volume=0.14,afade=t=in:st=0:d=0.08,afade=t=out:st={fade_out_st:.3f}:d=0.12,"
                f"adelay={delay_ms}|{delay_ms}[v{idx}]"
            )
        mix_ins = "".join(f"[v{i}]" for i in range(len(vo_segs)))
        filters.append(
            f"{mix_ins}amix=inputs={len(vo_segs)}:duration=longest:normalize=0,"
            f"apad=whole_dur={total_sec:.3f},atrim=0:{total_sec:.3f}[vo]"
        )
        cmd += ["-filter_complex", ";".join(filters), "-map", "[vo]", "-ar", "48000", "-ac", "1", str(vo_bus)]
        run(cmd, "VO bus (synthetic smoke-test cadence)")

    # --- Layer 2: SFX bus (48000 Hz stereo) ---
    cues = sfx_cfg.get("cues", [])
    sfx_bus = tmp_dir / "sfx_bus.wav"
    if cues:
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, cue in enumerate(cues):
            p = base_dir / cue["file"]
            dur_s = max(0.08, float(cue["duration_sec"]))
            fade_out = max(0.02, min(float(cue["fade_out_sec"]), dur_s - 0.01))
            fade_st = max(0.0, dur_s - fade_out)
            gain_db = float(cue["gain_db"])
            delay_ms = max(0, round((int(cue["at_frame"]) / fps) * 1000))
            if p.is_file():
                cmd += ["-i", str(p)]
                chain = (
                    f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                    f"atrim=0:{dur_s:.3f},volume={gain_db}dB,"
                    f"afade=t=out:st={fade_st:.3f}:d={fade_out:.3f},"
                    f"adelay={delay_ms}|{delay_ms}[s{idx}]"
                )
            else:
                freq = 780 if cue["trigger_type"] in {"scene_enter", "emphasis", "cta"} else 520
                cmd += ["-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={dur_s:.3f}"]
                chain = (
                    f"[{idx}:a]aformat=channel_layouts=stereo,volume={gain_db - 6.0:.1f}dB,"
                    f"afade=t=in:st=0:d=0.01,afade=t=out:st={fade_st:.3f}:d={fade_out:.3f},"
                    f"adelay={delay_ms}|{delay_ms}[s{idx}]"
                )
            filters.append(chain)
        mix_ins = "".join(f"[s{i}]" for i in range(len(cues)))
        filters.append(
            f"{mix_ins}amix=inputs={len(cues)}:duration=longest:normalize=0,"
            f"apad=whole_dur={total_sec:.3f},atrim=0:{total_sec:.3f}[sfx]"
        )
        cmd += ["-filter_complex", ";".join(filters), "-map", "[sfx]", "-ar", "48000", "-ac", "2", str(sfx_bus)]
        run(cmd, "SFX bus")
    else:
        run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_sec:.3f}",
                str(sfx_bus),
            ],
            "SFX silent bus",
        )

    # --- Layer 3: BGM bus (48000 Hz stereo, sidechain-ducked under VO) ---
    bgm_path = base_dir / bgm_cfg["file"]
    bgm_pre = tmp_dir / "bgm_pre.wav"
    base_gain = float(bgm_cfg["base_gain_db"])
    fade_in = float(bgm_cfg["fade_in_sec"])
    fade_out = float(bgm_cfg["fade_out_sec"])
    bgm_fade_out_st = max(0.0, total_sec - fade_out)

    if bgm_path.is_file():
        loop_args = ["-stream_loop", "-1"] if bgm_cfg.get("loop", True) else []
        run(
            [
                ffmpeg, "-y", *loop_args, "-i", str(bgm_path),
                "-filter_complex",
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total_sec:.3f},"
                f"volume={base_gain}dB,afade=t=in:st=0:d={fade_in:.3f},"
                f"afade=t=out:st={bgm_fade_out_st:.3f}:d={fade_out:.3f}[bgm]",
                "-map", "[bgm]", "-ar", "48000", "-ac", "2", str(bgm_pre),
            ],
            "BGM bus (real WAV)",
        )
    else:
        run(
            [
                ffmpeg, "-y",
                "-f", "lavfi", "-i", f"sine=frequency=110:sample_rate=48000:duration={total_sec:.3f}",
                "-f", "lavfi", "-i", f"sine=frequency=165:sample_rate=48000:duration={total_sec:.3f}",
                "-filter_complex",
                f"[0:a][1:a]amix=inputs=2:duration=first:normalize=0,aformat=channel_layouts=stereo,"
                f"volume={base_gain}dB,afade=t=in:st=0:d={fade_in:.3f},"
                f"afade=t=out:st={bgm_fade_out_st:.3f}:d={fade_out:.3f}[bgm]",
                "-map", "[bgm]", "-ar", "48000", "-ac", "2", str(bgm_pre),
            ],
            "BGM bus (synthetic ambient pad)",
        )

    # Apply sidechain compression using exact manifest ducking settings
    threshold = float(duck_cfg["threshold"])
    ratio = float(duck_cfg["ratio"])
    attack_ms = float(duck_cfg["attack_ms"])
    release_ms = float(duck_cfg["release_ms"])
    makeup_db = float(duck_cfg.get("makeup_gain_db", 0.0))
    makeup_lin = round(10 ** (makeup_db / 20.0), 4)

    bgm_ducked = tmp_dir / "bgm_ducked.wav"
    run(
        [
            ffmpeg, "-y", "-i", str(bgm_pre), "-i", str(vo_bus),
            "-filter_complex",
            f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo[vo_sc];"
            f"[0:a][vo_sc]sidechaincompress=threshold={threshold}:ratio={ratio}:"
            f"attack={attack_ms}:release={release_ms}:makeup={makeup_lin}[bd]",
            "-map", "[bd]", "-ar", "48000", "-ac", "2", str(bgm_ducked),
        ],
        "BGM sidechain ducking",
    )

    # Sum VO + SFX + ducked BGM and normalize to target LUFS
    run(
        [
            ffmpeg, "-y", "-i", str(vo_bus), "-i", str(sfx_bus), "-i", str(bgm_ducked),
            "-filter_complex",
            f"[0:a]pan=stereo|c0=c0|c1=c0[vo];"
            f"[vo][1:a][2:a]amix=inputs=3:duration=longest:normalize=0,"
            f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra},"
            f"aresample=48000,apad=whole_dur={total_sec:.3f},atrim=0:{total_sec:.3f}[out]",
            "-map", "[out]", "-ar", "48000", "-ac", "2", str(out_wav),
        ],
        "Master 3-layer audio mix",
    )

    return "real_wavs" if (real_vo and bgm_path.is_file()) else "synthetic_smoke_mix"


def render_scene_clip(
    ffmpeg: str,
    manifest: dict[str, Any],
    scene: dict[str, Any],
    vo_seg: dict[str, Any] | None,
    bold_font: Path,
    regular_font: Path,
    tmp_dir: Path,
    out_mp4: Path,
    preset: str,
    crf: int,
    threads: int | None,
    clean_canvas: bool,
) -> None:
    width = int(manifest["resolution"]["width"])
    height = int(manifest["resolution"]["height"])
    fps = int(manifest["fps"])
    dur_frames = int(scene["duration_frames"])
    dur_sec = dur_frames / fps

    cap = scene["caption_cue"]
    sz = cap["safe_zone"]
    top_px = int(sz["top_px"])
    bottom_px = int(sz["bottom_px"])
    left_px = int(sz["left_px"])
    right_px = int(sz["right_px"])
    safe_w = width - left_px - right_px
    safe_h = height - top_px - bottom_px
    center_x_expr = f"{left_px}+({safe_w}-text_w)/2"

    bg_hex = {
        "dark-focus": "#0f172a",
        "accent-highlight": "#101b33",
        "equation-slate": "#141824",
    }.get(scene.get("visual_spec", {}).get("palette_role", "dark-focus"), "#0f172a")

    filters: list[str] = []
    if not clean_canvas:
        # Subtle header bar and exact 9:16 mobile safe-zone guide rectangle
        filters.append(f"drawbox=x=0:y=0:w={width}:h=14:color=#38bdf8@0.9:t=fill")
        filters.append(f"drawbox=x={left_px}:y={top_px}:w={safe_w}:h={safe_h}:color=#38bdf8@0.35:t=4")

    # Project title + engine badge (inside top safe zone)
    title_tf = write_text_file(tmp_dir, f"{scene['id']}_title.txt", manifest["title"])
    meta_tf = write_text_file(
        tmp_dir,
        f"{scene['id']}_meta.txt",
        f"{scene['id'].upper()}  |  {scene['engine'].upper()}  |  {width}x{height}  {fps}fps",
    )
    filters.append(
        f"drawtext=fontfile='{ff_path(regular_font)}':textfile='{ff_path(title_tf)}':"
        f"fontcolor=#94a3b8:fontsize=34:x={center_x_expr}:y={top_px + 44}"
    )
    filters.append(
        f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(meta_tf)}':"
        f"fontcolor=#38bdf8:fontsize=30:x={center_x_expr}:y={top_px + 100}"
    )

    # On-screen headline (centered upper-mid safe zone)
    headline = scene.get("on_screen_text") or scene["id"]
    head_lines = textwrap.wrap(headline, width=16)[:3]
    head_y = top_px + 440
    for idx, line in enumerate(head_lines):
        ltf = write_text_file(tmp_dir, f"{scene['id']}_head_{idx}.txt", line)
        filters.append(
            f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(ltf)}':"
            f"fontcolor=white:fontsize=64:x={center_x_expr}:y={head_y + idx * 84}"
        )

    # Frame counter readout + subtle divider inside safe zone
    bar_y = top_px + 860
    bar_w = safe_w - 80
    bar_x = left_px + 40
    filters.append(f"drawbox=x={bar_x}:y={bar_y}:w={bar_w}:h=10:color=#334155@0.9:t=fill")
    filters.append(
        f"drawtext=fontfile='{ff_path(bold_font)}':text='Frame %{{frame_num}} / {dur_frames}':"
        f"fontcolor=#38bdf8:fontsize=46:x={center_x_expr}:y={bar_y + 42}"
    )

    # Mobile-readable captions (strictly <= max_chars_per_line, <= max_lines, >= min_font_size_px,
    # and bounded visually inside safe_w so wide bold glyphs never overflow the 9:16 safe zone).
    cap_font = max(56, int(cap.get("min_font_size_px", 56)))
    safe_wrap_chars = max(14, int((safe_w - 104) / (cap_font * 0.68)))
    max_chars = min(28, int(cap.get("max_chars_per_line", 28)), safe_wrap_chars)
    max_lines = min(2, int(cap.get("max_lines", 2)))
    chunks = chunk_caption_lines(scene["narration_text"], max_chars=max_chars, max_lines=max_lines)
    if chunks:
        win_start = float(vo_seg.get("offset_in_scene_sec", 0.15)) if vo_seg else 0.15
        win_dur = float(vo_seg.get("measured_duration_sec") or (dur_sec - win_start - 0.25)) if vo_seg else (dur_sec - 0.4)
        win_dur = max(0.3, min(win_dur, dur_sec - win_start))
        slot = win_dur / len(chunks)
        line_h = int(round(cap_font * 1.28))
        base_y = height - bottom_px - 80 - (max_lines * line_h)

        for c_idx, lines in enumerate(chunks):
            t0 = win_start + c_idx * slot
            t1 = win_start + (c_idx + 1) * slot
            if c_idx == len(chunks) - 1:
                t1 = max(t1, min(dur_sec - 0.05, win_start + win_dur))
            for l_idx, line in enumerate(lines):
                ctf = write_text_file(tmp_dir, f"{scene['id']}_cap_{c_idx}_{l_idx}.txt", line)
                filters.append(
                    f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(ctf)}':"
                    f"fontcolor=white:fontsize={cap_font}:box=1:boxcolor=black@0.72:boxborderw=18:"
                    f"x={center_x_expr}:y={base_y + l_idx * line_h}:"
                    f"enable='between(t,{t0:.3f},{t1:.3f})'"
                )

    cmd = [
        ffmpeg, "-y",
        "-f", "lavfi", "-i", f"color=c={bg_hex}:s={width}x{height}:r={fps}:d={dur_sec:.6f}",
        "-vf", ",".join(filters),
        "-frames:v", str(dur_frames),
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", str(fps), "-video_track_timescale", str(fps * 1000),
    ]
    if threads is not None:
        cmd += ["-threads", str(threads)]
    cmd += ["-an", str(out_mp4)]
    run(cmd, f"render {scene['id']}")


def verify_output(ffprobe: str, output_path: Path, expected_dur: float, max_drift_ms: float) -> dict[str, Any]:
    def probe(stream_sel: str) -> dict[str, Any]:
        proc = subprocess.run(
            [
                ffprobe, "-v", "error", "-select_streams", stream_sel,
                "-show_entries", "stream=codec_name,pix_fmt,width,height,sample_rate,channels,duration",
                "-of", "json", str(output_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        streams = json.loads(proc.stdout).get("streams", [])
        if not streams:
            sys.exit(f"ERROR: Missing stream {stream_sel} in {output_path}")
        return streams[0]

    v = probe("v:0")
    a = probe("a:0")
    if v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p":
        sys.exit(f"ERROR: Unexpected video codec/pix_fmt: {v}")
    if int(v["width"]) != 1080 or int(v["height"]) != 1920:
        sys.exit(f"ERROR: Expected 1080x1920, got {v['width']}x{v['height']}")
    if a["codec_name"] != "aac" or int(a["sample_rate"]) != 48000 or int(a["channels"]) != 2:
        sys.exit(f"ERROR: Unexpected audio stream: {a}")

    v_dur = float(v["duration"])
    a_dur = float(a["duration"])
    av_drift_ms = abs(v_dur - a_dur) * 1000.0
    tl_drift_ms = abs(v_dur - expected_dur) * 1000.0
    if av_drift_ms > max_drift_ms:
        sys.exit(f"ERROR: A/V drift {av_drift_ms:.1f}ms exceeds max_total_drift_ms={max_drift_ms}")
    if tl_drift_ms > max_drift_ms:
        sys.exit(f"ERROR: Timeline drift {tl_drift_ms:.1f}ms exceeds max_total_drift_ms={max_drift_ms}")

    return {
        "width": int(v["width"]),
        "height": int(v["height"]),
        "video_codec": v["codec_name"],
        "pix_fmt": v["pix_fmt"],
        "audio_codec": a["codec_name"],
        "sample_rate": int(a["sample_rate"]),
        "channels": int(a["channels"]),
        "duration_sec": v_dur,
        "av_drift_ms": round(av_drift_ms, 2),
        "timeline_drift_ms": round(tl_drift_ms, 2),
        "size_bytes": output_path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render manifest.json (e.g. test-manifest.json) to 1080x1920 final-short.mp4."
    )
    parser.add_argument("manifest", nargs="?", type=Path, default=DEFAULT_MANIFEST, help="Path to manifest.json")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="Output MP4 path")
    parser.add_argument(
        "--profile",
        choices=["auto", "desktop", "termux", "kaggle"],
        default="auto",
        help="Encoding/thermal profile (auto-detects Termux and Kaggle)",
    )
    parser.add_argument("--video-raw", type=Path, default=None, help="Pre-rendered raw 1080x1920 video to mux")
    parser.add_argument("--master-audio", type=Path, default=None, help="Pre-mixed 48kHz master WAV to mux")
    parser.add_argument("--allow-unmeasured", action="store_true", help="Allow pending_tts drafts (smoke test only)")
    parser.add_argument("--clean-canvas", action="store_true", help="Hide safe-zone guide rectangle")
    parser.add_argument("--threads", type=int, default=None, help="Override FFmpeg x264 threads")
    parser.add_argument("--preset", type=str, default=None, help="Override x264 preset")
    args = parser.parse_args()

    manifest_path = args.manifest.resolve()
    if not manifest_path.is_file():
        sys.exit(f"ERROR: Manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Policy & sync gate
    if manifest.get("upload_mode") != "manual_download_only":
        sys.exit(f"BLOCKED: upload_mode must be 'manual_download_only', got {manifest.get('upload_mode')!r}")
    for key in FORBIDDEN_PUBLISH_KEYS:
        if key in manifest or key in manifest.get("render_target", {}):
            sys.exit(f"BLOCKED: forbidden automated upload key '{key}' found")

    validator = load_validator()
    require_measured = not args.allow_unmeasured
    errors, warnings = validator.validate(manifest, require_measured=require_measured, base_dir=manifest_path.parent)
    for w in warnings:
        print(f"WARN:  {w}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(f"BLOCKED: manifest validation failed with {len(errors)} error(s).")

    profile = detect_profile(args.profile)
    out_cfg = manifest["render_target"]["output"]
    manifest_crf = int(out_cfg.get("crf", 20))
    audio_bitrate = str(out_cfg.get("audio_bitrate", "192k"))
    fps = int(manifest["fps"])
    scenes = manifest["scenes"]
    total_frames = int(scenes[-1]["end_frame"])
    total_sec = total_frames / fps
    max_drift_ms = float(manifest["sync_policy"].get("max_total_drift_ms", 50))

    if profile == "termux":
        preset = args.preset or "veryfast"
        crf = max(manifest_crf, 22)
        threads = args.threads if args.threads is not None else 2
        heavy = [sc["id"] for sc in scenes if sc.get("engine") in {"threejs", "manim", "hybrid"}]
        if heavy and not (args.video_raw and args.master_audio):
            print(
                f"WARN:  Termux profile detected with heavy scenes {heavy}. "
                "Using lightweight FFmpeg card renderer; offload real 3D/Manim passes to Kaggle."
            )
    else:
        preset = args.preset or "medium"
        crf = manifest_crf
        threads = args.threads

    ffmpeg, ffprobe = check_ffmpeg_tools()
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(
        f"Rendering {manifest_path.name} -> {output_path} | profile={profile} | "
        f"{total_frames} frames ({total_sec:.3f}s @ {fps}fps) | preset={preset} crf={crf}"
    )

    if args.video_raw and args.master_audio:
        if not args.video_raw.is_file() or not args.master_audio.is_file():
            sys.exit("ERROR: --video-raw and --master-audio must both exist.")
        run(
            [
                ffmpeg, "-y", "-i", str(args.video_raw), "-i", str(args.master_audio),
                "-c:v", "libx264", "-preset", preset, "-pix_fmt", "yuv420p", "-crf", str(crf), "-r", str(fps),
                *(["-threads", str(threads)] if threads is not None else []),
                "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-t", f"{total_sec:.6f}",
                str(output_path),
            ],
            "mux pre-rendered video and master audio",
        )
        audio_mode = "pre_mixed_wav"
    else:
        bold_font, regular_font = find_fonts()
        vo_by_scene = {s["scene_id"]: s for s in manifest["voiceover"]["segments"]}
        with tempfile.TemporaryDirectory(prefix="render_short_") as tmp_str:
            tmp_dir = Path(tmp_str)
            scene_clips: list[Path] = []
            for sc in scenes:
                clip = tmp_dir / f"{sc['id']}.mp4"
                render_scene_clip(
                    ffmpeg=ffmpeg,
                    manifest=manifest,
                    scene=sc,
                    vo_seg=vo_by_scene.get(sc["id"]),
                    bold_font=bold_font,
                    regular_font=regular_font,
                    tmp_dir=tmp_dir,
                    out_mp4=clip,
                    preset=preset,
                    crf=crf,
                    threads=threads,
                    clean_canvas=args.clean_canvas,
                )
                scene_clips.append(clip)

            concat_list = tmp_dir / "concat.txt"
            concat_list.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in scene_clips) + "\n",
                encoding="utf-8",
            )
            video_only = tmp_dir / "video_concat.mp4"
            run(
                [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(video_only)],
                "concatenate scene clips",
            )

            master_wav = tmp_dir / "master-audio.wav"
            audio_mode = build_audio_track(
                ffmpeg=ffmpeg,
                manifest=manifest,
                base_dir=manifest_path.parent,
                tmp_dir=tmp_dir,
                total_sec=total_sec,
                out_wav=master_wav,
            )

            run(
                [
                    ffmpeg, "-y", "-i", str(video_only), "-i", str(master_wav),
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", "-t", f"{total_sec:.6f}",
                    str(output_path),
                ],
                "mux final-short.mp4",
            )

    stats = verify_output(ffprobe, output_path, expected_dur=total_sec, max_drift_ms=max_drift_ms)
    print(
        f"VERIFIED: {output_path}\n"
        f"  Specs: {stats['width']}x{stats['height']} {stats['video_codec']}/{stats['pix_fmt']} + "
        f"{stats['audio_codec']} {stats['sample_rate']}Hz {stats['channels']}ch | audio={audio_mode}\n"
        f"  Duration: {stats['duration_sec']:.3f}s | A/V drift={stats['av_drift_ms']:.2f}ms | "
        f"Timeline drift={stats['timeline_drift_ms']:.2f}ms | Size={stats['size_bytes'] / 1024:.1f} KiB"
    )
    if profile == "termux":
        print("  Termux tip: cp " + str(output_path) + " ~/storage/downloads/final-short.mp4")
    print("  Upload mode: manual_download_only (upload manually in YouTube Studio).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
