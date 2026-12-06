# Atelier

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
| Formats | PNG, JPEG and WebP, with transparent backgrounds for PNG and WebP |
| Variations | `--variations 4` renders seeds 1-4. The same seed always gives the same image |
| Animated scenes | `--at 0,1.5,3` renders the same scene at several moments |
| Self-checks | Every render is checked for script errors, missing files, blank output, text cut off at the edge, and a "transparent" image that came out opaque. Claude then looks at the image and fixes what's wrong |
| Reproducible | Every image gets a `.json` sidecar with the full scene source, size and seed. Images are never overwritten |

## Install

```bash
git clone https://github.com/007Haris/atelier ~/.claude/skills/atelier
```

Restart Claude Code. You need Python 3.8+ and Google Chrome or Chromium:

```bash
python3 ~/.claude/skills/atelier/scripts/atelier.py doctor
```

If Chrome lives somewhere unusual, set `ATELIER_CHROME=/path/to/chrome`.

## Use

Just ask:

| You say | Atelier does |
|---|---|
| "Make a YouTube thumbnail for my video on sourdough baking" | Picks a style, writes an HTML/CSS scene, renders 1280x720 and checks the text reads at small size |
| "Draw a minimal logo for a coffee shop called Ember, transparent background" | Writes an SVG scene and renders 1024x1024 PNG with alpha |
| "A 3D render of a glossy pastel robot toy on a studio backdrop" | Builds a three.js scene with an environment map, soft shadows and tone mapping |
| "An isometric cosy room, 4 variations" | Renders seeds 1-4 so you can pick one |
| "Generative art wallpaper for my phone" | Writes a noise-field canvas scene at 1170x2532 |

Or drive it yourself:

```bash
A=~/.claude/skills/atelier/scripts/atelier.py
python3 $A new three my-scene.html                          # copy a starter template
python3 $A render my-scene.html --size youtube-thumbnail    # render
python3 $A render my-scene.html --size 4k --variations 3 -o wall.png
python3 $A render logo.html --size 1024x1024 --transparent -o logo.png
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

Atelier makes stylised 2D and 3D images, not photographs. For photorealism you need an AI image model or a path tracer such as Blender Cycles. Atelier deliberately uses neither, so it runs anywhere for free.

## Test

```bash
bash tests/run.sh
```

16 tests render real scenes in headless Chrome. They cover exact sizes, presets, scale, seeds, variations, transparency, formats, never-overwrite, error reporting, blank and cut-off detection, the bundled three.js, every template, and bad input.

## License

MIT. three.js is bundled under its own MIT license in [`lib/three/LICENSE`](lib/three/LICENSE).
