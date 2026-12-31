import React from 'react';

interface Props {
  text?: string;
  topPx?: number;
  leftPx?: number;
  opacity?: number;
}

/** Subtle brand watermark rendered inside the 9:16 top-left safe zone. */
export const Watermark: React.FC<Props> = ({
  text = 'avi D. Flim',
  topPx = 180,
  leftPx = 72,
  opacity = 0.65,
}) => {
  if (!text.trim()) return null;
  return (
    <div
      style={{
        position: 'absolute',
        top: topPx,
        left: leftPx,
        pointerEvents: 'none',
        opacity,
        padding: '6px 14px',
        borderRadius: 10,
        backgroundColor: 'rgba(2, 6, 16, 0.35)',
        border: '1px solid rgba(255, 255, 255, 0.16)',
        fontFamily: 'Inter, "DejaVu Sans", system-ui, sans-serif',
        fontSize: 23,
        fontWeight: 700,
        letterSpacing: '0.04em',
        color: '#FFFFFF',
        textShadow: '0 2px 8px rgba(0, 0, 0, 0.85)',
      }}
    >
      {text}
    </div>
  );
};
