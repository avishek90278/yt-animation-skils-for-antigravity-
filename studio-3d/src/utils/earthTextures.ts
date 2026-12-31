import * as THREE from 'three';
import {clamp, fbm3D} from './rng';

export interface EarthTextureSet {
  dayMap: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
  cloudMap: THREE.CanvasTexture;
  terminatorMap: THREE.CanvasTexture;
  dispose: () => void;
}

function makeCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    throw new Error('Could not initialize 2D canvas context for procedural Earth textures.');
  }
  return [canvas, ctx];
}

function finalizeTexture(canvas: HTMLCanvasElement, isColor = true): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  if (isColor) {
    tex.colorSpace = THREE.SRGBColorSpace;
  }
  tex.needsUpdate = true;
  return tex;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function mix(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/**
 * Generates seamless equirectangular procedural Earth textures on the unit sphere.
 * Works completely offline on Kaggle / headless Linux Chrome with zero external assets.
 */
export function buildEarthTextures(width = 1024, height = 512): EarthTextureSet {
  const [dayC, dayCtx] = makeCanvas(width, height);
  const [bumpC, bumpCtx] = makeCanvas(width, height);
  const [cloudC, cloudCtx] = makeCanvas(width, height);
  const [termC, termCtx] = makeCanvas(width, height);

  const dayImg = dayCtx.createImageData(width, height);
  const bumpImg = bumpCtx.createImageData(width, height);
  const cloudImg = cloudCtx.createImageData(width, height);
  const termImg = termCtx.createImageData(width, height);

  for (let y = 0; y < height; y++) {
    const v = (y + 0.5) / height;
    const lat = (0.5 - v) * Math.PI;
    const cosLat = Math.cos(lat);
    const sinLat = Math.sin(lat);
    const absLat = Math.abs(sinLat);

    for (let x = 0; x < width; x++) {
      const u = (x + 0.5) / width;
      const lon = u * Math.PI * 2;
      const sx = cosLat * Math.cos(lon);
      const sy = sinLat;
      const sz = cosLat * Math.sin(lon);

      const elev = fbm3D(sx * 2.1, sy * 2.1, sz * 2.1, 5, 17);
      const detail = fbm3D(sx * 7.2, sy * 7.2, sz * 7.2, 4, 99);
      const h = elev * 0.78 + detail * 0.22;

      const idx = (y * width + x) * 4;
      const seaLevel = 0.505;
      const landMask = smoothstep(seaLevel - 0.018, seaLevel + 0.018, h);
      const iceMask = smoothstep(0.76, 0.90, absLat + (detail - 0.5) * 0.16);

      // Ocean gradient (deep abyss -> turquoise coastal shelf)
      const depth = clamp((seaLevel - h) / 0.24, 0, 1);
      const ocR = mix(24, 4, depth);
      const ocG = mix(118, 26, depth);
      const ocB = mix(186, 74, depth);

      // Land gradient (lush green -> desert ochre -> alpine rock)
      const landH = clamp((h - seaLevel) / 0.30, 0, 1);
      const arid = smoothstep(0.45, 0.76, fbm3D(sx * 3.0 + 4.1, sy * 3.0, sz * 3.0 - 2.2, 3, 55) + (0.32 - absLat));
      const mtn = smoothstep(0.55, 0.85, landH);
      let lR = mix(28 + detail * 16, 178 + detail * 24, arid);
      let lG = mix(94 + detail * 24, 146 + detail * 20, arid);
      let lB = mix(46 + detail * 14, 92 + detail * 16, arid);
      lR = mix(lR, 195, mtn);
      lG = mix(lG, 192, mtn);
      lB = mix(lB, 188, mtn);

      let r = mix(ocR, lR, landMask);
      let g = mix(ocG, lG, landMask);
      let b = mix(ocB, lB, landMask);
      r = mix(r, 226, iceMask);
      g = mix(g, 236, iceMask);
      b = mix(b, 248, iceMask);

      const bumpVal = Math.round(mix(16, 95 + landH * 155, landMask));

      dayImg.data[idx] = Math.round(clamp(r, 0, 255));
      dayImg.data[idx + 1] = Math.round(clamp(g, 0, 255));
      dayImg.data[idx + 2] = Math.round(clamp(b, 0, 255));
      dayImg.data[idx + 3] = 255;

      bumpImg.data[idx] = bumpVal;
      bumpImg.data[idx + 1] = bumpVal;
      bumpImg.data[idx + 2] = bumpVal;
      bumpImg.data[idx + 3] = 255;

      // Swirling cloud band layer
      const swirlLon = lon + Math.sin(lat * 4.2) * 0.35;
      const cx = cosLat * Math.cos(swirlLon);
      const cz = cosLat * Math.sin(swirlLon);
      const cn = fbm3D(cx * 3.6, sy * 4.5, cz * 3.6, 4, 211);
      const cAlpha = smoothstep(0.51, 0.78, cn);
      cloudImg.data[idx] = 242;
      cloudImg.data[idx + 1] = 247;
      cloudImg.data[idx + 2] = 255;
      cloudImg.data[idx + 3] = Math.round(cAlpha * 210);

      // Scene 5 terminator planet texture: scorched orange (sx < 0, LEFT) vs frozen sapphire (sx > 0, RIGHT)
      const splitBlend = smoothstep(-0.07, 0.07, sx);
      const crack = smoothstep(0.45, 0.75, fbm3D(sx * 9.5, sy * 9.5, sz * 9.5, 4, 77));
      const scorchedR = mix(178, 245, detail) - crack * 55;
      const scorchedG = mix(72, 148, detail) - crack * 38;
      const scorchedB = mix(18, 48, detail);

      const frozenR = mix(18, 128, landMask * 0.55 + detail * 0.45);
      const frozenG = mix(64, 188, landMask * 0.5 + detail * 0.5);
      const frozenB = mix(132, 245, landMask * 0.4 + detail * 0.6);

      const seamGlow = Math.exp(-Math.pow(sx / 0.05, 2));
      termImg.data[idx] = Math.round(clamp(mix(scorchedR, frozenR, splitBlend) + seamGlow * 95, 0, 255));
      termImg.data[idx + 1] = Math.round(clamp(mix(scorchedG, frozenG, splitBlend) + seamGlow * 78, 0, 255));
      termImg.data[idx + 2] = Math.round(clamp(mix(scorchedB, frozenB, splitBlend) + seamGlow * 55, 0, 255));
      termImg.data[idx + 3] = 255;
    }
  }

  dayCtx.putImageData(dayImg, 0, 0);
  bumpCtx.putImageData(bumpImg, 0, 0);
  cloudCtx.putImageData(cloudImg, 0, 0);
  termCtx.putImageData(termImg, 0, 0);

  const dayMap = finalizeTexture(dayC, true);
  const bumpMap = finalizeTexture(bumpC, false);
  const cloudMap = finalizeTexture(cloudC, true);
  const terminatorMap = finalizeTexture(termC, true);

  return {
    dayMap,
    bumpMap,
    cloudMap,
    terminatorMap,
    dispose: () => {
      dayMap.dispose();
      bumpMap.dispose();
      cloudMap.dispose();
      terminatorMap.dispose();
    },
  };
}

/** Shared Fresnel atmospheric rim glow ShaderMaterial. */
export function makeAtmosphereMaterial(colorHex: string, power = 3.2, intensity = 1.15): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.BackSide,
    uniforms: {
      uColor: {value: new THREE.Color(colorHex)},
      uPower: {value: power},
      uIntensity: {value: intensity},
    },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vViewDir;
      void main() {
        vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
        vNormal = normalize(normalMatrix * normal);
        vViewDir = normalize(-mvPos.xyz);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uPower;
      uniform float uIntensity;
      varying vec3 vNormal;
      varying vec3 vViewDir;
      void main() {
        float rim = pow(clamp(0.72 - dot(vNormal, -vViewDir), 0.0, 1.0), uPower) * uIntensity;
        gl_FragColor = vec4(uColor * rim, rim);
      }
    `,
  });
}
