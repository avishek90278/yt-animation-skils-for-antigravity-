import React, {useEffect, useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {clamp, easeOutCubic, mulberry32} from '../utils/rng';

interface Props {
  width: number;
  height: number;
  localFrame: number;
  durationFrames: number;
}

interface Tower {
  x: number;
  z: number;
  w: number;
  d: number;
  h: number;
  color: string;
}

interface DustPuff {
  xOffset: number;
  y: number;
  z: number;
  scale: number;
  speed: number;
}

interface DebrisShard {
  xOffset: number;
  y: number;
  z: number;
  speed: number;
  spin: number;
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
  const progress = clamp(localFrame / Math.max(1, durationFrames - 1), 0, 1);
  const t = localFrame / 30;

  const towers = useMemo<Tower[]>(() => {
    const rng = mulberry32(404);
    const list: Tower[] = [];
    for (let gx = -5; gx <= 5; gx++) {
      for (let gz = -4; gz <= 2; gz++) {
        if (rng() < 0.24) continue;
        const distCenter = Math.hypot(gx * 0.65, gz + 1);
        const h = Math.max(0.9, (4.8 - distCenter * 0.55) * (0.55 + rng() * 0.7));
        list.push({
          x: gx * 0.92 + (rng() - 0.5) * 0.22,
          z: gz * 1.12 + (rng() - 0.5) * 0.22,
          w: 0.42 + rng() * 0.28,
          d: 0.42 + rng() * 0.28,
          h,
          color: rng() > 0.45 ? '#334155' : '#1e293b',
        });
      }
    }
    return list;
  }, []);

  const dustPuffs = useMemo<DustPuff[]>(() => {
    const rng = mulberry32(505);
    return Array.from({length: 72}, () => ({
      xOffset: rng() * 3.8,
      y: 0.35 + rng() * 4.9,
      z: (rng() - 0.5) * 8.2,
      scale: 0.75 + rng() * 1.45,
      speed: 0.8 + rng() * 0.65,
    }));
  }, []);

  const debris = useMemo<DebrisShard[]>(() => {
    const rng = mulberry32(606);
    return Array.from({length: 140}, () => ({
      xOffset: rng() * 6.5,
      y: 0.4 + rng() * 4.8,
      z: (rng() - 0.5) * 7.0,
      speed: 1.3 + rng() * 1.1,
      spin: (rng() - 0.5) * 6,
    }));
  }, []);

  const debrisGeo = useMemo(() => new THREE.BoxGeometry(0.14, 0.06, 0.1), []);
  useEffect(() => () => debrisGeo.dispose(), [debrisGeo]);

  // Advancing dust-wall front sweeping left-to-right across the skyline
  const wallFrontX = -5.6 + progress * 8.2;
  const camEase = easeOutCubic(progress);

  return (
    <>
      <color attach="background" args={['#1c1610']} />
      <fog attach="fog" args={['#5c4024', 9, 26]} />
      <ambientLight intensity={0.62} color="#fde68a" />
      <directionalLight position={[-9, 8, 5]} intensity={3.2} color="#fed7aa" />
      <directionalLight position={[8, 6, 6]} intensity={1.35} color="#93c5fd" />

      {/* Ground plane */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
        <planeGeometry args={[32, 32]} />
        <meshStandardMaterial color="#18181b" roughness={0.92} />
      </mesh>

      {/* Procedural skyline towers leaning under wind load as wall passes */}
      {towers.map((tw, idx) => {
        const hit = clamp((wallFrontX - tw.x + 0.8) / 2.6, 0, 1);
        const swayZ = -hit * (0.04 + (tw.h / 12) * 0.12) * (1 + 0.18 * Math.sin(t * 9 + idx));
        return (
          <group key={idx} position={[tw.x, 0, tw.z]} rotation={[0, 0, swayZ]}>
            <mesh position={[0, tw.h / 2, 0]}>
              <boxGeometry args={[tw.w, tw.h, tw.d]} />
              <meshStandardMaterial color={tw.color === '#334155' ? '#475569' : '#334155'} roughness={0.32} metalness={0.62} />
            </mesh>
            {/* Glowing window floors */}
            {[0.28, 0.48, 0.68, 0.84].map((fh, wi) => (
              <mesh key={wi} position={[0, tw.h * fh, tw.d * 0.506]}>
                <planeGeometry args={[tw.w * 0.78, tw.h * 0.08]} />
                <meshBasicMaterial color={wi % 2 === 0 ? '#fde68a' : '#bae6fd'} transparent opacity={0.48} />
              </mesh>
            ))}
          </group>
        );
      })}

      {/* Advancing towering dust & wind-shear wall */}
      {dustPuffs.map((p, idx) => {
        const x = wallFrontX - p.xOffset * p.speed;
        const y = p.y + Math.sin(t * 1.4 + idx) * 0.18;
        return (
          <mesh key={idx} position={[x, y, p.z - 0.8]} scale={[p.scale * 1.25, p.scale, p.scale]}>
            <dodecahedronGeometry args={[0.85, 1]} />
            <meshStandardMaterial
              color={idx % 2 === 0 ? '#b45309' : '#92400e'}
              roughness={1}
              transparent
              opacity={0.28}
              depthWrite={false}
            />
          </mesh>
        );
      })}

      {/* Flying wind-shear debris shards */}
      {debris.map((d, idx) => {
        const x = wallFrontX + 2.2 - ((d.xOffset + t * d.speed * 2.2) % 8.5);
        return (
          <mesh
            key={idx}
            geometry={debrisGeo}
            position={[x, d.y, d.z]}
            rotation={[t * d.spin, t * d.spin * 0.7, 0]}
          >
            <meshStandardMaterial color="#fef3c7" roughness={0.5} />
          </mesh>
        );
      })}

      <CameraRig
        x={1.2 - camEase * 1.4}
        y={3.6 + camEase * 1.2}
        z={9.8 + camEase * 2.0}
        lx={-0.3}
        ly={1.7}
        lz={-1.0}
      />
    </>
  );
};

export const Scene04MegacityImpact: React.FC<Props> = ({width, height, localFrame, durationFrames}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{fov: 45, near: 0.1, far: 100, position: [0.9, 2.4, 7.2]}}
      gl={{antialias: true, preserveDrawingBuffer: true}}
    >
      <SceneContent localFrame={localFrame} durationFrames={durationFrames} />
    </ThreeCanvas>
  );
};
