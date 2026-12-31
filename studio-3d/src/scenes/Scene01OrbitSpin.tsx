import React, {useEffect, useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {buildEarthTextures, makeAtmosphereMaterial} from '../utils/earthTextures';
import {clamp, easeInOutCubic, mulberry32} from '../utils/rng';

interface Props {
  width: number;
  height: number;
  localFrame: number;
  durationFrames: number;
}

const Starfield: React.FC = () => {
  const geo = useMemo(() => {
    const rng = mulberry32(101);
    const count = 900;
    const positions = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const r = 22 + rng() * 26;
      const theta = rng() * Math.PI * 2;
      const phi = Math.acos(2 * rng() - 1);
      positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.cos(phi);
      positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    return g;
  }, []);

  useEffect(() => () => geo.dispose(), [geo]);

  return (
    <points geometry={geo}>
      <pointsMaterial color="#dbeafe" size={0.09} sizeAttenuation transparent opacity={0.85} />
    </points>
  );
};

const SceneContent: React.FC<{localFrame: number; durationFrames: number}> = ({
  localFrame,
  durationFrames,
}) => {
  const textures = useMemo(() => buildEarthTextures(1024, 512), []);
  const atmoMat = useMemo(() => makeAtmosphereMaterial('#38bdf8', 3.0, 1.35), []);

  useEffect(() => {
    return () => {
      textures.dispose();
      atmoMat.dispose();
    };
  }, [textures, atmoMat]);

  const progress = clamp(localFrame / Math.max(1, durationFrames - 1), 0, 1);
  // Spin fast, then brake violently around p=0.72 -> p=0.84
  const brakeStart = 0.72;
  const brakeEnd = 0.84;
  let earthRotY = progress * Math.PI * 1.15;
  if (progress > brakeStart) {
    const bp = clamp((progress - brakeStart) / (brakeEnd - brakeStart), 0, 1);
    const easedBrake = 1 - Math.pow(1 - bp, 3);
    earthRotY = brakeStart * Math.PI * 1.15 + easedBrake * 0.14;
  }

  // Atmosphere keeps rotating slightly after Earth halts (foreshadowing inertia!)
  const cloudRotY = earthRotY + clamp((progress - brakeStart) * 1.8, 0, 0.55);

  // Expanding braking shockwave ring after brakeStart
  const shockP = clamp((progress - brakeStart) / 0.25, 0, 1);
  const shockScale = 1 + shockP * 0.9;
  const shockOpacity = shockP > 0 ? Math.max(0, (1 - shockP) * 0.85) : 0;

  // Camera pulled back to fit the full Earth + ring inside 9:16 portrait width
  const camEase = easeInOutCubic(progress);
  const shakeEnv = progress >= brakeStart && progress <= brakeEnd + 0.06
    ? Math.sin((progress - brakeStart) * 180) * (1 - clamp((progress - brakeStart) / 0.18, 0, 1)) * 0.12
    : 0;
  const camX = -0.35 + camEase * 0.55 + shakeEnv;
  const camY = 0.85 - camEase * 0.25 + shakeEnv * 0.5;
  const camZ = 12.6 - camEase * 1.5;

  return (
    <>
      <color attach="background" args={['#02050c']} />
      <ambientLight intensity={0.22} color="#64748b" />
      <directionalLight position={[-6, 2.5, 4.5]} intensity={3.2} color="#fff7ed" />
      <directionalLight position={[5, -2, -3]} intensity={0.45} color="#38bdf8" />
      <Starfield />

      <group position={[0, -0.08, 0]} rotation={[0.08, 0, -0.409]}>
        {/* Planet Earth */}
        <mesh rotation={[0, earthRotY, 0]}>
          <sphereGeometry args={[1.85, 64, 48]} />
          <meshStandardMaterial
            map={textures.dayMap}
            bumpMap={textures.bumpMap}
            bumpScale={0.055}
            roughness={0.78}
            metalness={0.08}
          />
        </mesh>

        {/* Cloud layer — keeps drifting past Earth brake */}
        <mesh rotation={[0, cloudRotY, 0]}>
          <sphereGeometry args={[1.885, 64, 48]} />
          <meshStandardMaterial
            map={textures.cloudMap}
            transparent
            opacity={0.72}
            depthWrite={false}
            roughness={0.9}
          />
        </mesh>

        {/* Fresnel cyan atmospheric rim */}
        <mesh material={atmoMat}>
          <sphereGeometry args={[2.06, 64, 48]} />
        </mesh>

        {/* Rotation axis indicator */}
        <mesh>
          <cylinderGeometry args={[0.012, 0.012, 5.1, 12]} />
          <meshBasicMaterial color="#38bdf8" transparent opacity={0.45} />
        </mesh>

        {/* Equatorial velocity ring */}
        <mesh rotation={[Math.PI / 2, 0, earthRotY]}>
          <torusGeometry args={[2.32, 0.018, 12, 96]} />
          <meshBasicMaterial color={progress >= brakeStart ? '#f97316' : '#38bdf8'} transparent opacity={0.65} />
        </mesh>

        {/* Expanding braking shockwave ring */}
        {shockOpacity > 0.01 && (
          <mesh rotation={[Math.PI / 2, 0, 0]} scale={[shockScale, shockScale, 1]}>
            <torusGeometry args={[1.95, 0.055, 16, 96]} />
            <meshBasicMaterial color="#fb923c" transparent opacity={shockOpacity} blending={THREE.AdditiveBlending} />
          </mesh>
        )}
      </group>

      <PerspectiveCameraSync x={camX} y={camY} z={camZ} lookY={-0.08} />
    </>
  );
};

const PerspectiveCameraSync: React.FC<{x: number; y: number; z: number; lookY?: number}> = ({
  x,
  y,
  z,
  lookY = 0,
}) => {
  const {camera} = useThree();
  camera.position.set(x, y, z);
  camera.lookAt(0, lookY, 0);
  camera.updateMatrixWorld();
  return null;
};

export const Scene01OrbitSpin: React.FC<Props> = ({width, height, localFrame, durationFrames}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{fov: 40, near: 0.1, far: 100, position: [-0.35, 0.65, 8.4]}}
      gl={{antialias: true, preserveDrawingBuffer: true}}
    >
      <SceneContent localFrame={localFrame} durationFrames={durationFrames} />
    </ThreeCanvas>
  );
};
