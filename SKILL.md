---
name: atelier
description: Image making from pure code. Draws 2D and 3D images of any size and style (illustrations, posters, thumbnails, logos, icons, wallpapers, diagrams, product-style 3D renders, isometric scenes, generative art) by writing a scene in canvas, SVG, HTML/CSS or three.js and rendering it in headless Chrome. No API keys, no subscriptions, no Blender, no internet. Use when the user asks to "make an image", "draw", "design a poster / thumbnail / logo / icon / wallpaper / banner", "render a 3D scene", "make generative art", "make variations", wants a "3D product render", "3D mechanical object", "3D render of a car / watch / furniture", or wants an image without an AI image service.
---

# Atelier

Atelier turns code into images. Each image is one HTML file, the **scene**, that draws itself with canvas, SVG, HTML/CSS or three.js. `scripts/atelier.py` opens it in headless Chrome at the exact pixel size, saves PNG, JPEG or WebP, and checks the result for errors, blank output and cut-off text.

`scripts/atelier.py` is in this skill's folder (normally `~/.claude/skills/atelier/scripts/atelier.py`). It needs Python 3.8+ and Chrome or Chromium. three.js r187 is bundled, so everything works offline.

## 0. Ask before building (always)

Ask before every new image, including remakes and "the same image again". Use AskUserQuestion in two rounds of up to 4 questions each. Skip a question only if the user already answered it in this request. Put the best fit first and mark it "(Recommended)". For a remake, offer the last choice as "(last time)". Never reuse earlier answers without asking.

**Round 1:**

1. **Route**, with the time to build at 1920x1080 on this laptop (4-core CPU, Intel GPU):
   - **2D (canvas / SVG / HTML):** flat, poster and generative images. About 3 s.
   - **3D three.js:** stylised 3D scenes, organic shapes, characters, particles. About 5-10 s.
   - **3D Sculta + three.js:** precise solid objects (watches, machines, products, furniture), modelled in Sculta and lit in three.js. About 10 s, or about 30 s at 4K.
   - **3D Sculta + Jolteon:** fast mode about 4 s. Path-traced mode (real glass and reflections, 64 samples) about 12 s at 1080p and about 1 min at 4K.

   Time grows with the pixel count: 4K takes about 4x as long as 1080p. If the user picks a Sculta route and `python3 scripts/atelier.py doctor` shows the engines missing, show the install steps it prints and offer 2D or three.js instead.
2. **Shape:** 16:9 landscape, 9:16 portrait, 1:1 square, 4:5 feed post, or a preset (`atelier.py presets`, e.g. YouTube thumbnail, A4).
3. **Resolution:** 1080p (standard), 1440p, 4K (3840x2160), or 1024x1024. For print, use `--scale 2`.
4. **Format:** PNG (default), JPEG or WebP, and whether the background should be transparent (PNG/WebP only).

**Round 2:**

1. **Style:** list them all, grouped by family. 2D: flat illustration, gradient / glassy, line art / blueprint, paper cut, pixel art, generative / noise, risograph, neon / synthwave, watercolour. 3D: premium product studio, soft studio, cinematic, isometric, clay, metallic, glass, plastic, matte or glossy. Recipes are in `references/scenes.md`.
2. **Background:** dark, light, gradient, scene, or transparent.
3. **Text:** none, or the exact words. Copy them character for character.
4. **Extras**, multi-select, only for 3D: depth of field, ambient occlusion, reflections, or several variations (`--variations N`).

Then build the image with no further questions.

## 1. Pin the brief

The subject comes from the request. Defaults when the user says "just make it": 1920x1080, PNG, a palette from `palettes` in `lib/atelier.js`, seed 1.

## 2. Pick the medium

| Medium | Best for | Template |
|---|---|---|
| Canvas 2D | Generative art, textures, noise landscapes, particles, painterly effects | `canvas2d` |
| SVG | Logos, icons, flat illustration, charts, diagrams, anything that needs crisp shapes | `svg` |
| HTML/CSS | Posters, thumbnails, social cards, quote images, layouts with lots of text | `poster` |
| three.js | 3D objects, product-style shots, soft shadows, reflections, depth of field | `three` |
| three.js orthographic | Isometric rooms, cities and dioramas | `isometric` |
| Sculta + three.js | Precise solid objects: mechanisms, products, furniture, CAD-style parts | `sculta` (loads a GLB) |
| Sculta + Jolteon | The same objects without a browser, or path-traced for real glass | `render3d` |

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

## 4b. Precise 3D objects (Sculta)

Use Sculta when the subject is a hard-surface object with exact parts. Organic forms, characters and particles stay in plain three.js. Both can share one image: load the Sculta GLB into a three.js scene that also has three.js-built parts.

```bash
python3 scripts/atelier.py sculpt watch.sculta            # Sculta model -> watch.glb (cached)
python3 scripts/atelier.py new sculta watch.html          # three.js studio scene that loads model.glb
#   edit LOOK in watch.html: model, az/el, fill, key light, floor, dof, ao, clay
python3 scripts/atelier.py render watch.html --size 4k -o watch.png
python3 scripts/atelier.py render3d watch.glb --engine pt --size 1920x1080 -o watch-pt.png   # Jolteon path tracer
```

- Read Sculta's own `SKILL.md` in `$STACK_REPOS/sculta` (default `~/EscaNor/3d-engines`) for its modelling syntax before you write a `.sculta` file. Don't guess primitives.
- `sculpt` runs Sculta, then cleans the mesh with Hullyeah when it is installed. GLBs are cached in `~/.cache/atelier/glb`, keyed by the source.
- Sculta's own PNG preview is only a check. It is not a final render.
- The engines run only on the CPU and Intel GPU. If they are missing, `doctor` lists the install commands. Never install anything without asking the user, and never pretend a model was made.
- "Photoreal" means `render3d --engine pt`. Even then, say it is a clean studio render, not a photograph.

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
