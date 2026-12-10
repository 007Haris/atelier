# Atelier

![Atelier: a Claude skill that makes images from code](assets/banner.png)

A Claude Code skill that makes images from pure code. Ask Claude for a poster, a YouTube thumbnail, a logo, an isometric room or a 3D product shot. Claude writes the scene in canvas, SVG, HTML/CSS or three.js, and Atelier renders it in headless Chrome at the exact size you need.

No API keys. No subscriptions. No Blender. No internet. Just Python and Chrome, which you probably already have.

| 3D studio (three.js) | Isometric (three.js) | Generative (canvas) |
|---|---|---|
| ![3D](examples/three.webp) | ![Isometric](examples/isometric.webp) | ![Canvas](examples/canvas2d.webp) |
| **Flat illustration (SVG)** | **Poster (HTML/CSS)** | |
| ![SVG](examples/svg.webp) | ![Poster](examples/poster.webp) | |

These are the five starter templates, rendered as they ship.

## What it does

| Part | What you get |
|---|---|
| Any size | Exact pixels (`--size 1234x567`), 24 presets (`youtube-thumbnail`, `og-image`, `story`, `a4`, `4k` and more), and `--scale 2` for print or retina, up to 16384 px per side |
| Any style | Flat, gradient, isometric, 3D studio, clay, line art, blueprint, paper cut, pixel art, neon, watercolour, generative. Recipes for each are in [`references/scenes.md`](references/scenes.md) |
| 2D and 3D | Canvas 2D, SVG and HTML/CSS for 2D. three.js r187 bundled with its add-ons (post-processing, bloom, SSAO, environments, loaders) for 3D |
| Precise 3D objects | Optional [Sculta](https://github.com/wrong-nebula/sculta) route: models watches, machines, products and furniture as exact solids, exports GLB, then renders in three.js (`sculta` template) or with [Jolteon](https://github.com/wrong-nebula/jolteon), including a path tracer for real glass |
| Four routes | 2D, three.js, Sculpta fast and Sculpta path-traced. One route per image, enforced by `--route`. Before every image Claude asks two short rounds: route (with a recommendation and the expected time for each), shape, resolution, purpose, then style, background, text and extras |
| Brief first | Claude writes a short art-direction brief (focal point, composition, camera, light, palette, exact copy) from [`references/director.md`](references/director.md) and shows copy it wrote before building |
| References | `analyze` reads a reference image or URL and reports palette, tone, contrast, saturation, warmth and where the detail sits. Downloads are deleted straight away |
| Text in 3D | three.js text is drawn in WebGL (`overlay`, `textPlane`), never an HTML layer. Sculta renders take `--title` and `--kicker` |
| Cool and quiet | Chrome renders on the Intel GPU via Mesa (never the NVIDIA card) at low priority and pauses above 85 °C |
| Formats | PNG, JPEG and WebP, with transparent backgrounds for PNG and WebP |
| Variations | `--variations 4` renders seeds 1-4. The same seed always gives the same image |
| Animated scenes | `--at 0,1.5,3` renders the same scene at several moments |
| Self-checks | Every render is checked for script errors, missing files, blank output, text cut off at the edge, and a "transparent" image that came out opaque. Claude then looks at the image and fixes what's wrong |
| Clean output | Only the final image is kept; scratch files are deleted after it is verified. `--keep-source` also saves a `.json` with the scene source, size, seed and route. Images are never overwritten. Final images go to `$ATELIER_OUT_DIR` (default `~/Atelier-Production`) |

## Install

```bash
git clone https://github.com/007Haris/atelier ~/.claude/skills/atelier
```

Restart Claude Code. You need Python 3.8+ and Google Chrome or Chromium:

```bash
python3 ~/.claude/skills/atelier/scripts/atelier.py doctor
```

If Chrome lives somewhere unusual, set `ATELIER_CHROME=/path/to/chrome`.

**Optional 3D engines.** The Sculta routes need the wrong-nebula engines built from source (Rust, about 10 minutes, once). They are not bundled: Sculta is GPL-3.0-or-later, Hullyeah MIT/Apache-2.0, Jolteon MIT. `doctor` reports whether they are ready and prints these steps when they aren't:

```bash
curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
mkdir -p ~/EscaNor/3d-engines && cd ~/EscaNor/3d-engines   # or set STACK_REPOS to your folder
for r in sculta hullyeah jolteon; do git clone --depth 1 https://github.com/wrong-nebula/$r; done
```

Then build them as `doctor` shows. Without the engines, everything else works as before.

## Use

Just ask:

| You say | Atelier does |
|---|---|
| "Make a YouTube thumbnail for my video on sourdough baking" | Picks a style, writes an HTML/CSS scene, renders 1280x720 and checks the text reads at small size |
| "Draw a minimal logo for a coffee shop called Ember, transparent background" | Writes an SVG scene and renders 1024x1024 PNG with alpha |
| "A 3D render of a glossy pastel robot toy on a studio backdrop" | Builds a three.js scene with an environment map, soft shadows and tone mapping |
| "An isometric cosy room, 4 variations" | Renders seeds 1-4 so you can pick one |
| "A premium 3D render of a mechanical watch, brushed titanium, dark background, 4K PNG" | Models the watch in Sculta, loads the GLB into a three.js studio scene and renders 3840x2160 |
| "Generative art wallpaper for my phone" | Writes a noise-field canvas scene at 1170x2532 |

Or drive it yourself:

```bash
A=~/.claude/skills/atelier/scripts/atelier.py
python3 $A new three my-scene.html                          # copy a starter template
python3 $A render my-scene.html --route three --size youtube-thumbnail
python3 $A render my-scene.html --route three --size 4k --variations 3 -o wall.png
python3 $A render logo.html --route 2d --size 1024x1024 --transparent -o logo.png
python3 $A sculpt watch.sculta                              # Sculta model -> watch.glb
python3 $A render3d watch.sculta --title "Chronos One" -o watch.png   # Jolteon fast
python3 $A render3d watch.glb --engine pt -o watch.png       # Jolteon path tracer
python3 $A analyze reference.jpg                            # palette, light, contrast
python3 $A presets                                          # list size presets
```

## How a scene works

A scene is one HTML file that defines `window.atelier.render({ w, h, seed, t, scale })` and draws with whatever it likes. Atelier serves the scene's folder plus its own bundled libraries at `/_atelier/`, opens Chrome at exactly `w x h`, calls `render`, waits for fonts and images, and screenshots. It speaks to Chrome over the DevTools protocol using only the Python standard library.

```html
<script type="module">
import { rng, palettes, canvas2d } from "/_atelier/atelier.js";
window.atelier = { render({ w, h, seed }) {
  const ctx = canvas2d(w, h), r = rng(seed), [bg, ...ink] = palettes.sunset;
  ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 200; i++) {
    ctx.fillStyle = r.pick(ink);
    ctx.beginPath(); ctx.arc(r() * w, r() * h, r.range(2, 30), 0, 7); ctx.fill();
  }
} };
</script>
```

## What it isn't

Atelier makes stylised 2D and 3D images, not photographs. With the optional Jolteon path tracer you get clean studio renders with real glass, but they are still not photographs. Atelier uses no AI image model and no Blender, so it runs locally for free.

## Test

```bash
bash tests/run.sh
```

20 tests render real scenes in headless Chrome. They cover exact sizes, presets, scale, seeds, variations, transparency, formats, never-overwrite, error reporting, blank and cut-off detection, the bundled three.js, every template, bad input, and the Sculta route end to end (model to GLB, three.js PNG/JPEG/transparent, Jolteon, missing engines). The 3D tests skip when the engines aren't installed.

## License

MIT. three.js is bundled under its own MIT license in [`lib/three/LICENSE`](lib/three/LICENSE).
