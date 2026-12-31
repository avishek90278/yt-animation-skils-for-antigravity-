import React from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import manifestJson from './data/manifest.json';
import type {SceneSpec, VideoManifest, VoiceoverSegment} from './types';
import {CaptionOverlay} from './components/CaptionOverlay';
import {SceneHud} from './components/SceneHud';
import {Watermark} from './components/Watermark';
import {Scene01OrbitSpin} from './scenes/Scene01OrbitSpin';
import {Scene02WindVectors} from './scenes/Scene02WindVectors';
import {Scene03WaveSim} from './scenes/Scene03WaveSim';
import {Scene04MegacityImpact} from './scenes/Scene04MegacityImpact';
import {Scene05DayNightGlobe} from './scenes/Scene05DayNightGlobe';
import {clamp} from './utils/rng';

const manifest = manifestJson as unknown as VideoManifest;

const SceneWrapper: React.FC<{
  scene: SceneSpec;
  voSegment?: VoiceoverSegment;
}> = ({scene, voSegment}) => {
  const localFrame = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const progress = clamp(localFrame / Math.max(1, scene.duration_frames - 1), 0, 1);

  // Smooth cinema dip-to-dark transitions
  const fadeOut = interpolate(
    localFrame,
    [Math.max(0, scene.duration_frames - 8), scene.duration_frames],
    [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}
  );
  const fadeIn = interpolate(localFrame, [0, 7], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const blackCover = Math.max(fadeIn, fadeOut) * 0.85;

  let eyebrow = 'SCIENCE DOCUMENTARY';
  let metricLabel: string | undefined;
  let metricValue: string | undefined;
  let accent = '#38bdf8';
  let sceneNode: React.ReactNode = null;

  switch (scene.id) {
    case 'scene-01': {
      eyebrow = '01 · EQUATORIAL VELOCITY';
      const speed =
        progress < 0.72
          ? 1670
          : Math.round(1670 * Math.pow(1 - clamp((progress - 0.72) / 0.12, 0, 1), 2));
      metricLabel = 'Crust Speed';
      metricValue = `${speed.toLocaleString()} km/h`;
      accent = progress >= 0.72 ? '#f97316' : '#38bdf8';
      sceneNode = (
        <Scene01OrbitSpin
          width={width}
          height={height}
          localFrame={localFrame}
          durationFrames={scene.duration_frames}
        />
      );
      break;
    }
    case 'scene-02': {
      eyebrow = '02 · ATMOSPHERIC INERTIA';
      const mach = (0.6 + progress * 0.85).toFixed(2);
      metricLabel = 'Shear Wind';
      metricValue = `MACH ${mach}`;
      accent = '#fbbf24';
      sceneNode = (
        <Scene02WindVectors
          width={width}
          height={height}
          localFrame={localFrame}
          durationFrames={scene.duration_frames}
        />
      );
      break;
    }
    case 'scene-03': {
      eyebrow = '03 · OCEAN MOMENTUM';
      const surge = Math.round(180 + progress * 1450);
      metricLabel = 'Wave Front';
      metricValue = `${surge} m`;
      accent = '#38bdf8';
      sceneNode = (
        <Scene03WaveSim
          width={width}
          height={height}
          localFrame={localFrame}
          durationFrames={scene.duration_frames}
        />
      );
      break;
    }
    case 'scene-04': {
      eyebrow = '04 · SURFACE DECELERATION';
      const gust = Math.round(900 + progress * 770);
      metricLabel = 'Impact Gust';
      metricValue = `${gust.toLocaleString()} km/h`;
      accent = '#fb923c';
      sceneNode = (
        <Scene04MegacityImpact
          width={width}
          height={height}
          localFrame={localFrame}
          durationFrames={scene.duration_frames}
        />
      );
      break;
    }
    default: {
      eyebrow = '05 · TIDAL LOCK AFTERMATH';
      metricLabel = 'Cycle';
      metricValue = '6 MO DAY / 6 MO NIGHT';
      accent = '#fde68a';
      sceneNode = (
        <Scene05DayNightGlobe
          width={width}
          height={height}
          localFrame={localFrame}
          durationFrames={scene.duration_frames}
        />
      );
      break;
    }
  }

  return (
    <AbsoluteFill style={{backgroundColor: '#02050c', overflow: 'hidden'}}>
      {sceneNode}

      {/* Top/bottom subtle gradient scrims for guaranteed mobile legibility */}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(180deg, rgba(2,6,16,0.72) 0%, rgba(2,6,16,0.0) 24%, rgba(2,6,16,0.0) 58%, rgba(2,6,16,0.86) 100%)',
          pointerEvents: 'none',
        }}
      />

      <SceneHud
        scene={scene}
        localFrame={localFrame}
        fps={fps}
        eyebrow={eyebrow}
        metricLabel={metricLabel}
        metricValue={metricValue}
        accent={accent}
      />

      <CaptionOverlay scene={scene} voSegment={voSegment} localFrame={localFrame} fps={fps} />

      {/* Dip-to-dark scene transition */}
      <AbsoluteFill
        style={{
          backgroundColor: '#000000',
          opacity: blackCover,
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};

export const EarthDocumentary: React.FC = () => {
  const voByScene = new Map(manifest.voiceover.segments.map((s) => [s.scene_id, s]));
  const wm = manifest.watermark;
  const wmEnabled = wm?.enabled ?? true;
  const wmText = wm?.text ?? 'avi D. Flim';
  const wmOpacity = wm?.opacity ?? 0.65;

  return (
    <AbsoluteFill style={{backgroundColor: '#02050c'}}>
      {manifest.scenes.map((scene) => (
        <Sequence
          key={scene.id}
          from={scene.start_frame}
          durationInFrames={scene.duration_frames}
          name={`${scene.id}-${scene.engine}`}
        >
          <SceneWrapper scene={scene} voSegment={voByScene.get(scene.id)} />
        </Sequence>
      ))}
      {wmEnabled && (
        <Watermark text={wmText} topPx={180} leftPx={72} opacity={wmOpacity} />
      )}
    </AbsoluteFill>
  );
};
