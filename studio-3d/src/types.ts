export interface SafeZone {
  top_px: number;
  bottom_px: number;
  left_px: number;
  right_px: number;
}

export interface CaptionCue {
  style: string;
  safe_zone: SafeZone;
  min_font_size_px?: number;
  max_chars_per_line: number;
  max_lines: number;
  max_cps: number;
}

export interface CameraSpec {
  move: string;
  fov: number;
  from: [number, number, number];
  to: [number, number, number];
  easing: string;
}

export interface SceneSpec {
  id: string;
  order: number;
  purpose: string;
  engine: 'remotion' | 'threejs' | 'manim' | 'hybrid';
  layers?: string[];
  start_frame: number;
  end_frame: number;
  duration_frames: number;
  duration_sec: number;
  narration_text: string;
  on_screen_text?: string;
  visual_spec: {
    summary: string;
    camera?: CameraSpec;
    assets?: string[];
    palette_role?: string;
  };
  transition_out: {
    type: string;
    duration_frames: number;
  };
  caption_cue: CaptionCue;
}

export interface VoiceoverSegment {
  scene_id: string;
  audio_file: string;
  stem_file?: string;
  text: string;
  measured_duration_sec: number | null;
  offset_in_scene_sec: number;
  start_sec: number | null;
  end_sec: number | null;
  alignment_status: string;
}

export interface VideoManifest {
  schema_version: string;
  project_id: string;
  title: string;
  topic: string;
  fps: number;
  resolution: {
    width: number;
    height: number;
    aspect_ratio: string;
  };
  upload_mode: 'manual_download_only';
  watermark?: {
    enabled?: boolean;
    text?: string;
    position?: 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right';
    opacity?: number;
  };
  scenes: SceneSpec[];
  voiceover: {
    segments: VoiceoverSegment[];
    pad_start_sec?: number;
    pad_end_sec?: number;
  };
}
