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
    const rng = mulberry32(707);
    const count = 850;
    const positions = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const r = 18 + rng() * 24;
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
      <pointsMaterial color="#e2e8f0" size={0.075} sizeAttenuation transparent opacity={0.85} />
    </points>
  );
};

const CameraRig: React.FC<{z: number; x: number; y: number}> = ({z, x, y}) => {
  const {camera} = useThree();
  camera.position.set(x, y, z);
  camera.lookAt(0, -0.1, 0);
  camera.updateMatrixWorld();
  return null;
};

const SceneContent: React.FC<{localFrame: number; durationFrames: number}> = ({
  localFrame,
  durationFrames,
}) => {
  const textures = useMemo(() => buildEarthTextures(1024, 512), []);
  const warmAtmo = useMemo(() => makeAtmosphereMaterial('#f97316', 3.4, 0.95), []);
  const iceAtmo = useMemo(() => makeAtmosphereMaterial('#38bdf8', 3.1, 1.1), []);

  useEffect(() => {
    return () => {
      textures.dispose();
      warmAtmo.dispose();
      iceAtmo.dispose();
    };
  }, [textures, warmAtmo, iceAtmo]);

  const progress = clamp(localFrame / Math.max(1, durationFrames - 1), 0, 1);
  const animP = clamp(progress / 0.85, 0, 1);
  const eased = easeInOutCubic(animP);

  return (
    <>
      <color attach="background" args={['#02040a']} />
      <ambientLight intensity={0.42} color="#cbd5e1" />
      <directionalLight position={[-7, 0.8, 4.0]} intensity={2.8} color="#fed7aa" />
      <directionalLight position={[7, -0.5, 4.0]} intensity={2.0} color="#7dd3fc" />
      <Starfield />

      <group position={[0, -0.1, 0]}>
        {/* Split half-scorched (left) / half-frozen (right) Earth aligned along X=0 */}
        <mesh rotation={[0, Math.PI + (eased - 0.5) * 0.08, 0]}>
          <sphereGeometry args={[1.88, 64, 48]} />
          <meshStandardMaterial
            map={textures.terminatorMap}
            bumpMap={textures.bumpMap}
            bumpScale={0.05}
            roughness={0.76}
            metalness={0.08}
          />
        </mesh>

        {/* Subtle glowing twilight terminator ring around the planet seam */}
        <mesh rotation={[0, Math.PI / 2, 0]}>
          <torusGeometry args={[1.95, 0.018, 16, 96]} />
          <meshBasicMaterial color="#fde68a" transparent opacity={0.62} blending={THREE.AdditiveBlending} />
        </mesh>

        {/* Warm + ice dual Fresnel atmosphere */}
        <mesh position={[-0.08, 0, 0]} material={warmAtmo}>
          <sphereGeometry args={[2.06, 48, 36]} />
        </mesh>
        <mesh position={[0.08, 0, 0]} material={iceAtmo}>
          <sphereGeometry args={[2.08, 48, 36]} />
        </mesh>

        {/* 6-month orbital lock arc diagram around the globe */}
        <mesh rotation={[Math.PI * 0.44, 0, 0]}>
          <torusGeometry args={[2.58, 0.015, 12, 96]} />
          <meshBasicMaterial color="#94a3b8" transparent opacity={0.42} />
        </mesh>

        {/* Tiny Sun indicator locked on the scorched day side */}
        <mesh position={[-2.58, 0.12, 0.42]}>
          <sphereGeometry args={[0.16, 20, 16]} />
          <meshBasicMaterial color="#fbbf24" />
        </mesh>
      </group>

      <CameraRig x={0.2 - eased * 0.2} y={0.55 - eased * 0.25} z={12.4 - eased * 1.0} />
    </>
  );
};

export const Scene05DayNightGlobe: React.FC<Props> = ({width, height, localFrame, durationFrames}) => {
  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{fov: 40, near: 0.1, far: 100, position: [0.25, 0.55, 8.2]}}
      gl={{antialias: true, preserveDrawingBuffer: true}}
    >
      <SceneContent localFrame={localFrame} durationFrames={durationFrames} />
    </ThreeCanvas>
  );
};
