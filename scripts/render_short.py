#!/usr/bin/env python3
"""Render an explanation-video manifest.json into out/final-short.mp4 (1080x1920 or 4K 2160x3840, 9:16).

Single zero-dependency Python 3.9+ script supporting:
  - Antigravity Cloud VM / Desktop / Linux CI (default; use --target-4k for 2160x3840)
  - Kaggle Notebooks (--profile kaggle, e.g. -o /kaggle/working/final-short.mp4)
  - Termux FFmpeg (--profile termux, thermal-safe -preset veryfast -threads 2)
  - Watermark overlay (defaults to manifest watermark.text or 'avi D. Flim')

Visual rendering priority per scene:
  1. Real video clip referenced in visual_spec.assets (.mp4/.mov/.mkv/.webm)
  2. Real high-res image in visual_spec.assets (.jpg/.jpeg/.png/.webp) with smooth
     Ken Burns motion, cinema gradient scrim, subtle headline, and clean captions
  3. Placeholder card ONLY when no real media asset exists (smoke-test fallback)

Audio mixing priority:
  - Resolves assets against both repo root and manifest directory
  - Handles a single combined master vo.wav (without overlapping duplicates!) OR
    separate per-scene WAV stems
  - Applies exact FFmpeg sidechaincompress ducking to BGM under narration
  - Loudness-normalizes to -14.0 LUFS / -1.0 dBTP at 48000 Hz stereo AAC
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import zlib
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR_PATH = REPO_ROOT / ".agents" / "skills" / "audio-sync-pipeline" / "scripts" / "validate_sync.py"
DEFAULT_MANIFEST = REPO_ROOT / "templates" / "explanation-video" / "test-manifest.json"
DEFAULT_OUTPUT = REPO_ROOT / "out" / "final-short.mp4"
FORBIDDEN_PUBLISH_KEYS = {"publish", "youtube_upload", "auto_publish", "oauth", "api_upload"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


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


def resolve_asset(rel_or_abs: str, search_roots: list[Path]) -> Path | None:
    p = Path(rel_or_abs)
    if p.is_absolute():
        return p if p.is_file() else None
    for root in search_roots:
        candidate = (root / p).resolve()
        if candidate.is_file():
            return candidate
    return None


def resolve_scene_media(scene: dict[str, Any], search_roots: list[Path]) -> tuple[Path | None, str]:
    """Return (path, 'video'|'image'|'placeholder') checking explicit paths and matching stems."""
    assets = scene.get("visual_spec", {}).get("assets", [])
    for ref in assets:
        if ":" in ref and not ref.startswith("/"):
            continue
        direct = resolve_asset(ref, search_roots)
        if direct:
            ext = direct.suffix.lower()
            if ext in VIDEO_EXTS:
                return direct, "video"
            if ext in IMAGE_EXTS:
                return direct, "image"
        # Check matching image stems if manifest lists a .mp4 placeholder
        p = Path(ref)
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            alt = resolve_asset(str(p.with_suffix(ext)), search_roots)
            if alt:
                return alt, "image"
    return None, "placeholder"


def write_cinema_scrim_png(path: Path, height: int = 1920) -> None:
    """Write a 4xH RGBA PNG with top/bottom dark vignette scrims for documentary typography (stdlib only)."""
    width = 4
    rows = bytearray()
    for y in range(height):
        t = y / (height - 1)
        alpha = 0
        # Soft top scrim for title readability (top 22%)
        if t < 0.22:
            k = 1.0 - (t / 0.22)
            alpha = int(165 * (k ** 1.7))
        # Rich bottom scrim for mobile caption readability (bottom 42%)
        elif t > 0.58:
            k = (t - 0.58) / 0.42
            alpha = int(215 * (k ** 1.45))
        rows.append(0)  # PNG filter type 0
        rows.extend([4, 8, 16, alpha] * width)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def ff_path(path: Path) -> str:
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
    search_roots: list[Path],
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
    vo_bus = tmp_dir / "vo_bus.wav"

    # Prefer distinct per-scene stem_file if present; else check master_audio_file; else per-segment audio_file
    stem_paths = [resolve_asset(s["stem_file"], search_roots) if s.get("stem_file") else None for s in vo_segs]
    seg_paths = [resolve_asset(s["audio_file"], search_roots) for s in vo_segs]
    master_ref = vo_cfg.get("master_audio_file")
    master_path = resolve_asset(master_ref, search_roots) if master_ref else None

    unique_seg_paths = {p.resolve() for p in seg_paths if p is not None}

    if all(p is not None for p in stem_paths):
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, (seg, p) in enumerate(zip(vo_segs, stem_paths)):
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
        run(cmd, "VO bus (per-scene stems)")
        vo_source = "real_stems"
    elif master_path is not None or (all(p is not None for p in seg_paths) and len(unique_seg_paths) == 1):
        # Load single combined master vo.wav ONCE — never overlay 5 overlapping copies!
        chosen = master_path or next(iter(unique_seg_paths))
        run(
            [
                ffmpeg, "-y", "-i", str(chosen),
                "-filter_complex",
                f"[0:a]aresample=48000,aformat=channel_layouts=mono,"
                f"loudnorm=I={vo_cfg.get('target_lufs', -16.0)}:TP=-1.5:LRA=7,"
                f"aresample=48000,apad=whole_dur={total_sec:.3f},atrim=0:{total_sec:.3f}[vo]",
                "-map", "[vo]", "-ar", "48000", "-ac", "1", str(vo_bus),
            ],
            "VO bus (single master track)",
        )
        vo_source = "real_master_vo"
    elif all(p is not None for p in seg_paths):
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, (seg, p) in enumerate(zip(vo_segs, seg_paths)):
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
        run(cmd, "VO bus (per-segment WAVs)")
        vo_source = "real_segments"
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
        vo_source = "synthetic_smoke"

    # --- Layer 2: SFX bus (48000 Hz stereo) ---
    cues = sfx_cfg.get("cues", [])
    sfx_bus = tmp_dir / "sfx_bus.wav"
    real_sfx_count = 0
    if cues:
        cmd = [ffmpeg, "-y"]
        filters = []
        for idx, cue in enumerate(cues):
            p = resolve_asset(cue["file"], search_roots)
            dur_s = max(0.08, float(cue["duration_sec"]))
            fade_out = max(0.02, min(float(cue["fade_out_sec"]), dur_s - 0.01))
            fade_st = max(0.0, dur_s - fade_out)
            gain_db = float(cue["gain_db"])
            delay_ms = max(0, round((int(cue["at_frame"]) / fps) * 1000))
            if p is not None:
                real_sfx_count += 1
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
            [ffmpeg, "-y", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_sec:.3f}", str(sfx_bus)],
            "SFX silent bus",
        )

    # --- Layer 3: BGM bus (48000 Hz stereo, sidechain-ducked under VO) ---
    bgm_path = resolve_asset(bgm_cfg["file"], search_roots)
    bgm_pre = tmp_dir / "bgm_pre.wav"
    base_gain = float(bgm_cfg["base_gain_db"])
    fade_in = float(bgm_cfg["fade_in_sec"])
    fade_out = float(bgm_cfg["fade_out_sec"])
    bgm_fade_out_st = max(0.0, total_sec - fade_out)

    if bgm_path is not None:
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
        bgm_source = "real_bgm"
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
        bgm_source = "synthetic_bgm"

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

    return f"{vo_source}+sfx({real_sfx_count}/{len(cues)})+{bgm_source}"


def ken_burns_expr(scene_idx: int, dur_frames: int, move_hint: str) -> tuple[str, str, str]:
    """Return smooth FFmpeg zoompan (z, x, y) expressions tailored to camera intent."""
    n = max(1, dur_frames - 1)
    hint = move_hint.lower()
    if "pullback" in hint or "out" in hint:
        z = f"max(1.0,1.16-0.16*on/{n})"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif "pan-east" in hint or "track" in hint or scene_idx % 4 == 1:
        z = "1.14"
        x = f"(iw-iw/zoom)*on/{n}"
        y = "(ih-ih/zoom)*0.45"
    elif scene_idx % 4 == 2:
        z = f"min(1.18,1.04+0.14*on/{n})"
        x = f"(iw-iw/zoom)*(0.7-0.4*on/{n})"
        y = f"(ih-ih/zoom)*(0.55-0.15*on/{n})"
    else:
        z = f"min(1.16,1.0+0.16*on/{n})"
        x = "iw/2-(iw/zoom/2)"
        y = f"(ih-ih/zoom)*(0.45+0.1*on/{n})"
    return z, x, y


def resolve_watermark(manifest: dict[str, Any], override_text: str | None) -> tuple[str, str, float] | None:
    """Return (text, position, opacity) or None if disabled. Defaults to 'avi D. Flim'."""
    wm = manifest.get("watermark") if isinstance(manifest.get("watermark"), dict) else {}
    pos = str(wm.get("position", "top-left"))
    opacity = float(wm.get("opacity", 0.65))
    if override_text is not None:
        text = override_text.strip()
        return (text, pos, opacity) if text else None
    if not wm.get("enabled", True):
        return None
    text = str(wm.get("text", "avi D. Flim")).strip()
    return (text, pos, opacity) if text else None


def build_watermark_filter(
    watermark: tuple[str, str, float] | None,
    bold_font: Path,
    tmp_dir: Path,
    width: int,
    height: int,
    safe_zone: dict[str, int],
    res_scale: float,
) -> list[str]:
    if watermark is None:
        return []
    text, pos, opacity = watermark
    font_size = max(18, int(round(23 * res_scale)))
    box_pad = max(6, int(round(8 * res_scale)))
    shadow_y = max(2, int(round(2 * res_scale)))
    top_px = safe_zone["top_px"]
    bottom_px = safe_zone["bottom_px"]
    left_px = safe_zone["left_px"]
    right_px = safe_zone["right_px"]

    if pos == "top-right":
        x_expr, y_expr = f"{width - right_px}-text_w", str(top_px)
    elif pos == "bottom-left":
        x_expr, y_expr = str(left_px), f"{height - bottom_px}-text_h"
    elif pos == "bottom-right":
        x_expr, y_expr = f"{width - right_px}-text_w", f"{height - bottom_px}-text_h"
    else:
        x_expr, y_expr = str(left_px), str(top_px)

    wtf = write_text_file(tmp_dir, "watermark.txt", text)
    return [
        f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(wtf)}':"
        f"fontcolor=white@{opacity:.2f}:fontsize={font_size}:"
        f"shadowcolor=black@0.80:shadowx=0:shadowy={shadow_y}:"
        f"box=1:boxcolor=black@0.35:boxborderw={box_pad}:"
        f"x={x_expr}:y={y_expr}"
    ]


def build_caption_filters(
    scene: dict[str, Any],
    vo_seg: dict[str, Any] | None,
    bold_font: Path,
    tmp_dir: Path,
    width: int,
    height: int,
    dur_sec: float,
    coord_scale: float = 1.0,
    res_scale: float = 1.0,
) -> list[str]:
    cap = scene["caption_cue"]
    sz = cap["safe_zone"]
    top_px = int(round(int(sz["top_px"]) * coord_scale))
    bottom_px = int(round(int(sz["bottom_px"]) * coord_scale))
    left_px = int(round(int(sz["left_px"]) * coord_scale))
    right_px = int(round(int(sz["right_px"]) * coord_scale))
    safe_w = width - left_px - right_px
    center_x_expr = f"{left_px}+({safe_w}-text_w)/2"

    min_font_for_res = int(round(56 * res_scale))
    manifest_min_font = int(round(int(cap.get("min_font_size_px", min_font_for_res / coord_scale)) * coord_scale))
    cap_font = max(min_font_for_res, manifest_min_font)
    safe_wrap_chars = max(14, int((safe_w - round(104 * res_scale)) / (cap_font * 0.68)))
    max_chars = min(28, int(cap.get("max_chars_per_line", 28)), safe_wrap_chars)
    max_lines = min(2, int(cap.get("max_lines", 2)))
    chunks = chunk_caption_lines(scene["narration_text"], max_chars=max_chars, max_lines=max_lines)
    if not chunks:
        return []

    win_start = float(vo_seg.get("offset_in_scene_sec", 0.15)) if vo_seg else 0.15
    measured = vo_seg.get("measured_duration_sec") if vo_seg else None
    win_dur = float(measured) if measured else (dur_sec - win_start - 0.25)
    win_dur = max(0.3, min(win_dur, dur_sec - win_start))
    # Weight each caption chunk duration by character count for natural speech pacing.
    weights = [max(1, sum(len(line) for line in ch)) for ch in chunks]
    total_w = float(sum(weights))

    line_h = int(round(cap_font * 1.28))
    bottom_pad = int(round(60 * res_scale))
    base_y = height - bottom_px - bottom_pad - (max_lines * line_h)
    shadow_y = max(2, int(round(4 * res_scale)))
    box_border = max(8, int(round(18 * res_scale)))

    filters: list[str] = []
    cursor = win_start
    for c_idx, (lines, w) in enumerate(zip(chunks, weights)):
        slot = win_dur * (w / total_w)
        t0 = cursor
        t1 = cursor + slot
        cursor = t1
        if c_idx == len(chunks) - 1:
            t1 = max(t1, min(dur_sec - 0.05, win_start + win_dur))
        for l_idx, line in enumerate(lines):
            ctf = write_text_file(tmp_dir, f"{scene['id']}_cap_{c_idx}_{l_idx}.txt", line)
            filters.append(
                f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(ctf)}':"
                f"fontcolor=white:fontsize={cap_font}:"
                f"shadowcolor=black@0.85:shadowx=0:shadowy={shadow_y}:"
                f"box=1:boxcolor=black@0.58:boxborderw={box_border}:"
                f"x={center_x_expr}:y={base_y + l_idx * line_h}:"
                f"enable='between(t,{t0:.3f},{t1:.3f})'"
            )
    return filters


def render_scene_clip(
    ffmpeg: str,
    manifest: dict[str, Any],
    scene: dict[str, Any],
    scene_idx: int,
    vo_seg: dict[str, Any] | None,
    bold_font: Path,
    regular_font: Path,
    scrim_png: Path,
    search_roots: list[Path],
    tmp_dir: Path,
    out_mp4: Path,
    preset: str,
    crf: int,
    threads: int | None,
    profile: str,
    clean_canvas: bool,
    out_width: int | None = None,
    out_height: int | None = None,
    watermark: tuple[str, str, float] | None = None,
) -> str:
    manifest_w = int(manifest["resolution"]["width"])
    manifest_h = int(manifest["resolution"]["height"])
    width = out_width if out_width is not None else manifest_w
    height = out_height if out_height is not None else manifest_h
    coord_scale = width / manifest_w
    res_scale = width / 1080.0
    fps = int(manifest["fps"])
    dur_frames = int(scene["duration_frames"])
    dur_sec = dur_frames / fps

    cap = scene["caption_cue"]
    sz = cap["safe_zone"]
    top_px = int(round(int(sz["top_px"]) * coord_scale))
    bottom_px = int(round(int(sz["bottom_px"]) * coord_scale))
    left_px = int(round(int(sz["left_px"]) * coord_scale))
    right_px = int(round(int(sz["right_px"]) * coord_scale))
    scaled_sz = {"top_px": top_px, "bottom_px": bottom_px, "left_px": left_px, "right_px": right_px}
    safe_w = width - left_px - right_px
    safe_h = height - top_px - bottom_px
    center_x_expr = f"{left_px}+({safe_w}-text_w)/2"

    media_path, media_kind = resolve_scene_media(scene, search_roots)

    text_filters: list[str] = []
    if media_kind in {"image", "video"}:
        # Cinema documentary look: NO debug border, NO frame counter, NO engine badge.
        headline = scene.get("on_screen_text") or ""
        if headline:
            head_lines = textwrap.wrap(headline, width=20)[:2]
            head_y = top_px + int(round(56 * res_scale))
            head_font = int(round(54 * res_scale))
            head_step = int(round(68 * res_scale))
            head_shadow = max(2, int(round(4 * res_scale)))
            for idx, line in enumerate(head_lines):
                ltf = write_text_file(tmp_dir, f"{scene['id']}_head_{idx}.txt", line)
                text_filters.append(
                    f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(ltf)}':"
                    f"fontcolor=white:fontsize={head_font}:"
                    f"shadowcolor=black@0.8:shadowx=0:shadowy={head_shadow}:"
                    f"x={center_x_expr}:y={head_y + idx * head_step}:"
                    f"alpha='if(lt(t,0.35),t/0.35,1)'"
                )
        text_filters.extend(
            build_caption_filters(
                scene, vo_seg, bold_font, tmp_dir, width, height, dur_sec,
                coord_scale=coord_scale, res_scale=res_scale,
            )
        )
        text_filters.extend(
            build_watermark_filter(watermark, bold_font, tmp_dir, width, height, scaled_sz, res_scale)
        )
        # Subtle dip-to-dark transitions at scene cuts for documentary flow
        fade_d = 0.28
        text_filters.append(f"fade=t=in:st=0:d={fade_d:.2f}")
        text_filters.append(f"fade=t=out:st={max(0.0, dur_sec - fade_d):.2f}:d={fade_d:.2f}")

        if media_kind == "image":
            # Upscale prior to zoompan to eliminate subpixel jitter (1.25x at 4K keeps RAM modest)
            if profile == "termux":
                scale_mult = 1.5
            elif width >= 2160:
                scale_mult = 1.25
            else:
                scale_mult = 2.0
            up_w = int(round(width * scale_mult))
            up_h = int(round(height * scale_mult))
            move_hint = str(scene.get("visual_spec", {}).get("camera", {}).get("move", ""))
            z_expr, x_expr, y_expr = ken_burns_expr(scene_idx, dur_frames, move_hint)
            base_vf = (
                f"[0:v]scale={up_w}:{up_h}:force_original_aspect_ratio=increase,"
                f"crop={up_w}:{up_h},"
                f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={dur_frames}:s={width}x{height}:fps={fps},"
                f"setsar=1,eq=contrast=1.06:saturation=1.08[bg];"
                f"[1:v]scale={width}:{height}[scrim];"
                f"[bg][scrim]overlay=0:0,{','.join(text_filters)}[out]"
            )
            cmd = [
                ffmpeg, "-y",
                "-i", str(media_path),
                "-i", str(scrim_png),
                "-filter_complex", base_vf,
                "-map", "[out]",
            ]
        else:
            # Real video clip: scale/crop to 9:16 vertical, hold last frame if slightly short
            base_vf = (
                f"[0:v]fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},setsar=1,"
                f"tpad=stop_mode=clone:stop_duration={dur_sec:.3f},trim=0:{dur_sec:.3f},setpts=PTS-STARTPTS[bg];"
                f"[1:v]scale={width}:{height}[scrim];"
                f"[bg][scrim]overlay=0:0,{','.join(text_filters)}[out]"
            )
            cmd = [
                ffmpeg, "-y",
                "-i", str(media_path),
                "-i", str(scrim_png),
                "-filter_complex", base_vf,
                "-map", "[out]",
            ]
    else:
        # Lightweight fallback card (used only for smoke tests without visual assets)
        bg_hex = {
            "dark-focus": "#0f172a",
            "accent-highlight": "#101b33",
            "equation-slate": "#141824",
        }.get(scene.get("visual_spec", {}).get("palette_role", "dark-focus"), "#0f172a")

        filters: list[str] = []
        if not clean_canvas:
            bar_h = int(round(14 * res_scale))
            border_t = max(2, int(round(4 * res_scale)))
            filters.append(f"drawbox=x=0:y=0:w={width}:h={bar_h}:color=#38bdf8@0.9:t=fill")
            filters.append(f"drawbox=x={left_px}:y={top_px}:w={safe_w}:h={safe_h}:color=#38bdf8@0.35:t={border_t}")

        title_tf = write_text_file(tmp_dir, f"{scene['id']}_title.txt", manifest["title"])
        meta_tf = write_text_file(
            tmp_dir, f"{scene['id']}_meta.txt",
            f"{scene['id'].upper()}  |  {scene['engine'].upper()}  |  {width}x{height}  {fps}fps",
        )
        filters.append(
            f"drawtext=fontfile='{ff_path(regular_font)}':textfile='{ff_path(title_tf)}':"
            f"fontcolor=#94a3b8:fontsize={int(round(34 * res_scale))}:x={center_x_expr}:y={top_px + int(round(56 * res_scale))}"
        )
        filters.append(
            f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(meta_tf)}':"
            f"fontcolor=#38bdf8:fontsize={int(round(30 * res_scale))}:x={center_x_expr}:y={top_px + int(round(112 * res_scale))}"
        )
        headline = scene.get("on_screen_text") or scene["id"]
        for idx, line in enumerate(textwrap.wrap(headline, width=16)[:3]):
            ltf = write_text_file(tmp_dir, f"{scene['id']}_head_{idx}.txt", line)
            filters.append(
                f"drawtext=fontfile='{ff_path(bold_font)}':textfile='{ff_path(ltf)}':"
                f"fontcolor=white:fontsize={int(round(64 * res_scale))}:x={center_x_expr}:"
                f"y={top_px + int(round(440 * res_scale)) + idx * int(round(84 * res_scale))}"
            )
        bar_y = top_px + int(round(860 * res_scale))
        pad_x = int(round(40 * res_scale))
        filters.append(
            f"drawbox=x={left_px + pad_x}:y={bar_y}:w={safe_w - 2 * pad_x}:h={int(round(10 * res_scale))}:"
            f"color=#334155@0.9:t=fill"
        )
        filters.append(
            f"drawtext=fontfile='{ff_path(bold_font)}':text='Frame %{{frame_num}} / {dur_frames}':"
            f"fontcolor=#38bdf8:fontsize={int(round(46 * res_scale))}:x={center_x_expr}:y={bar_y + int(round(42 * res_scale))}"
        )
        filters.extend(
            build_caption_filters(
                scene, vo_seg, bold_font, tmp_dir, width, height, dur_sec,
                coord_scale=coord_scale, res_scale=res_scale,
            )
        )
        filters.extend(
            build_watermark_filter(watermark, bold_font, tmp_dir, width, height, scaled_sz, res_scale)
        )
        cmd = [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", f"color=c={bg_hex}:s={width}x{height}:r={fps}:d={dur_sec:.6f}",
            "-vf", ",".join(filters),
        ]

    cmd += [
        "-frames:v", str(dur_frames),
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-color_range", "tv", "-r", str(fps), "-video_track_timescale", str(fps * 1000),
    ]
    if threads is not None:
        cmd += ["-threads", str(threads)]
    cmd += ["-an", str(out_mp4)]
    run(cmd, f"render {scene['id']} ({media_kind})")
    return media_kind


def verify_output(
    ffprobe: str,
    output_path: Path,
    expected_dur: float,
    max_drift_ms: float,
    expected_width: int = 1080,
    expected_height: int = 1920,
) -> dict[str, Any]:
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
    if int(v["width"]) != expected_width or int(v["height"]) != expected_height:
        sys.exit(f"ERROR: Expected {expected_width}x{expected_height}, got {v['width']}x{v['height']}")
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
        description="Render manifest.json to 1080x1920 or 4K 2160x3840 (9:16) MP4 with real media, Ken Burns motion, watermark, and 3-layer audio."
    )
    parser.add_argument("manifest", nargs="?", type=Path, default=DEFAULT_MANIFEST, help="Path to manifest.json")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="Output MP4 path")
    parser.add_argument(
        "--profile",
        choices=["auto", "desktop", "termux", "kaggle"],
        default="auto",
        help="Encoding/thermal profile (auto-detects Termux and Kaggle)",
    )
    parser.add_argument("--video-raw", type=Path, default=None, help="Pre-rendered raw 9:16 video to mux")
    parser.add_argument("--master-audio", type=Path, default=None, help="Pre-mixed 48kHz master WAV to mux")
    parser.add_argument(
        "--target-4k",
        action="store_true",
        help="Render or upscale output to 4K 2160x3840 (9:16), proportionally scaling safe zones and typography",
    )
    parser.add_argument(
        "--watermark",
        type=str,
        default=None,
        help="Override watermark text (defaults to manifest watermark.text or 'avi D. Flim'; pass '' to disable)",
    )
    parser.add_argument(
        "--apply-watermark-on-mux",
        action="store_true",
        help="Overlay watermark via FFmpeg when using --video-raw (off by default to avoid double-watermarking Remotion outputs)",
    )
    parser.add_argument("--allow-unmeasured", action="store_true", help="Allow pending_tts drafts (smoke test only)")
    parser.add_argument("--clean-canvas", action="store_true", help="Hide safe-zone guide rectangle on placeholder cards")
    parser.add_argument("--threads", type=int, default=None, help="Override FFmpeg x264 threads")
    parser.add_argument("--preset", type=str, default=None, help="Override x264 preset")
    args = parser.parse_args()

    manifest_path = args.manifest.resolve()
    if not manifest_path.is_file():
        sys.exit(f"ERROR: Manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    search_roots = [REPO_ROOT, manifest_path.parent]

    if manifest.get("upload_mode") != "manual_download_only":
        sys.exit(f"BLOCKED: upload_mode must be 'manual_download_only', got {manifest.get('upload_mode')!r}")
    for key in FORBIDDEN_PUBLISH_KEYS:
        if key in manifest or key in manifest.get("render_target", {}):
            sys.exit(f"BLOCKED: forbidden automated upload key '{key}' found")

    validator = load_validator()
    require_measured = not args.allow_unmeasured
    errors, warnings = validator.validate(manifest, require_measured=require_measured, base_dir=REPO_ROOT)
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
    manifest_w = int(manifest["resolution"]["width"])
    manifest_h = int(manifest["resolution"]["height"])
    out_w, out_h = (2160, 3840) if args.target_4k else (manifest_w, manifest_h)
    watermark = resolve_watermark(manifest, args.watermark)
    fps = int(manifest["fps"])
    scenes = manifest["scenes"]
    total_frames = int(scenes[-1]["end_frame"])
    total_sec = total_frames / fps
    max_drift_ms = float(manifest["sync_policy"].get("max_total_drift_ms", 50))

    if profile == "termux":
        preset = args.preset or "veryfast"
        crf = max(manifest_crf, 22)
        threads = args.threads if args.threads is not None else 2
    else:
        preset = args.preset or "medium"
        crf = manifest_crf
        threads = args.threads

    ffmpeg, ffprobe = check_ffmpeg_tools()
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    wm_label = watermark[0] if watermark else "disabled"
    print(
        f"Rendering {manifest_path.name} -> {output_path} | profile={profile} | "
        f"{out_w}x{out_h} | watermark={wm_label!r} | "
        f"{total_frames} frames ({total_sec:.3f}s @ {fps}fps) | preset={preset} crf={crf}"
    )

    if args.video_raw:
        if not args.video_raw.is_file():
            sys.exit(f"ERROR: --video-raw not found: {args.video_raw}")
        with tempfile.TemporaryDirectory(prefix="render_short_mux_") as tmp_str:
            tmp_dir = Path(tmp_str)
            if args.master_audio:
                if not args.master_audio.is_file():
                    sys.exit(f"ERROR: --master-audio not found: {args.master_audio}")
                audio_in = args.master_audio
                audio_mode = "pre_mixed_wav"
            else:
                audio_in = tmp_dir / "master-audio.wav"
                audio_mode = build_audio_track(
                    ffmpeg=ffmpeg,
                    manifest=manifest,
                    search_roots=search_roots,
                    tmp_dir=tmp_dir,
                    total_sec=total_sec,
                    out_wav=audio_in,
                )

            probe_raw = subprocess.run(
                [
                    ffprobe, "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height,pix_fmt,codec_name", "-of", "json", str(args.video_raw),
                ],
                capture_output=True, text=True, check=True,
            )
            raw_streams = json.loads(probe_raw.stdout).get("streams", [])
            raw_v = raw_streams[0] if raw_streams else {}
            raw_w = int(raw_v.get("width") or 0)
            raw_h = int(raw_v.get("height") or 0)
            needs_scale = raw_w != out_w or raw_h != out_h
            needs_pix_tv = raw_v.get("pix_fmt") != "yuv420p"

            vf_parts: list[str] = []
            if needs_scale and needs_pix_tv:
                vf_parts.append(f"scale={out_w}:{out_h}:flags=lanczos:in_range=full:out_range=tv,format=yuv420p")
            elif needs_scale:
                vf_parts.append(f"scale={out_w}:{out_h}:flags=lanczos")
            elif needs_pix_tv:
                vf_parts.append("scale=in_range=full:out_range=tv,format=yuv420p")

            if args.apply_watermark_on_mux and watermark is not None:
                bold_font, _ = find_fonts()
                coord_scale = out_w / manifest_w
                res_scale = out_w / 1080.0
                sz0 = scenes[0]["caption_cue"]["safe_zone"]
                scaled_sz = {k: int(round(int(sz0[k]) * coord_scale)) for k in ("top_px", "bottom_px", "left_px", "right_px")}
                vf_parts.extend(
                    build_watermark_filter(watermark, bold_font, tmp_dir, out_w, out_h, scaled_sz, res_scale)
                )

            if raw_v.get("codec_name") == "h264" and not vf_parts:
                v_args = ["-c:v", "copy"]
            else:
                v_args = [
                    *(["-vf", ",".join(vf_parts)] if vf_parts else []),
                    "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                    "-pix_fmt", "yuv420p", "-color_range", "tv", "-r", str(fps),
                    *(["-threads", str(threads)] if threads is not None else []),
                ]
            run(
                [
                    ffmpeg, "-y", "-i", str(args.video_raw), "-i", str(audio_in),
                    *v_args,
                    "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", "-t", f"{total_sec:.6f}",
                    str(output_path),
                ],
                "mux pre-rendered video with 3-layer audio",
            )
        visual_summary = "pre_rendered_video"
    else:
        bold_font, regular_font = find_fonts()
        vo_by_scene = {s["scene_id"]: s for s in manifest["voiceover"]["segments"]}
        with tempfile.TemporaryDirectory(prefix="render_short_") as tmp_str:
            tmp_dir = Path(tmp_str)
            scrim_png = tmp_dir / "scrim.png"
            write_cinema_scrim_png(scrim_png, height=out_h)

            scene_clips: list[Path] = []
            kinds: list[str] = []
            for idx, sc in enumerate(scenes):
                clip = tmp_dir / f"{sc['id']}.mp4"
                kind = render_scene_clip(
                    ffmpeg=ffmpeg,
                    manifest=manifest,
                    scene=sc,
                    scene_idx=idx,
                    vo_seg=vo_by_scene.get(sc["id"]),
                    bold_font=bold_font,
                    regular_font=regular_font,
                    scrim_png=scrim_png,
                    search_roots=search_roots,
                    tmp_dir=tmp_dir,
                    out_mp4=clip,
                    preset=preset,
                    crf=crf,
                    threads=threads,
                    profile=profile,
                    clean_canvas=args.clean_canvas,
                    out_width=out_w,
                    out_height=out_h,
                    watermark=watermark,
                )
                kinds.append(kind)
                scene_clips.append(clip)
            visual_summary = ",".join(kinds)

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
                search_roots=search_roots,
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

    stats = verify_output(
        ffprobe,
        output_path,
        expected_dur=total_sec,
        max_drift_ms=max_drift_ms,
        expected_width=out_w,
        expected_height=out_h,
    )
    print(
        f"VERIFIED: {output_path}\n"
        f"  Specs: {stats['width']}x{stats['height']} {stats['video_codec']}/{stats['pix_fmt']} + "
        f"{stats['audio_codec']} {stats['sample_rate']}Hz {stats['channels']}ch\n"
        f"  Visuals: {visual_summary} | Audio: {audio_mode}\n"
        f"  Duration: {stats['duration_sec']:.3f}s | A/V drift={stats['av_drift_ms']:.2f}ms | "
        f"Timeline drift={stats['timeline_drift_ms']:.2f}ms | Size={stats['size_bytes'] / 1024:.1f} KiB"
    )
    if profile == "termux":
        print("  Termux tip: cp " + str(output_path) + " ~/storage/downloads/" + output_path.name)
    print("  Upload mode: manual_download_only (upload manually in YouTube Studio).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
