# Writing Atelier scenes

A scene is one HTML file. Atelier serves its folder on a local server, opens it in headless Chrome at the exact output size, calls `window.atelier.render(params)`, waits for the returned promise, fonts and images, then takes a screenshot. Each image loads the page fresh.

## The contract

```html
<!doctype html>
<html><head><meta charset="utf-8">
<style>html, body { margin: 0; overflow: hidden; } canvas, svg { display: block; }</style>
</head><body>
<script type="module">
import { rng, palettes, canvas2d } from "/_atelier/atelier.js";
window.atelier = {
  render({ w, h, seed, t, scale }) {
    // draw here; may be async
  },
};
</script></body></html>
```

| Param | Meaning |
|---|---|
| `w`, `h` | The viewport in CSS pixels, which is the requested size. Lay everything out from these. |
| `seed` | An integer. Feed it to `rng(seed)`. Same seed, same image. |
| `t` | Time in seconds, from `--at`. 0 by default. Use it for animated scenes and staged poses. |
| `scale` | Pixel density from `--scale`. Chrome applies it for you: you only need it for manual canvas sizing, and `canvas2d()` already handles that. |

Rules:

- Always `margin: 0; overflow: hidden` on `html, body`. Default margins push content off the edge.
- Size from `w` and `h`. A useful unit is `const u = Math.min(w, h) / 100`.
- No `Math.random()`, `Date.now()`, `performance.now()`, `setTimeout` loops or CSS animations running on their own. Everything must be a pure function of the params.
- Load nothing from the internet. Local files go next to the scene. Fonts: use system font stacks, or put a `.woff2` next to the scene and use `@font-face`.
- Uncaught errors and `console.error` calls show up as problems. Keep the console clean.

## Helpers: `/_atelier/atelier.js`

```js
import { rng, noise2, fbm, palettes, canvas2d, hex, mix, clamp, lerp, smoothstep, overlay, textPlane } from "/_atelier/atelier.js";
```

- `rng(seed)` gives `r()` in [0,1), plus `r.range(lo, hi)`, `r.int(lo, hi)`, `r.pick(arr)`, `r.chance(p)`, `r.gauss()` and `r.shuffle(arr)`.
- `noise2(x, y, seed)` is smooth value noise in [-1, 1]. `fbm(x, y, seed, octaves, lacunarity, gain)` is layered noise for terrain, clouds, marble and grain.
- `palettes` holds `midnight`, `sunset`, `nordic`, `pastel`, `forest`, `neon`, `mono`, `paper`, `ocean`, `candy`, `earth` and `blueprint`. Each is `[background, ...accents]`. Pick one and stick to it.
- `canvas2d(w, h, { alpha })` creates or resizes a crisp canvas for the current pixel density and returns the 2D context.
- three.js route only: `overlay(THREE, w, h, (ctx, w, h) => {...})` draws screen text with canvas 2D and returns `{render(renderer)}`; call it after `renderer.render` or `composer.render()` so AO, DOF and bloom never touch the text. `textPlane(THREE, text, {height, color, weight, font, lit})` is a text label mesh placed in the world.
- `hex("#rrggbb")` returns `[r, g, b]`. `mix(a, b, t)` blends two hex colours. `clamp`, `lerp` and `smoothstep` are the usual maths.

## three.js

Use r187, bundled. Add the import map, then import the core and any add-ons:

```html
<script type="importmap">
{ "imports": { "three": "/_atelier/three/three.module.js", "three/addons/": "/_atelier/three/addons/" } }
</script>
<script type="module">
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
</script>
```

Bundled add-ons (`three/addons/...`): `environments/RoomEnvironment`, `geometries/` (RoundedBox, Convex, Decal, Parametric), `postprocessing/` (EffectComposer, RenderPass, OutputPass, UnrealBloomPass, BokehPass, SSAOPass, GTAOPass, SMAAPass, FXAAPass, OutlinePass, FilmPass, HalftonePass, RenderPixelatedPass), `loaders/` (GLTF, OBJ, SVG, HDR, RGBE), plus `lines/`, `math/`, `modifiers/`, `objects/`, `shaders/` and `utils/`. There is no TextGeometry. Text in a three.js image is WebGL: `overlay()` for titles on screen, `textPlane()` for labels in the world. Never lay HTML over the canvas (the `three` route rejects visible HTML text).

### Renderer setup that looks good

```js
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(window.devicePixelRatio);
renderer.setSize(w, h);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
```

- **`preserveDrawingBuffer: true` is required**, or the screenshot can come back blank.
- `scene.environment` with RoomEnvironment gives soft studio reflections for free. Metals and glossy plastics look flat without it.
- For a transparent background, leave `scene.background` unset and render with `--transparent`.
- Fit the camera to the aspect: `camera.aspect = w / h`. For portrait images, pull the camera back so the subject still fits.

### Lighting recipes

- **Studio product:** an environment map, plus one warm `DirectionalLight` key light at the upper left with `castShadow` and `shadow.radius` 4-8, a ground plane with `ShadowMaterial({ opacity: 0.15-0.25 })`, and a light grey or tinted background.
- **Golden hour:** a low orange-pink key light, a `HemisphereLight` with a blue sky and a brown ground, long shadows, and fog the colour of the sky.
- **Moody night:** a dark blue ambient, one `PointLight` or `SpotLight` as a light source, and emissive materials for windows and lamps, with `UnrealBloomPass` for glow.
- **Clay render:** every material `MeshStandardMaterial({ color: "#e8e2d9", roughness: 0.9 })`, an environment map plus a soft key light, and SSAO or GTAO for contact shadows.

Shadow camera: size it to the subject (`shadow.camera.left/right/top/bottom`) and use `shadow.mapSize.set(2048, 2048)`. Shadows from a huge default frustum look blurry or vanish.

### Post-processing

```js
const composer = new EffectComposer(renderer);
composer.setPixelRatio(window.devicePixelRatio);
composer.setSize(w, h);
composer.addPass(new RenderPass(scene, camera));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(w, h), 0.6, 0.4, 0.85));
composer.addPass(new OutputPass());
composer.render();
```

End with `OutputPass` so tone mapping and colour space are applied. Bloom without HDR-bright emissives does nothing: push `emissiveIntensity` above 1.

### Animated scenes

Pose everything from `t`: `mesh.rotation.y = t * 0.8`. Don't use the clock. `--at 0,1,2` renders the same scene at three moments, which works for staged shots or sprite frames.

## Style recipes

| Style | How |
|---|---|
| Flat illustration | SVG, 3-5 colours from one palette, no outlines, simple geometric shapes, large negative space |
| Gradient / glassy | HTML/CSS, layered `radial-gradient` blobs, `backdrop-filter: blur()` panels, soft shadows |
| Isometric | three.js `OrthographicCamera` at the (1,1,1) diagonal, low-poly boxes, `MeshLambertMaterial`, one directional light (the `isometric` template) |
| 3D studio | The `three` template, rounded geometry, an environment map and a soft key light, with a shadow catcher on the floor |
| Line art / blueprint | SVG, `stroke` only, 1-2 stroke widths, `palettes.blueprint`, a grid in the background |
| Paper cut | Stacked SVG or canvas layers, each a slightly darker shade, with a soft `drop-shadow` filter per layer |
| Pixel art | Draw at low resolution (e.g. 64x36) on a canvas, then scale up with `imageSmoothingEnabled = false` and `image-rendering: pixelated` |
| Generative / noise | Canvas 2D, `fbm` fields, thousands of strokes following the noise flow, low-alpha layering |
| Risograph / print | 2-3 spot colours, `mix-blend-mode: multiply`, slight misregistration offsets, grain from `rng` |
| Neon / synthwave | A dark background, `palettes.neon`, `shadow-blur` glow on canvas or bloom in three.js, a perspective grid |
| Watercolour | Canvas, many low-alpha (0.02-0.05) deformed blobs from `fbm`, paper grain, slightly uneven edges |

## Text

- Copy the user's exact words. Check spelling in the rendered image.
- For thumbnails: 2-5 words, a heavy weight, sized to about 10-14% of the height, high contrast, with a dark outline or shadow over busy backgrounds.
- Montserrat is installed here and is the house sans; fall back to system stacks, which render anywhere: `"Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif`. For serifs: `Georgia, "Times New Roman", serif`.
- The cut-off check only sees HTML text. Keep canvas, SVG and WebGL text inside a safe margin of about 5% yourself.
- Write the words like a copywriter (see `director.md` section 3) when the user didn't give them.

## Composition checklist

- One clear focal point, placed on a third or dead centre on purpose.
- Contrast between subject and background: value first, then colour.
- 3 to 5 colours. Repeat the accent at least twice.
- Breathing room: about 5-8% padding inside the frame edge.
- Check the image at thumbnail size: if the subject is lost, simplify.
