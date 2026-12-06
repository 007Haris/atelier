---
name: atelier
description: Image making from pure code. Draws 2D and 3D images of any size and style (illustrations, posters, thumbnails, logos, icons, wallpapers, diagrams, product-style 3D renders, isometric scenes, generative art) by writing a scene in canvas, SVG, HTML/CSS or three.js and rendering it in headless Chrome. No API keys, no subscriptions, no Blender, no internet. Use when the user asks to "make an image", "draw", "design a poster / thumbnail / logo / icon / wallpaper / banner", "render a 3D scene", "make generative art", "make variations", or wants an image without an AI image service.
---

# Atelier

Atelier turns code into images. Each image is one HTML file, the **scene**, that draws itself with canvas, SVG, HTML/CSS or three.js. `scripts/atelier.py` opens it in headless Chrome at the exact pixel size, saves PNG, JPEG or WebP, and checks the result for errors, blank output and cut-off text.

`scripts/atelier.py` is in this skill's folder (normally `~/.claude/skills/atelier/scripts/atelier.py`). It needs Python 3.8+ and Chrome or Chromium. three.js r187 is bundled, so everything works offline.

## 1. Pin the brief

Know these before drawing. Ask about anything that is missing and matters, in one question:

- **Subject:** what is in the picture.
- **Use and size:** where it goes. Pick a preset (`atelier.py presets`) or exact `WxH`. Use `--scale 2` for print or retina.
- **Style:** flat, gradient, isometric, 3D studio, line art, paper cut, pixel art, blueprint, generative. Offer 2-3 concrete options if the user has none.
- **Text:** exact words, if any. Copy them character for character.
- **Background:** solid, gradient, scene, or transparent (`--transparent`, PNG/WebP only).

Defaults when the user says "just make it": 1920x1080, PNG, a palette from `palettes` in `lib/atelier.js`, seed 1.

## 2. Pick the medium

| Medium | Best for | Template |
|---|---|---|
| Canvas 2D | Generative art, textures, noise landscapes, particles, painterly effects | `canvas2d` |
| SVG | Logos, icons, flat illustration, charts, diagrams, anything that needs crisp shapes | `svg` |
| HTML/CSS | Posters, thumbnails, social cards, quote images, layouts with lots of text | `poster` |
| three.js | 3D objects, product-style shots, soft shadows, reflections, depth of field | `three` |
| three.js orthographic | Isometric rooms, cities and dioramas | `isometric` |

Mix freely: a three.js scene can carry an HTML title on top, and a poster can include an SVG.

## 3. Write the scene

```bash
python3 scripts/atelier.py new three my-scene.html   # copy a starter, then edit it
```

Read `references/scenes.md` before writing a scene. It covers the contract, the helpers, three.js lighting recipes and the style recipes. The rules that matter most:

- Define `window.atelier = { render({ w, h, seed, t, scale }) { ... } }`. It may be `async`. Atelier calls it once and screenshots when it resolves.
- Size everything from `w` and `h`. Never hard-code pixel sizes, so the same scene works at any size.
- Use `rng(seed)` from `/_atelier/atelier.js` for randomness. Never use `Math.random()` or `Date.now()`. The same seed must give the same image.
- Load files from the scene's own folder or `/_atelier/`. No CDN links: Atelier must work offline.
- For three.js, create the renderer with `preserveDrawingBuffer: true`.

## 4. Render

```bash
python3 scripts/atelier.py render my-scene.html --size youtube-thumbnail -o thumb.png
python3 scripts/atelier.py render logo.html --size 1024x1024 --transparent -o logo.png
python3 scripts/atelier.py render art.html --size 4k --variations 4          # seeds 1-4
python3 scripts/atelier.py render orbit.html --size hd --at 0,1.5,3          # animated scene at three times
python3 scripts/atelier.py render poster.html --size a4 --scale 2 -o print.jpg --quality 95
```

Atelier prints one line per image, then `checks: ok` or a list of problems. Images are never overwritten: a taken name gets `-2`, `-3`. Every image gets a sidecar `<image>.json` holding the scene source, size, seed and problems, so any image can be recreated later.

## 5. Look, then fix

Open every image with the Read tool and look at it before showing the user. Check:

- the subject is recognisable and centred where intended
- the text is spelled exactly as given, readable at the final size, and not clipped
- the colours match the brief, and nothing is blank, black or washed out
- the 3D lighting has a clear key light, visible shadows and no black silhouettes

Fix every reported problem and anything that looks wrong, then re-render. A thumbnail must still read when shrunk to 320 px wide.

## 6. Deliver

Give the user the image path(s), the size, the seed, and one line on what to change next. Offer a variation, a different size or a different style.

To change an image later, edit its scene and re-render. The scene source is in the sidecar `.json` if the HTML file is gone.

## Rules

- Make original work. Don't copy logos, trademarks, characters or a living artist's signature style. Make something new in the spirit of what was asked.
- Never put real people's faces or likenesses into images meant to deceive.
- Photorealism is out of scope: Atelier makes stylised 2D and 3D. If the user needs a photo, say so plainly.
- Very large renders (above about 120 megapixels) are slow. Render smaller with `--scale`, or split the image into tiles.

## Troubleshooting

| Message | Fix |
|---|---|
| `never defined window.atelier.render()` | A syntax or import error stopped the script. Fix the listed page error. |
| `page error: ... 404 ... ` | A file path is wrong. Use a path relative to the scene, or `/_atelier/...`. |
| `image is one flat colour` | Nothing was drawn. Check the camera, the canvas size, or `preserveDrawingBuffer`. |
| `text cut off at the edge` | Shrink the text or move it inside the frame. |
| `asked for a transparent background but the image is fully opaque` | Remove the background colour (`scene.background = null`, no body background). |
| `Chrome or Chromium not found` | Install Chrome, or set `ATELIER_CHROME` to its path. `atelier.py doctor` shows what it found. |
