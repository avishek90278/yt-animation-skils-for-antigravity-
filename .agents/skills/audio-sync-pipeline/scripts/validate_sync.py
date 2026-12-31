#!/usr/bin/env python3
"""Validate explanation-video manifest.json for sync, 3-layer audio, and manual-download cloud render gates.

Zero external dependencies (Python 3.9+ stdlib only). Optionally calls ffprobe
when --probe-files is passed.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

ALLOWED_FPS = {24, 30, 60}
ALLOWED_PURPOSES = {"hook", "concept", "mechanism", "proof", "example", "recap", "cta"}
ALLOWED_ENGINES = {"remotion", "threejs", "manim", "hybrid"}
ALLOWED_LAYER_ENGINES = {"remotion", "threejs", "manim"}
ALLOWED_TRANSITIONS = {"cut", "crossfade", "whip", "zoom"}
ALLOWED_SFX_TRIGGERS = {
    "scene_enter",
    "transition",
    "reveal",
    "emphasis",
    "equation_write",
    "camera_move",
    "cta",
}
ALLOWED_RESOLUTIONS = {(1080, 1920), (2160, 3840)}
ALLOWED_RENDER_PROVIDERS = {
    "cloud_vm_gdrive",
    "github_actions",
    "kaggle",
    "termux_ffmpeg",
    "cloud_run_job",
    "remotion_lambda",
    "modal",
}
ALLOWED_RENDER_MODES = {"cloud_only", "offline_external"}
ALLOWED_WATERMARK_POS = {"top-left", "top-right", "bottom-left", "bottom-right"}
HEAVY_MOBILE_ENGINES = {"threejs", "manim", "hybrid"}
FORBIDDEN_PUBLISH_KEYS = {"publish", "youtube_upload", "auto_publish", "oauth", "api_upload"}


def probe_duration_sec(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def require_keys(obj: dict[str, Any], keys: list[str], ctx: str, errors: list[str]) -> bool:
    ok = True
    for k in keys:
        if k not in obj:
            errors.append(f"{ctx}: missing required key '{k}'")
            ok = False
    return ok


def validate(
    manifest: dict[str, Any],
    require_measured: bool = False,
    probe_files: bool = False,
    base_dir: Path | None = None,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    top_keys = [
        "schema_version",
        "project_id",
        "title",
        "topic",
        "fps",
        "resolution",
        "upload_mode",
        "sync_policy",
        "scenes",
        "voiceover",
        "sfx",
        "bgm",
        "render_target",
    ]
    if not require_keys(manifest, top_keys, "manifest", errors):
        return errors, warnings

    if manifest["upload_mode"] != "manual_download_only":
        errors.append(
            f"manifest.upload_mode MUST be 'manual_download_only' (got {manifest['upload_mode']!r})"
        )

    for bad_key in FORBIDDEN_PUBLISH_KEYS:
        if bad_key in manifest:
            errors.append(f"manifest: forbidden automated upload key '{bad_key}' present")

    fps = manifest["fps"]
    if fps not in ALLOWED_FPS:
        errors.append(f"manifest.fps must be one of {sorted(ALLOWED_FPS)}, got {fps!r}")
        return errors, warnings

    res = manifest["resolution"]
    res_pair = (res.get("width"), res.get("height"))
    if res_pair not in ALLOWED_RESOLUTIONS or res.get("aspect_ratio") != "9:16":
        errors.append("manifest.resolution must be 1080x1920 or 2160x3840 (4K) with aspect_ratio '9:16'")
        return errors, warnings
    res_scale = res_pair[0] / 1080.0

    wm = manifest.get("watermark")
    if wm is not None:
        if not isinstance(wm, dict):
            errors.append("manifest.watermark must be an object")
        elif wm.get("enabled", True):
            if not str(wm.get("text", "")).strip():
                errors.append("manifest.watermark.text must be non-empty when enabled")
            if wm.get("position", "top-left") not in ALLOWED_WATERMARK_POS:
                errors.append(f"manifest.watermark.position must be one of {sorted(ALLOWED_WATERMARK_POS)}")
            op = float(wm.get("opacity", 0.65))
            if not (0.15 <= op <= 1.0):
                errors.append("manifest.watermark.opacity must be between 0.15 and 1.0")

    sync_policy = manifest["sync_policy"]
    max_drift_ms = float(sync_policy.get("max_total_drift_ms", 50))
    frame_tol = int(sync_policy.get("frame_tolerance", 1))

    # --- Scenes validation ---
    scenes = manifest["scenes"]
    if not isinstance(scenes, list) or not scenes:
        errors.append("manifest.scenes must be a non-empty list")
        return errors, warnings

    scene_map: dict[str, dict[str, Any]] = {}
    expected_start = 0
    for idx, sc in enumerate(scenes, start=1):
        ctx = f"scenes[{idx - 1}]"
        s_keys = [
            "id",
            "order",
            "purpose",
            "engine",
            "start_frame",
            "end_frame",
            "duration_frames",
            "duration_sec",
            "narration_text",
            "visual_spec",
            "transition_out",
            "caption_cue",
        ]
        if not require_keys(sc, s_keys, ctx, errors):
            continue

        sid = sc["id"]
        if sid in scene_map:
            errors.append(f"{ctx}: duplicate scene id '{sid}'")
        scene_map[sid] = sc

        if sc["order"] != idx:
            errors.append(f"{ctx} ({sid}): expected order {idx}, got {sc['order']}")
        if sc["purpose"] not in ALLOWED_PURPOSES:
            errors.append(f"{ctx} ({sid}): invalid purpose '{sc['purpose']}'")

        engine = sc["engine"]
        if engine not in ALLOWED_ENGINES:
            errors.append(f"{ctx} ({sid}): invalid engine '{engine}'")
        layers = sc.get("layers")
        if engine == "hybrid":
            if not isinstance(layers, list) or len(layers) < 2:
                errors.append(f"{ctx} ({sid}): hybrid engine requires 'layers' with >= 2 engines")
            elif any(layer not in ALLOWED_LAYER_ENGINES for layer in layers):
                errors.append(
                    f"{ctx} ({sid}): hybrid layers must be subset of {sorted(ALLOWED_LAYER_ENGINES)}"
                )

        uses_threejs = engine == "threejs" or (
            engine == "hybrid" and isinstance(layers, list) and "threejs" in layers
        )
        if uses_threejs and not sc.get("visual_spec", {}).get("camera"):
            errors.append(f"{ctx} ({sid}): Three.js scenes require visual_spec.camera")

        df = sc["duration_frames"]
        sf = sc["start_frame"]
        ef = sc["end_frame"]
        ds = sc["duration_sec"]
        if not isinstance(df, int) or df <= 0:
            errors.append(f"{ctx} ({sid}): duration_frames must be positive int")
            continue
        if sf != expected_start:
            errors.append(f"{ctx} ({sid}): start_frame {sf} != expected contiguous frame {expected_start}")
        if ef != sf + df:
            errors.append(f"{ctx} ({sid}): end_frame {ef} != start_frame + duration_frames ({sf + df})")
        expected_start = ef

        expected_sec = df / fps
        if abs(float(ds) - expected_sec) > 0.002:
            errors.append(f"{ctx} ({sid}): duration_sec {ds} != duration_frames/fps ({expected_sec:.3f})")

        tr = sc["transition_out"]
        if tr.get("type") not in ALLOWED_TRANSITIONS:
            errors.append(f"{ctx} ({sid}): invalid transition_out.type '{tr.get('type')}'")
        if tr.get("type") == "cut" and tr.get("duration_frames", 0) != 0:
            errors.append(f"{ctx} ({sid}): 'cut' transition must have duration_frames == 0")

        cap = sc["caption_cue"]
        sz = cap.get("safe_zone", {})
        min_top = int(round(180 * res_scale))
        min_bottom = int(round(320 * res_scale))
        min_left = int(round(72 * res_scale))
        min_right = int(round(144 * res_scale))
        min_font = int(round(56 * res_scale))
        if sz.get("top_px", 0) < min_top or sz.get("bottom_px", 0) < min_bottom:
            errors.append(f"{ctx} ({sid}): caption safe_zone requires top_px >= {min_top} and bottom_px >= {min_bottom}")
        if sz.get("left_px", 0) < min_left or sz.get("right_px", 0) < min_right:
            errors.append(f"{ctx} ({sid}): caption safe_zone requires left_px >= {min_left} and right_px >= {min_right}")
        if cap.get("min_font_size_px", min_font) < min_font:
            errors.append(f"{ctx} ({sid}): caption min_font_size_px must be >= {min_font} for {res_pair[0]}x{res_pair[1]} mobile readability")
        if cap.get("max_chars_per_line", 999) > 28:
            errors.append(f"{ctx} ({sid}): caption max_chars_per_line must be <= 28")
        if cap.get("max_lines", 999) > 2:
            errors.append(f"{ctx} ({sid}): caption max_lines must be <= 2")
        max_cps = float(cap.get("max_cps", 17.0))
        actual_cps = len(sc["narration_text"].strip()) / expected_sec
        if actual_cps > max_cps:
            errors.append(f"{ctx} ({sid}): narration CPS {actual_cps:.2f} exceeds max_cps {max_cps}")

    total_frames = expected_start
    total_sec = total_frames / fps

    # --- Layer 1: Voiceover validation ---
    vo = manifest["voiceover"]
    require_keys(
        vo,
        ["provider", "voice_id", "sample_rate_hz", "channels", "target_lufs", "segments"],
        "voiceover",
        errors,
    )
    if vo.get("sample_rate_hz") != 48000:
        errors.append(f"voiceover.sample_rate_hz must be 48000, got {vo.get('sample_rate_hz')}")
    if vo.get("channels") != 1:
        warnings.append(f"voiceover.channels is {vo.get('channels')}; mono (1) is recommended")

    pad_end = float(vo.get("pad_end_sec", 0.25))
    segments = vo.get("segments", [])
    seen_vo: set[str] = set()
    for idx, seg in enumerate(segments):
        ctx = f"voiceover.segments[{idx}]"
        if not require_keys(
            seg,
            ["scene_id", "audio_file", "text", "measured_duration_sec", "offset_in_scene_sec", "alignment_status"],
            ctx,
            errors,
        ):
            continue
        sid = seg["scene_id"]
        if sid not in scene_map:
            errors.append(f"{ctx}: unknown scene_id '{sid}'")
            continue
        seen_vo.add(sid)
        sc = scene_map[sid]
        if seg["text"] != sc["narration_text"]:
            errors.append(f"{ctx} ({sid}): voiceover text does not match scenes[].narration_text")

        measured = seg["measured_duration_sec"]
        offset = float(seg["offset_in_scene_sec"])
        sc_start_sec = sc["start_frame"] / fps
        sc_end_sec = sc["end_frame"] / fps
        sc_dur_sec = sc["duration_frames"] / fps

        if offset < 0:
            errors.append(f"{ctx} ({sid}): offset_in_scene_sec must be >= 0")

        if measured is None:
            if require_measured:
                errors.append(f"{ctx} ({sid}): measured_duration_sec is null (--require-measured active)")
            else:
                warnings.append(f"{ctx} ({sid}): TTS not yet measured (alignment_status='{seg['alignment_status']}')")
        else:
            measured_f = float(measured)
            if measured_f <= 0:
                errors.append(f"{ctx} ({sid}): measured_duration_sec must be > 0")
            required_sec = offset + measured_f + pad_end
            required_frames = math.ceil(required_sec * fps)
            if sc["duration_frames"] + frame_tol < required_frames:
                errors.append(
                    f"{ctx} ({sid}): scene duration {sc['duration_frames']} frames ({sc_dur_sec:.3f}s) "
                    f"is shorter than required {required_frames} frames ({required_sec:.3f}s)"
                )
            if "start_sec" in seg and seg["start_sec"] is not None:
                if abs(float(seg["start_sec"]) - (sc_start_sec + offset)) > max_drift_ms / 1000.0:
                    errors.append(f"{ctx} ({sid}): start_sec drift exceeds {max_drift_ms}ms")
            if "end_sec" in seg and seg["end_sec"] is not None:
                if float(seg["end_sec"]) > sc_end_sec + (max_drift_ms / 1000.0):
                    errors.append(f"{ctx} ({sid}): end_sec {seg['end_sec']} overflows scene end {sc_end_sec:.3f}s")
                if (
                    abs((float(seg["end_sec"]) - float(seg.get("start_sec", sc_start_sec + offset))) - measured_f)
                    > max_drift_ms / 1000.0
                ):
                    errors.append(
                        f"{ctx} ({sid}): (end_sec - start_sec) differs from measured_duration_sec by > {max_drift_ms}ms"
                    )
            if require_measured and seg["alignment_status"] != "aligned":
                errors.append(
                    f"{ctx} ({sid}): alignment_status must be 'aligned', got '{seg['alignment_status']}'"
                )

            if probe_files:
                root = base_dir or Path(".")
                audio_path = root / seg["audio_file"]
                if not audio_path.exists():
                    errors.append(f"{ctx} ({sid}): audio file not found: {audio_path}")
                else:
                    actual_dur = probe_duration_sec(audio_path)
                    drift_ms = abs(actual_dur - measured_f) * 1000.0
                    if drift_ms > max_drift_ms:
                        errors.append(
                            f"{ctx} ({sid}): ffprobe duration {actual_dur:.3f}s vs manifest {measured_f:.3f}s "
                            f"(drift {drift_ms:.1f}ms > {max_drift_ms}ms)"
                        )

    missing_vo = set(scene_map) - seen_vo
    if missing_vo:
        errors.append(f"voiceover.segments missing entries for scenes: {sorted(missing_vo)}")

    # --- Layer 2: SFX validation ---
    sfx = manifest["sfx"]
    require_keys(sfx, ["target_peak_dbfs", "sample_rate_hz", "cues"], "sfx", errors)
    if sfx.get("sample_rate_hz") != 48000:
        errors.append("sfx.sample_rate_hz must be 48000")
    if float(sfx.get("target_peak_dbfs", 0)) > -6.0:
        errors.append("sfx.target_peak_dbfs must be <= -6.0")

    seen_sfx: set[str] = set()
    for idx, cue in enumerate(sfx.get("cues", [])):
        ctx = f"sfx.cues[{idx}]"
        if not require_keys(
            cue,
            ["id", "scene_id", "trigger_type", "file", "at_frame", "at_sec", "duration_sec", "gain_db", "fade_out_sec"],
            ctx,
            errors,
        ):
            continue
        cid = cue["id"]
        if cid in seen_sfx:
            errors.append(f"{ctx}: duplicate cue id '{cid}'")
        seen_sfx.add(cid)
        sid = cue["scene_id"]
        if sid not in scene_map:
            errors.append(f"{ctx} ({cid}): unknown scene_id '{sid}'")
            continue
        if cue["trigger_type"] not in ALLOWED_SFX_TRIGGERS:
            errors.append(f"{ctx} ({cid}): invalid trigger_type '{cue['trigger_type']}'")
        sc = scene_map[sid]
        af = cue["at_frame"]
        if not isinstance(af, int) or not (sc["start_frame"] <= af < sc["end_frame"]):
            errors.append(f"{ctx} ({cid}): at_frame {af} outside scene {sid} [{sc['start_frame']}, {sc['end_frame']})")
        if abs(float(cue["at_sec"]) - (af / fps)) > 0.002:
            errors.append(f"{ctx} ({cid}): at_sec {cue['at_sec']} != at_frame/fps ({af / fps:.3f})")
        if float(cue["gain_db"]) > -3.0:
            errors.append(f"{ctx} ({cid}): gain_db {cue['gain_db']} exceeds -3.0 ceiling")
        if float(cue["fade_out_sec"]) < 0.02:
            errors.append(f"{ctx} ({cid}): fade_out_sec must be >= 0.02 to prevent pops")

    # --- Layer 3: BGM ducking validation ---
    bgm = manifest["bgm"]
    require_keys(
        bgm,
        ["file", "license", "sample_rate_hz", "base_gain_db", "ducked_gain_db", "fade_in_sec", "fade_out_sec", "ducking"],
        "bgm",
        errors,
    )
    if bgm.get("sample_rate_hz") != 48000:
        errors.append("bgm.sample_rate_hz must be 48000")
    lic = str(bgm.get("license", "")).strip().lower()
    if not lic or lic in {"unknown", "none", "tbd"}:
        errors.append("bgm.license must specify a cleared license (e.g., CC0, royalty-free-verified)")
    base_db = float(bgm.get("base_gain_db", 0))
    duck_db = float(bgm.get("ducked_gain_db", 0))
    if duck_db > base_db - 8.0:
        errors.append(f"bgm.ducked_gain_db ({duck_db}) must be at least 8 dB below base_gain_db ({base_db})")
    ducking = bgm.get("ducking", {})
    if ducking.get("enabled") is not True:
        errors.append("bgm.ducking.enabled must be true")
    if ducking.get("mode") != "sidechaincompress":
        errors.append("bgm.ducking.mode must be 'sidechaincompress'")
    if float(bgm.get("fade_in_sec", 0)) < 0.25 or float(bgm.get("fade_out_sec", 0)) < 1.0:
        errors.append("bgm requires fade_in_sec >= 0.25 and fade_out_sec >= 1.0")

    # --- Render target & manual-download artifact gate ---
    rt = manifest["render_target"]
    require_keys(rt, ["mode", "provider", "output", "artifacts", "thermal_guard", "mix_targets"], "render_target", errors)
    for bad_key in FORBIDDEN_PUBLISH_KEYS:
        if bad_key in rt:
            errors.append(f"render_target: forbidden automated upload key '{bad_key}' present")
    mode = rt.get("mode")
    provider = rt.get("provider")
    if mode not in ALLOWED_RENDER_MODES:
        errors.append(f"render_target.mode must be one of {sorted(ALLOWED_RENDER_MODES)}")
    if provider not in ALLOWED_RENDER_PROVIDERS:
        errors.append(f"render_target.provider must be one of {sorted(ALLOWED_RENDER_PROVIDERS)}")
    if provider in ALLOWED_RENDER_PROVIDERS and provider != "termux_ffmpeg" and mode != "cloud_only":
        errors.append(f"render_target.mode must be 'cloud_only' when provider is '{provider}'")
    if provider == "termux_ffmpeg":
        heavy = [sc["id"] for sc in scenes if sc.get("engine") in HEAVY_MOBILE_ENGINES]
        if heavy:
            warnings.append(
                f"provider 'termux_ffmpeg' is intended for lightweight FFmpeg-only renders/muxing; "
                f"offload heavy scenes {heavy} to 'cloud_vm_gdrive', 'kaggle', or 'github_actions' first"
            )

    out = rt.get("output", {})
    if (
        out.get("container") != "mp4"
        or (out.get("width"), out.get("height")) != res_pair
        or out.get("aspect_ratio") != "9:16"
        or out.get("fps") != fps
        or out.get("audio_sample_rate_hz") != 48000
        or out.get("pixel_format") != "yuv420p"
    ):
        errors.append(
            f"render_target.output must target {res_pair[0]}x{res_pair[1]} (9:16) MP4, yuv420p, matching fps, 48000Hz audio"
        )

    artifacts = rt.get("artifacts", {})
    if provider == "github_actions" and artifacts.get("upload_as_workflow_artifact") is not True:
        errors.append(
            "render_target.artifacts.upload_as_workflow_artifact must be true for provider 'github_actions'"
        )
    if not str(artifacts.get("artifact_name", "")).strip():
        errors.append("render_target.artifacts.artifact_name must be non-empty")
    if artifacts.get("retention_days") != 1:
        errors.append(
            f"render_target.artifacts.retention_days must be 1 for lean public-repo storage (got {artifacts.get('retention_days')!r})"
        )

    tg = rt.get("thermal_guard", {})
    if tg.get("allow_local_mobile_render") is not False:
        errors.append("render_target.thermal_guard.allow_local_mobile_render must be false")

    if not errors and total_sec < 1.0:
        warnings.append(f"Total duration is very short ({total_sec:.2f}s)")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate explanation-video manifest.json")
    parser.add_argument("manifest", type=Path, help="Path to manifest.json")
    parser.add_argument(
        "--require-measured",
        action="store_true",
        help="Fail if any VO segment lacks measured duration or aligned status",
    )
    parser.add_argument(
        "--probe-files",
        action="store_true",
        help="Run ffprobe on referenced VO files to verify durations",
    )
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=None,
        help="Project root for resolving relative audio paths",
    )
    args = parser.parse_args()

    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: Could not load manifest '{args.manifest}': {exc}", file=sys.stderr)
        return 2

    errors, warnings = validate(
        data,
        require_measured=args.require_measured,
        probe_files=args.probe_files,
        base_dir=args.base_dir or args.manifest.parent,
    )

    total_frames = data["scenes"][-1]["end_frame"] if data.get("scenes") else 0
    fps = data.get("fps", 30)
    print(
        f"Manifest: {args.manifest} | Scenes: {len(data.get('scenes', []))} | "
        f"Total: {total_frames} frames ({total_frames / fps:.3f}s @ {fps}fps) | "
        f"Upload Mode: {data.get('upload_mode')}"
    )
    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if errors:
        print(f"FAILED with {len(errors)} error(s).")
        return 1
    print(f"PASSED ({len(warnings)} warning(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
