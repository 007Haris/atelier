# Atelier art-director brain

Read this before planning an image. `scenes.md` says how to code the scene; this file says what to make. Sections: 1 composition, 2 camera and lens, 3 headlines and copy, 4 lighting recipes, 5 style catalogue by route, 6 anti-AI-slop checklist, 7 using references.

## 1. Composition

- **One subject, one idea.** Decide what the eye lands on first, second and third before writing code. If you cannot name the first thing, the image has no focus.
- **Placement.** Put the subject on a third line, or dead centre for symmetry (products, icons, logos). Leave the text its own quiet zone. Don't lay text over a busy area.
- **Scale contrast.** One big thing and several small things reads better than many medium things.
- **Negative space** is part of the design. Premium and product work uses 40-60 % empty frame.
- **Safe margins.** Keep text and key detail 5 % inside every edge (8 % for 9:16, where phone UI covers the top and bottom). Thumbnails must still read at 320 px wide.
- **Shape by format:**
  - 16:9: subject on one side, text on the other.
  - 9:16: stack the subject, headline and call to action from top to bottom.
  - 1:1 and 4:5: centred subject, text above or below.
  - Banners (e.g. linkedin-banner): text in the centre 60 %, because the edges get cropped.
- **Depth layers.** Foreground, subject and background, separated by value (light vs dark), not only by colour.

## 2. Camera and lens (3D routes)

| Shot | Use | three.js | Sculta / Jolteon |
|---|---|---|---|
| Hero three-quarter | products, default | fov 30-35, camera 25-35° to the side, 15-25° above | `--az 30 --el 22 --fov 36` |
| Front elevation | icons, symmetry, UI-like | fov 20-25, eye level | `--az 0 --el 5 --fov 24` |
| Low hero | power, cars, machines | fov 35-45, camera below centre, looking up | `--el -8` (not with a floor) |
| Top-down / flat lay | desks, food, kits | fov 30, camera straight down | `--el 85` |
| Macro detail | watch dials, textures | fov 15-20, close, depth of field on | `--fov 18 --fill 0.9` |
| Isometric | rooms, cities, diagrams | orthographic, 35.264° / 45° | use the `isometric` template |

Long lens (low fov) = calm, premium, compressed. Wide lens (high fov) = drama, distortion; keep it away from products. Leave `--fill` at 0.55-0.7 so the object breathes, or use 0.85+ for a detail crop.

## 3. Headlines and copy

Write the copy before you build, and show it to the user for approval when they didn't give exact words.

- **Headline:** 2-6 words, concrete, and one idea. Use a verb or a number when there is one. Example: "Built for the deep", not "Experience unparalleled quality".
- **Kicker:** 1-3 words in uppercase with letter-spacing, above the headline (product line, category, date).
- **One call to action** at most ("Shop now", "Watch the episode"). Leave it out of art and wallpapers.
- **Thumbnails:** 3-5 words that add to the picture, not repeat it, at 8-12 % of the frame height.
- **Hierarchy:** about 3 sizes at most, with each step at least 1.6x the one below it. Use one typeface family (Montserrat is bundled). Add a serif only for an editorial look.
- **Contrast:** at least 4.5:1 against what is behind the text. Add a scrim or gradient when the background is busy.
- **Spelling:** the user's words exactly, character for character. Never invent product claims, prices or awards.
- **Banned filler:** "unleash", "elevate", "revolutionary", "next-level", "seamless", "game-changer", "in a world where".

## 4. Lighting recipes (3D)

- **Soft studio (default product):** a large soft key 45° to the side and above, a fill at 30 % from the other side, a rim behind, and a seamless floor with contact shadow. Neutral grey or off-white background.
- **Premium dark:** a low-key setup with a strong rim on dark grey (not pure black). A narrow key picks out edges, and there is no fill. Gold, chrome and glass look best here.
- **High key:** a white sweep, a very soft key and low contrast, for clean e-commerce looks.
- **Cinematic:** a warm key and cool fill (or the reverse), haze or fog, and one practical light in the frame.
- **Golden hour:** a low warm sun at 10-20°, long shadows and a blue sky fill.
- **Glass and liquid:** need something to reflect and refract, such as a gradient backdrop or bright strips behind the object. Use `render3d --engine pt` for true transmission.
- **Always** keep shadows visible, use a clear key direction, and avoid black silhouettes. Use ACES tone mapping in three.js.

## 5. Style catalogue (grouped by route)

Offer these in question round 2, filtered to the chosen route. Recipes are in `scenes.md`.

**Route 1: 2D (canvas / SVG / HTML)**
1. Flat illustration: bold shapes and a 3-5 colour palette, with no gradients.
2. Gradient / glassy: mesh gradients and frosted cards (UI and tech).
3. Line art / blueprint: thin strokes on a grid, technical.
4. Paper cut: layered shapes with soft drop shadows.
5. Pixel art: snap to a grid, with a limited palette.
6. Generative / noise: flow fields, particles, seeded.
7. Risograph: 2-3 spot inks with grain and misregistration.
8. Neon / synthwave: dark background, glow, sun and grid.
9. Watercolour: soft bleeding washes and paper texture.
10. Editorial poster: big type, Swiss grid, one image.
11. Bauhaus / geometric: primary colours, circles and bars.
12. Data / infographic: charts and labelled diagrams.

**Route 2: three.js**
1. Soft studio: product-style lighting on organic or simple forms.
2. Clay: matte pastel clay with rounded shapes.
3. Low-poly: flat-shaded facets in a stylised world.
4. Isometric diorama: orthographic rooms and cities.
5. Glossy plastic / toy: saturated colours with clearcoat.
6. Metallic / chrome abstract: environment reflections and blobs.
7. Cinematic scene: fog, a single warm light and depth of field.
8. Particles / space: points, glow and nebula.

**Route 3: Sculpta fast** (and route 4 path-traced, for the same objects with real glass)
1. Premium product studio: a hero three-quarter on a seamless sweep.
2. Premium dark: rim light on charcoal.
3. Technical / CAD: front or iso elevation with a clay or `cad` material.
4. Exploded view: parts offset along an axis (model it that way in Sculta).
5. Lifestyle surface: the object on a plinth or table with a soft floor.

## 6. Anti-AI-slop checklist

Reject the image and fix it if any of these are true:
- The image is centred, symmetric and has nothing to say. Add a focal point, asymmetry or a story detail.
- It uses a purple-to-blue gradient with floating spheres and no reason for them.
- There is a glow, bloom or lens flare on everything.
- It uses generic "tech" decoration (circuit lines, hex grids, floating UI cards) that the brief didn't ask for.
- There are more than 2 typefaces, or more than 3 text sizes.
- Text sits on a busy area with no scrim.
- It uses pure black (#000) shadows or pure white blown highlights.
- The palette has more than 5 hues and no dominant colour. Pick one dominant colour, one secondary and one accent (60/30/10).
- The 3D object floats with no contact shadow.
- The objects are all the same size and evenly spaced. Vary the scale and the gaps.

## 7. Using references

When the user gives a reference image or link:
1. Run `atelier.py analyze <file-or-url>` for palette, tone, contrast, saturation, warmth and where the detail sits.
2. If it is a local image, also open it with the Read tool and look at it. Note the composition, angle, light direction, type and mood.
3. Write down in 3-5 lines what you will borrow (e.g. palette, low angle, rim light, type scale) and what you won't (their logo, characters, text, exact layout).
4. If you could not open or see it, say so plainly. Never describe a reference you have not seen.
5. Downloads go to a temp folder that `analyze` deletes itself. Never keep or reupload someone else's image.
