// Atelier helpers for scenes: seeded randomness, noise, palettes, canvas setup.
// Import with: import { rng, noise2, fbm, palettes, canvas2d } from "/_atelier/atelier.js";

// Seeded random numbers (mulberry32). Same seed, same image. Never use Math.random() in a scene.
export function rng(seed = 1) {
  let a = seed >>> 0 || 1;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  next.range = (lo, hi) => lo + (hi - lo) * next();
  next.int = (lo, hi) => Math.floor(lo + (hi - lo + 1) * next());
  next.pick = (arr) => arr[Math.floor(next() * arr.length)];
  next.chance = (p) => next() < p;
  next.gauss = () => Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next());
  next.shuffle = (arr) => {
    const a2 = arr.slice();
    for (let i = a2.length - 1; i > 0; i--) {
      const j = Math.floor(next() * (i + 1));
      [a2[i], a2[j]] = [a2[j], a2[i]];
    }
    return a2;
  };
  return next;
}

// Seeded 2D value noise in [-1, 1], smooth, tileable-free. noise2(x, y, seed)
function hash(x, y, seed) {
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed, 2147483647);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
export function noise2(x, y, seed = 1) {
  const xi = Math.floor(x), yi = Math.floor(y);
  const xf = x - xi, yf = y - yi;
  const u = fade(xf), v = fade(yf);
  const a = hash(xi, yi, seed), b = hash(xi + 1, yi, seed);
  const c = hash(xi, yi + 1, seed), d = hash(xi + 1, yi + 1, seed);
  return (a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v) * 2 - 1;
}

// Fractal noise: several octaves of noise2. Good for clouds, terrain, paper grain, marble.
export function fbm(x, y, seed = 1, octaves = 5, lacunarity = 2, gain = 0.5) {
  let sum = 0, amp = 0.5, freq = 1, norm = 0;
  for (let i = 0; i < octaves; i++) {
    sum += amp * noise2(x * freq, y * freq, seed + i * 101);
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return sum / norm;
}

// Curated palettes: [background, ...accents]. Pick one per image and stick to it.
export const palettes = {
  midnight: ["#0b1020", "#f5c76b", "#ff6b6b", "#4ecdc4", "#e8e8f0"],
  sunset: ["#2d1b3d", "#ff7b54", "#ffb26b", "#ffd56b", "#939b62"],
  nordic: ["#eceff4", "#2e3440", "#5e81ac", "#88c0d0", "#bf616a"],
  pastel: ["#fdf6ec", "#f7a8b8", "#a8d8ea", "#cbaacb", "#ffd3b6"],
  forest: ["#1b2d1f", "#7fb069", "#e6aa68", "#ca3c25", "#f4f1de"],
  neon: ["#0d0221", "#ff2a6d", "#05d9e8", "#d1f7ff", "#f9c80e"],
  mono: ["#111111", "#f2f2f2", "#888888", "#444444", "#cccccc"],
  paper: ["#f4ecd8", "#2b2b2b", "#c0392b", "#2c5f8a", "#d4a017"],
  ocean: ["#03256c", "#2541b2", "#1768ac", "#06bee1", "#ffffff"],
  candy: ["#fff0f5", "#ff4f81", "#6c5ce7", "#00b894", "#fdcb6e"],
  earth: ["#f1e3d3", "#8b5e3c", "#d08c60", "#5b7553", "#2f2f2f"],
  blueprint: ["#0f3d6e", "#e8f1ff", "#8fb8ff", "#ffffff", "#5c8fd6"],
};

// Sets up a 2D canvas filling the viewport at device-pixel resolution.
// Draw in CSS pixels (0..w, 0..h); the scale is applied for you.
export function canvas2d(w, h, { id = "c", alpha = true } = {}) {
  let c = document.getElementById(id);
  if (!c) {
    c = document.createElement("canvas");
    c.id = id;
    document.body.appendChild(c);
  }
  const dpr = window.devicePixelRatio || 1;
  c.width = Math.round(w * dpr);
  c.height = Math.round(h * dpr);
  c.style.width = w + "px";
  c.style.height = h + "px";
  const ctx = c.getContext("2d", { alpha });
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

// Hex "#rrggbb" -> [r, g, b] in 0..255.
export function hex(c) {
  const n = parseInt(c.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

// Mix two hex colours, t in 0..1. Returns "rgb(...)".
export function mix(a, b, t) {
  const A = hex(a), B = hex(b);
  return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(",")})`;
}

// ---- three.js route: all text is drawn by WebGL, never an HTML overlay ----

// Screen-space text over a three.js image. Draw with canvas 2D in CSS pixels (0..w, 0..h);
// call .render(renderer) after the main render (or composer.render()). Not touched by AO, DOF or bloom.
//   const ui = overlay(THREE, w, h, (ctx) => { ctx.font = "800 90px Montserrat, sans-serif"; ctx.fillText("Studio", 80, h - 80); });
//   renderer.render(scene, camera); ui.render(renderer);
export function overlay(THREE, w, h, draw) {
  const dpr = window.devicePixelRatio || 1;
  const c = document.createElement("canvas");
  c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene(), camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false, toneMapped: false })));
  return {
    render(renderer) {
      const auto = renderer.autoClear;
      renderer.autoClear = false;
      renderer.setRenderTarget(null);
      renderer.clearDepth();
      renderer.render(scene, camera);
      renderer.autoClear = auto;
    },
  };
}

// A lit text label that lives in the world (titles on a wall, callouts on a part). height in world units.
export function textPlane(THREE, text, { height = 0.4, color = "#ffffff", weight = 800, font: fam, lit = true } = {}) {
  const px = 160, c = document.createElement("canvas"), ctx = c.getContext("2d");
  const f = `${weight} ${px}px ${fam || "Montserrat, 'Helvetica Neue', Arial, sans-serif"}`;
  ctx.font = f;
  const w = Math.ceil(ctx.measureText(text).width + px * 0.4);
  c.width = w; c.height = Math.ceil(px * 1.4);
  ctx.font = f; ctx.fillStyle = color; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText(text, w / 2, c.height / 2);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const M = lit ? THREE.MeshStandardMaterial : THREE.MeshBasicMaterial;
  return new THREE.Mesh(new THREE.PlaneGeometry(height * (w / c.height), height),
    new M({ map: tex, transparent: true, roughness: 0.6, side: THREE.DoubleSide }));
}

export const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
