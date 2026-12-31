import React from 'react';
import {interpolate} from 'remotion';
import type {SceneSpec} from '../types';

interface Props {
  scene: SceneSpec;
  localFrame: number;
  fps: number;
  eyebrow?: string;
  metricLabel?: string;
  metricValue?: string;
  accent?: string;
}

export const SceneHud: React.FC<Props> = ({
  scene,
  localFrame,
  fps,
  eyebrow,
  metricLabel,
  metricValue,
  accent = '#38bdf8',
}) => {
  const {safe_zone} = scene.caption_cue;
  const opacity = interpolate(localFrame, [0, Math.round(fps * 0.35)], [0, 1], {
    extrapolateRight: 'clamp',
  });
  const translateY = interpolate(localFrame, [0, Math.round(fps * 0.4)], [18, 0], {
    extrapolateRight: 'clamp',
  });

  return (
    <div
      style={{
        position: 'absolute',
        top: safe_zone.top_px + 20,
        left: safe_zone.left_px,
        right: safe_zone.right_px,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        pointerEvents: 'none',
        opacity,
        transform: `translateY(${translateY}px)`,
      }}
    >
      {eyebrow && (
        <div
          style={{
            fontFamily: 'Inter, "DejaVu Sans", system-ui, sans-serif',
            fontSize: 24,
            fontWeight: 700,
            letterSpacing: '0.18em',
            textTransform: 'uppercase',
            color: accent,
            marginBottom: 12,
            textShadow: '0 2px 10px rgba(0,0,0,0.85)',
          }}
        >
          {eyebrow}
        </div>
      )}
      {scene.on_screen_text && (
        <div
          style={{
            fontFamily: 'Inter, "DejaVu Sans", system-ui, sans-serif',
            fontSize: 58,
            fontWeight: 900,
            lineHeight: 1.08,
            color: '#FFFFFF',
            textAlign: 'center',
            letterSpacing: '-0.025em',
            textShadow: '0 4px 20px rgba(0,0,0,0.9)',
          }}
        >
          {scene.on_screen_text}
        </div>
      )}
      {metricLabel && metricValue && (
        <div
          style={{
            marginTop: 22,
            display: 'flex',
            alignItems: 'baseline',
            gap: 14,
            padding: '10px 24px',
            borderRadius: 999,
            backgroundColor: 'rgba(8, 14, 28, 0.72)',
            border: `1.5px solid ${accent}66`,
            boxShadow: `0 0 24px ${accent}33`,
          }}
        >
          <span
            style={{
              fontFamily: 'Inter, "DejaVu Sans", system-ui, sans-serif',
              fontSize: 22,
              fontWeight: 700,
              color: '#cbd5e1',
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
            }}
          >
            {metricLabel}
          </span>
          <span
            style={{
              fontFamily: '"DejaVu Sans Mono", ui-monospace, monospace',
              fontSize: 34,
              fontWeight: 800,
              color: accent,
            }}
          >
            {metricValue}
          </span>
        </div>
      )}
    </div>
  );
};
