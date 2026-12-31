import React, {useEffect, useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {buildEarthTextures, makeAtmosphereMaterial} from '../utils/earthTextures';
import {clamp, easeOutQuart, mulberry32} from '../utils/rng';

interface Props {
  width: number;
  height: number;
  localFrame: number;
  durationFrames: number;
}

interface WindStreak {
  lat: number;
  lonOffset: number;
  alt: number;
  speed: number;
  length: number;
  color: string;
}

const CameraRig: React.FC<{x: number; y: number; z: number; lx: number; ly: number; lz: number}> = ({
  x,
  y,
  z,
  lx,
  ly,
  lz,
}) => {
  const {camera} = useThree();
  camera.position.set(x, y, z);
  camera.lookAt(lx, ly, lz);
  camera.updateMatrixWorld();
  return null;
};

const SceneContent: React.FC<{localFrame: number; durationFrames: number}> = ({
  localFrame,
  durationFrames,
}) => {
  const textures = useMemo(() => buildEarthTextures(1024, 512), []);
  const atmoMat = useMemo(() => makeAtmosphereMaterial('#38bdf8', 3.0, 1.3), []);

  const streaks = useMemo<WindStreak[]>(() => {
    const rng = mulberry32(202);
    const out: WindStreak[] = [];
    for (let i = 0; i < 64; i++) {
      out.push({
        lat: 0.72 + (rng() - 0.5) * 0.75,
        lonOffset: rng() * Math.PI * 2,
        alt: 5.58 + rng() * 0.95,
        speed: 1.4 + rng() * 1.8,
        length: 0.25 + rng() * 0.35,
        color: i % 3 === 0 ? '#fbbf24' : i % 3 === 1 ? '#38bdf8' : '#f8fafc',
      });
    }
    return out;
  }, []);

  useEffect(() => {
    return () => {
      textures.dispose();
      atmoMat.dispose();
    };
  }, [textures, atmoMat]);

  const progress = clamp(localFrame / Math.max(1, durationFrames - 1), 0, 1);
  const camEase = easeOutQuart(progress);
  const t = localFrame / 30;

  return (
    <>
      <color attach="background" args={['#040814']} />
      <ambientLight intensity={0.28} color="#94a3b8" />
      <directionalLight position={[-6, 3.0, 3.5]} intensity={2.1} color="#fff7ed" />
      <directionalLight position={[5, 2.0, -3]} intensity={1.1} color="#38bdf8" />

      {/* Curved planetary horizon positioned below camera */}
      <group position={[0, -5.6, -1.6]}>
        <mesh rotation={[0, 1.45, 0]}>
          <sphereGeometry args={[5.4, 72, 48]} />
          <meshStandardMaterial
            map={textures.dayMap}
            bumpMap={textures.bumpMap}
            bumpScale={0.07}
            roughness={0.85}
          />
        </mesh>

        {/* Supersonic eastward shearing cloud deck */}
        <mesh rotation={[0, 1.45 + t * 0.24, 0]}>
          <sphereGeometry args={[5.46, 72, 48]} />
          <meshStandardMaterial
            map={textures.cloudMap}
            transparent
            opacity={0.62}
            depthWrite={false}
          />
        </mesh>

        {/* Glowing atmospheric horizon */}
        <mesh material={atmoMat}>
          <sphereGeometry args={[5.76, 64, 48]} />
        </mesh>

        {/* Animated 3D wind vector arrows & supersonic trails sweeping east */}
        {streaks.map((s, idx) => {
          const az = ((s.lonOffset + t * s.speed * 0.22) % (Math.PI * 1.15)) - Math.PI * 0.57;
          const x = Math.sin(az) * Math.cos(s.lat * 0.45) * s.alt;
          const y = Math.cos(az * 0.65) * s.alt * 0.99;
          const z = Math.sin(s.lat - 0.72) * 3.1;
          const tiltZ = -az * 0.75 - Math.PI / 2;
          return (
            <group key={idx} position={[x, y, z]} rotation={[0, 0, tiltZ]}>
              <mesh position={[0, -s.length * 0.5, 0]}>
                <cylinderGeometry args={[0.012, 0.022, s.length * 2.4, 8]} />
                <meshBasicMaterial color={s.color} transparent opacity={0.88} blending={THREE.AdditiveBlending} />
              </mesh>
              <mesh position={[0, s.length * 0.75, 0]}>
                <coneGeometry args={[0.055, 0.2, 8]} />
                <meshBasicMaterial color={s.color} transparent opacity={0.96} blending={THREE.AdditiveBlending} />
              </mesh>
            </group>
          );
        })}

        {/* Pulsing atmospheric Mach shockwave arcs */}
        {[0, 1, 2].map((i) => {
          const waveP = ((progress * 1.8 + i * 0.33) % 1);
          const wx = -3.4 + waveP * 6.8;
          const wy = 5.6 + Math.sin(waveP * Math.PI) * 0.4;
          const scale = 0.8 + waveP * 1.4;
          return (
            <mesh key={i} position={[wx, wy, 0.2]} rotation={[0, Math.PI / 2, 0]} scale={[scale, scale, 1]}>
              <torusGeometry args={[0.75, 0.024, 12, 48]} />
              <meshBasicMaterial
                color="#fb923c"
                transparent
                opacity={(1 - waveP) * 0.55}
                blending={THREE.AdditiveBlending}
              />
            </mesh>
          );
        })}
      </group>

      <CameraRig
        x={-1.1 + camEase * 1.5}
        y={2.05 - camEase * 0.28}
        z={7.2 - camEase * 0.85}
        lx={0.2}
        ly={-0.1}
        lz={-1.6}
      />
    </>
  );
};

export const Scene02WindVectors: React.FC<Props> = ({width, height, localFrame, durationFrames}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{fov: 46, near: 0.1, far: 100, position: [-1.4, 1.65, 5.8]}}
      gl={{antialias: true, preserveDrawingBuffer: true}}
    >
      <SceneContent localFrame={localFrame} durationFrames={durationFrames} />
    </ThreeCanvas>
  );
};
