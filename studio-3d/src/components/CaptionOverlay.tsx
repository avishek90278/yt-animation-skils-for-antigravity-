import React from 'react';
import {interpolate} from 'remotion';
import type {SceneSpec, VoiceoverSegment} from '../types';

function chunkLines(text: string, maxChars: number, maxLines: number): string[][] {
  const words = text.trim().split(/\s+/);
  const lines: string[] = [];
  let current = '';
  for (const w of words) {
    if (!current) {
      current = w;
    } else if (current.length + 1 + w.length <= maxChars) {
      current = `${current} ${w}`;
    } else {
      lines.push(current);
      current = w;
    }
  }
  if (current) lines.push(current);

  const chunks: string[][] = [];
  for (let i = 0; i < lines.length; i += maxLines) {
    chunks.push(lines.slice(i, i + maxLines));
  }
  return chunks;
}

interface Props {
  scene: SceneSpec;
  voSegment?: VoiceoverSegment;
  localFrame: number;
  fps: number;
}

export const CaptionOverlay: React.FC<Props> = ({scene, voSegment, localFrame, fps}) => {
  const {safe_zone, max_chars_per_line, max_lines, min_font_size_px = 56} = scene.caption_cue;
  const fontSize = Math.max(56, min_font_size_px);
  // Keep captions comfortably inside 864px safe width for bold sans-serif glyphs
  const effectiveChars = Math.min(22, max_chars_per_line);
  const chunks = chunkLines(scene.narration_text, effectiveChars, Math.min(2, max_lines));
  if (chunks.length === 0) return null;

  const t = localFrame / fps;
  const winStart = voSegment?.offset_in_scene_sec ?? 0.15;
  const winDur = Math.min(
    voSegment?.measured_duration_sec ?? scene.duration_sec - winStart - 0.25,
    scene.duration_sec - winStart
  );
  if (t < winStart - 0.05 || t > winStart + winDur + 0.15) {
    return null;
  }

  const weights = chunks.map((ch) => Math.max(1, ch.join(' ').length));
  const totalW = weights.reduce((a, b) => a + b, 0);
  let cursor = winStart;
  let activeIdx = chunks.length - 1;
  let chunkStart = winStart;

  for (let i = 0; i < chunks.length; i++) {
    const slot = winDur * (weights[i] / totalW);
    if (t <= cursor + slot || i === chunks.length - 1) {
      activeIdx = i;
      chunkStart = cursor;
      break;
    }
    cursor += slot;
  }

  const ageFrames = Math.max(0, (t - chunkStart) * fps);
  const popScale = interpolate(ageFrames, [0, 5], [0.94, 1.0], {extrapolateRight: 'clamp'});
  const fade = interpolate(ageFrames, [0, 4], [0, 1], {extrapolateRight: 'clamp'});

  return (
    <div
      style={{
        position: 'absolute',
        left: safe_zone.left_px,
        right: safe_zone.right_px,
        bottom: safe_zone.bottom_px + 28,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          backgroundColor: 'rgba(6, 10, 20, 0.72)',
          border: '1px solid rgba(56, 189, 248, 0.28)',
          borderRadius: 20,
          padding: '16px 28px',
          maxWidth: '100%',
          transform: `scale(${popScale})`,
          opacity: fade,
          boxShadow: '0 10px 30px rgba(0, 0, 0, 0.55)',
          backdropFilter: 'blur(8px)',
        }}
      >
        {chunks[activeIdx].map((line, i) => (
          <div
            key={i}
            style={{
              fontFamily: 'Inter, "DejaVu Sans", system-ui, sans-serif',
              fontSize,
              fontWeight: 800,
              lineHeight: 1.15,
              color: '#FFFFFF',
              textAlign: 'center',
              letterSpacing: '-0.02em',
              textShadow: '0 3px 10px rgba(0,0,0,0.85)',
              whiteSpace: 'nowrap',
            }}
          >
            {line}
          </div>
        ))}
      </div>
    </div>
  );
};
