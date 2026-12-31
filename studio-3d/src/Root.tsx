import React from 'react';
import {Composition} from 'remotion';
import manifestJson from './data/manifest.json';
import {EarthDocumentary} from './EarthDocumentary';
import type {VideoManifest} from './types';

const manifest = manifestJson as unknown as VideoManifest;
const totalFrames = manifest.scenes[manifest.scenes.length - 1].end_frame;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="EarthStopsRotating"
      component={EarthDocumentary}
      durationInFrames={totalFrames}
      fps={manifest.fps}
      width={manifest.resolution.width}
      height={manifest.resolution.height}
    />
  );
};
