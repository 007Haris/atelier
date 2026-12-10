---
name: atelier
description: Image making from pure code. Draws 2D and 3D images of any size and style (illustrations, posters, thumbnails, logos, icons, wallpapers, banners, social cards, diagrams, product-style 3D renders, isometric scenes, generative art) by writing a scene in canvas, SVG, HTML/CSS or three.js and rendering it in headless Chrome, or by modelling precise objects in Sculta and rendering them with the Jolteon path tracer. No API keys, no subscriptions, no Blender, no internet. Also analyzes a reference image's palette and light. Use when the user asks to "make an image", "draw", "design a poster / thumbnail / logo / icon / wallpaper / banner", "make a social media post image", "render a 3D scene", "make generative art", "make variations", wants a "3D product render", "3D mechanical object", "3D render of a car / watch / furniture", "photoreal glass render", "match the style of this image", or wants an image without an AI image service.
---

# Atelier

Atelier makes images from code. There are four routes, and each image uses exactly one:

1. **2D:** an HTML scene drawn with canvas, SVG or HTML/CSS.
2. **three.js:** an HTML scene drawn with three.js.
3. **Sculpta fast:** a precise object modelled in Sculta and rendered by Jolteon or by a three.js studio scene.
4. **Sculpta path-traced:** the same object, rendered by Jolteon's path tracer.

`scripts/atelier.py` renders at the exact pixel size and saves PNG, JPEG or WebP. It then checks the result for errors, blank output, cut-off text and mixed routes.

`scripts/atelier.py` is in this skill's folder (normally `~/.claude/skills/atelier/scripts/atelier.py`). Requirements:
- Python 3.8+ and Chrome or Chromium.
- three.js r187 is bundled, so everything works offline.
- Chrome renders on the Intel GPU through Mesa, never the NVIDIA card. Renders run at low priority and pause when the CPU passes 85 °C.

## 0. Ask before building (always)

Ask before every new image, including remakes and "the same image again". Use AskUserQuestion in two rounds of up to 4 questions each.

- Skip a question only if the user already answered it in this request.
- Ask only what changes the result.
- Put the best fit first, mark it "(Recommended)" and give the reason in its description.
- For a remake, offer the last choice as "(last time)". Never reuse earlier answers without asking.

**Round 1:**

1. **Route.** Show each route's time per image at 1920x1080 on this laptop (4-core CPU, Intel GPU). 4K takes about 5x as long. Writing the scene takes longer than rendering it.

   | Route | Use it for | Render time (1080p) |
   |---|---|---|
   | 1. 2D | posters, thumbnails, logos, icons, flat illustration, diagrams, generative art, text-heavy layouts | about 3 s |
   | 2. three.js | stylised 3D, organic shapes, characters, particles, isometric dioramas, abstract 3D | about 5 s (4K about 30 s) |
   | 3. Sculpta fast | precise hard-surface objects: watches, machines, products, furniture, CAD parts | about 4 s, plus about 10 s the first time a model is built |
   | 4. Sculpta path-traced | the same objects with real glass, liquid and reflections | about 12 s at 64 samples (4K about 1 min) |

   Recommend a route from the subject: text and flat → 2D; soft or organic 3D → three.js; an engineered object → Sculpta fast; glass or "photoreal" → path-traced. For routes 3 and 4, run `atelier.py doctor` first. If the engines are missing, show the install steps it prints and offer route 1 or 2.
2. **Shape:** 16:9 landscape, 9:16 portrait, 1:1 square, 4:5 feed post, or a preset (`atelier.py presets`: youtube-thumbnail, story, a4, linkedin-banner, …).
3. **Resolution:** 1080p (standard), 1440p, 4K, or 1024x1024. For print, use `--scale 2` or a print preset.
4. **Purpose and format** (only when unclear): where it will be used (thumbnail, ad, wallpaper, print, website), PNG, JPEG or WebP, and transparent background (PNG/WebP, routes 1-2).

**Round 2:**

1. **Style:** list the styles for the chosen route from `references/director.md` section 5, with the best fit first.
2. **Background:** dark, light, gradient, scene, or transparent.
3. **Text:** none, exact words from the user, or "write it for me" (Claude drafts the copy and shows it before building).
4. **Extras**, multi-select:
   - a reference image or link to match (see 1b);
   - several variations (`--variations N`);
   - for 3D: depth of field, ambient occlusion, or a camera angle (hero three-quarter, front, low hero, top-down, macro).

## 1. Brief first

Before writing any code, write a brief of 3-6 lines:
- subject and focal point;
- composition (where the subject and the text sit);
- camera and lens (3D);
- light;
- palette (dominant, secondary, accent);
- the exact copy.

Use `references/director.md` sections 1-4.

- If Claude wrote any of the copy, or the brief is a big creative leap, show the brief and wait for approval.
- If the user gave the exact words and a clear subject, show the brief in one line and build.
- Defaults when the user says "just make it": 1920x1080, PNG, seed 1. Pick the route and style yourself and say which you picked.

## 1b. References (optional)

When the user gives a reference image or link, follow `references/director.md` section 7:
1. Run `atelier.py analyze <file-or-url>` for palette, tone, contrast, saturation, warmth and the detail grid.
2. Open local images with Read and look at them.
3. Write what you will borrow and what you won't.

Never describe a reference you could not open, and never copy its logo, characters or text. Downloads go to a temp folder that is always deleted.

## 2. Build by route

Read `references/scenes.md` before writing a scene. It covers the contract, helpers, lighting and style recipes. Write every scene and test render in one scratch folder, `/tmp/atelier-<name>/`.

### Routes 1 and 2 (HTML scenes)

```bash
python3 scripts/atelier.py new poster /tmp/atelier-x/scene.html   # templates: canvas2d svg poster three isometric sculta
python3 scripts/atelier.py render /tmp/atelier-x/scene.html --route 2d --size youtube-thumbnail -o thumb.png
python3 scripts/atelier.py render /tmp/atelier-x/scene.html --route three --size 4k --variations 3
python3 scripts/atelier.py render logo.html --route 2d --size logo --transparent
python3 scripts/atelier.py render poster.html --route 2d --size a4 --scale 2 -o print.jpg --quality 95
```

- Always pass `--route`. Atelier refuses a scene that mixes routes. Route 2d must not import three.js. Route three must use three.js, and any visible HTML text on top of the canvas is flagged.
- **All text in route 2 is drawn in WebGL**:
  - `overlay(THREE, w, h, draw)` for screen-space headlines and labels;
  - `textPlane(THREE, text, opts)` for text that sits in the 3D world;
  - both come from `/_atelier/atelier.js`.
  - Never use an HTML div on top of the canvas.
- Scene rules:
  - Define `window.atelier = { render({ w, h, seed, t, scale }) { ... } }`. It may be `async`.
  - Size everything from `w` and `h`.
  - Use `rng(seed)`, never `Math.random()` or `Date.now()`.
  - No CDN links.
  - Create three.js renderers with `preserveDrawingBuffer: true`.

### Routes 3 and 4 (Sculta)

Read Sculta's own `SKILL.md` in `$STACK_REPOS/sculta` for its modelling syntax before writing a `.sculta` file. Don't guess primitives.

```bash
python3 scripts/atelier.py sculpt watch.sculta                       # -> watch.glb (cached)
python3 scripts/atelier.py render3d watch.sculta --size 1920x1080 --title "Chronos One" --kicker "Titanium edition" -o watch.png    # route 3, Jolteon fast
python3 scripts/atelier.py render3d watch.sculta --engine pt --spp 64 --az 30 --el 22 -o watch-pt.png                              # route 4, path-traced
```

- Route 3 can also use the three.js studio scene (`new sculta`, then edit LOOK: model, angle, fill, lights, floor, DoF, AO, `title`/`kicker`). Render it with `render` (no `--route`). Choose this when you need depth of field, ambient occlusion or three.js-built props around the model.
- Text on routes 3 and 4: `--title`, `--kicker`, `--ink` (Montserrat, bottom-left). The studio scene uses LOOK.title/kicker.
- Camera: `--az --el --fov --fill`. The shot table is in `director.md` section 2.
- Lighting and backdrop: `--lights` replaces the default studio with Jolteon lines (`env(...)`, `area_light(...)`, `studio_cyclorama(...)`), e.g. a warm cyclorama or a dark rim-lit stage.
- "Photoreal" means route 4. Even then, say it is a clean studio render, not a photograph.
- Never install the engines without asking, and never pretend a model was made.

## 3. Look, then fix (required)

Open every image with the Read tool and look at it before showing it. Atelier prints `checks: ok` or a list of problems. Then check by eye:
- the focal point reads first;
- the text is spelled exactly, readable at final size and inside the safe margin;
- the palette matches the brief;
- there is no blank, black or washed-out output;
- 3D has a clear key light and a contact shadow;
- nothing on the anti-slop list in `director.md` section 6 applies.

A thumbnail must still read at 320 px wide. Fix and re-render until clean.

## 4. Deliver and clean up

- Final images go to `$ATELIER_OUT_DIR` (set to `~/EscaNor/Atelier-Production` on this machine; script default `~/Atelier-Production`) unless the user names a path.
- Give the path(s), size, route, seed, and one line on what could change next.
- Only the image is kept. Pass `--keep-source` only when the user asks to keep the source: it adds `<image>.json` with the scene source, size, seed and route.
- Images are never overwritten: a taken name gets `-2`, `-3`.
- **Cleanup:**
  - After the final image is verified, delete the scratch folder `/tmp/atelier-<name>/` (scene, drafts, test renders). They are not needed once the image exists.
  - Never delete the user's files or the final images.
  - If the render failed or checks still flag problems, keep the scratch folder and say where it is.

## Rules

- Make original work. Don't copy logos, trademarks, characters or a living artist's signature style.
- Never put real people's likenesses into images meant to deceive.
- Routes 1-3 make stylised images. Route 4 is a clean studio render, not a photo. If the user needs a real photograph, say so.
- Very large renders (above about 120 megapixels) are slow: use `--scale` or tiles. Tell the user the time for anything over 1 minute.

## Settings (environment)

| Variable | Purpose | Default |
|---|---|---|
| `ATELIER_OUT_DIR` | where final images go | `~/Atelier-Production` |
| `ATELIER_CHROME` | Chrome binary | auto-detected |
| `ATELIER_GPU` | `0` forces software rendering in Chrome | Intel GPU via Mesa (never the NVIDIA GPU) |
| `ATELIER_MAX_TEMP` | pause rendering above this CPU temperature (°C) | 85 |
| `ATELIER_TIMEOUT` | seconds per render | 120 |
| `ATELIER_CACHE` | cache for built Sculta models | `~/.cache/atelier` |
| `STACK_REPOS` | folder with the Sculta, Hullyeah and Jolteon repos | `~/.atelier/3d-engines`, else `~/.prism/3d-engines` |

## Troubleshooting

| Message | Fix |
|---|---|
| `never defined window.atelier.render()` | A syntax or import error stopped the script. Fix the listed page error. |
| `page error: ... 404 ...` | A file path is wrong. Use a path relative to the scene, or `/_atelier/...`. |
| `route 2d ... imports three.js` / `route three needs a three.js scene` | Wrong route for the scene. Rewrite it in one medium. |
| `route three draws text in WebGL ..., but the page shows HTML text` | Move the text into `overlay()` or `textPlane()`. |
| `image is one flat colour` | Nothing was drawn. Check the camera, canvas size, or `preserveDrawingBuffer`. |
| `text cut off at the edge` | Shrink the text or move it inside the frame. |
| `asked for a transparent background but the image is fully opaque` | Remove the background colour (`scene.background = null`, no body background). |
| `Chrome or Chromium not found` | Install Chrome, or set `ATELIER_CHROME`. `atelier.py doctor` shows what it found. |
| Sculta engines missing | `atelier.py doctor` prints the install steps. Ask before installing. |
