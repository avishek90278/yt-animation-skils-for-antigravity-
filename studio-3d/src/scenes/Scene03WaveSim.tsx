import React, {useEffect, useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {clamp, easeInOutCubic, mulberry32} from '../utils/rng';

interface Props {
  width: number;
  height: number;
  localFrame: number;
  durationFrames: number;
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
  const segX = 72;
  const segZ = 72;

  const {geo, baseX, baseZ} = useMemo(() => {
    const g = new THREE.PlaneGeometry(18, 22, segX, segZ);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position as THREE.BufferAttribute;
    const bx = new Float32Array(pos.count);
    const bz = new Float32Array(pos.count);
    const colors = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      bx[i] = pos.getX(i);
      bz[i] = pos.getZ(i);
    }
    g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return {geo: g, baseX: bx, baseZ: bz};
  }, []);

  // Deterministic airborne sea-spray particles swept from crest
  const sprayData = useMemo(() => {
    const rng = mulberry32(303);
    return Array.from({length: 220}, () => ({
      x: (rng() - 0.5) * 14,
      yOff: rng() * 1.4,
      zOff: (rng() - 0.5) * 2.2,
      phase: rng(),
    }));
  }, []);

  useEffect(() => () => geo.dispose(), [geo]);

  // Update Gerstner wave mesh + advancing mega-tsunami wall crest deterministically
  const waveCenterZ = -7.5 + progress * 10.5;
  const waveAmp = 1.65 + easeInOutCubic(progress) * 1.85;
  const pos = geo.attributes.position as THREE.BufferAttribute;
  const col = geo.attributes.color as THREE.BufferAttribute;

  for (let i = 0; i < pos.count; i++) {
    const x0 = baseX[i];
    const z0 = baseZ[i];

    // 3 layered Gerstner swell components
    const w1 = Math.sin(z0 * 0.72 - t * 2.6 + x0 * 0.14) * 0.34;
    const w2 = Math.sin(x0 * 0.55 - t * 1.9 - z0 * 0.25) * 0.22;
    const w3 = Math.cos((x0 + z0) * 1.25 - t * 3.8) * 0.11;

    // Towering mega-tsunami Gaussian-steepened wall crest with slight curling forward lean
    const dz = z0 - waveCenterZ;
    const wall = Math.exp(-(dz * dz) / 4.8) * waveAmp * (1 + 0.12 * Math.sin(x0 * 0.65 + t * 1.2));
    const curlLean = Math.exp(-(dz * dz) / 2.2) * (wall * 0.28);

    const y = w1 + w2 + w3 + wall;
    const z = z0 + curlLean;
    pos.setXYZ(i, x0, y, z);

    // Depth-to-foam vertex color ramp
    const hNorm = clamp((y + 0.45) / (waveAmp + 0.45), 0, 1);
    const foam = clamp((hNorm - 0.68) / 0.32, 0, 1);
    const r = 0.04 + hNorm * 0.12 + foam * 0.78;
    const g = 0.16 + hNorm * 0.38 + foam * 0.42;
    const b = 0.26 + hNorm * 0.42 + foam * 0.28;
    col.setXYZ(i, r, g, b);
  }
  pos.needsUpdate = true;
  col.needsUpdate = true;
  geo.computeVertexNormals();

  const sprayTex = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext('2d')!;
    const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
    grad.addColorStop(0, 'rgba(240, 249, 255, 0.95)');
    grad.addColorStop(0.45, 'rgba(186, 230, 253, 0.45)');
    grad.addColorStop(1, 'rgba(186, 230, 253, 0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 64, 64);
    const tex = new THREE.CanvasTexture(c);
    tex.needsUpdate = true;
    return tex;
  }, []);
  useEffect(() => () => sprayTex.dispose(), [sprayTex]);

  const sprayGeo = useMemo(() => new THREE.BufferGeometry(), []);
  useEffect(() => () => sprayGeo.dispose(), [sprayGeo]);
  const sprayPos = new Float32Array(sprayData.length * 3);
  for (let i = 0; i < sprayData.length; i++) {
    const s = sprayData[i];
    const p = (s.phase + t * 0.65) % 1;
    sprayPos[i * 3] = s.x;
    sprayPos[i * 3 + 1] = waveAmp + s.yOff + Math.sin(p * Math.PI) * 1.1;
    sprayPos[i * 3 + 2] = waveCenterZ + s.zOff + p * 2.6;
  }
  sprayGeo.setAttribute('position', new THREE.BufferAttribute(sprayPos, 3));

  const camEase = easeInOutCubic(progress);

  return (
    <>
      <color attach="background" args={['#07111e']} />
      <fog attach="fog" args={['#0c1a2c', 6, 23]} />
      <ambientLight intensity={0.45} color="#64748b" />
      <directionalLight position={[-4, 9, -6]} intensity={2.4} color="#cbd5e1" />
      <directionalLight position={[5, 4, 8]} intensity={1.1} color="#38bdf8" />

      {/* Live Gerstner + tsunami wall mesh */}
      <mesh geometry={geo}>
        <meshStandardMaterial vertexColors roughness={0.28} metalness={0.18} />
      </mesh>

      {/* Soft circular airborne sea-spray mist ahead of curling crest */}
      <points geometry={sprayGeo}>
        <pointsMaterial
          map={sprayTex}
          color="#e0f2fe"
          size={0.55}
          sizeAttenuation
          transparent
          opacity={0.78}
          depthWrite={false}
        />
      </points>

      {/* Dark rocky coastline shelf silhouette in foreground */}
      <mesh position={[0, -0.35, 7.6]}>
        <boxGeometry args={[20, 1.4, 3.2]} />
        <meshStandardMaterial color="#0f172a" roughness={0.95} />
      </mesh>
      <mesh position={[-3.2, 0.55, 7.9]} rotation={[0.1, 0.25, -0.08]}>
        <boxGeometry args={[5.5, 1.3, 2.2]} />
        <meshStandardMaterial color="#1e293b" roughness={0.95} />
      </mesh>

      {/* Stormy horizon glow band */}
      <mesh position={[0, 4.5, -14]}>
        <planeGeometry args={[32, 9]} />
        <meshBasicMaterial color="#1e3a5f" transparent opacity={0.45} />
      </mesh>

      <CameraRig
        x={0.5 - camEase * 0.9}
        y={4.2 - camEase * 1.15}
        z={9.8 - camEase * 1.5}
        lx={0}
        ly={1.35}
        lz={waveCenterZ + 0.8}
      />
    </>
  );
};

export const Scene03WaveSim: React.FC<Props> = ({width, height, localFrame, durationFrames}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{fov: 48, near: 0.1, far: 100, position: [0.5, 4.2, 9.8]}}
      gl={{antialias: true, preserveDrawingBuffer: true}}
    >
      <SceneContent localFrame={localFrame} durationFrames={durationFrames} />
    </ThreeCanvas>
  );
};
