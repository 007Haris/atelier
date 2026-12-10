#!/usr/bin/env python3
"""Atelier tests. Real headless Chrome, offline, no network or API. Skipped if Chrome is missing."""
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "atelier.py"
sys.path.insert(0, str(ROOT / "scripts"))
import atelier  # noqa: E402

try:
    atelier.find_chrome()
    HAS_CHROME = True
except SystemExit:
    HAS_CHROME = False


def png_info(path):
    """(width, height, colour type) from the PNG header."""
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    w, h, _, ctype = struct.unpack(">IIBB", data[16:26])
    return w, h, ctype


SEEDED = """<!doctype html><style>html,body{margin:0;overflow:hidden}canvas{display:block}</style>
<script type="module">
import { rng, canvas2d } from "/_atelier/atelier.js";
window.atelier = { render({ w, h, seed }) {
  const ctx = canvas2d(w, h), r = rng(seed);
  ctx.fillStyle = "#123"; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 40; i++) { ctx.fillStyle = `hsl(${r() * 360},70%,60%)`; ctx.fillRect(r() * w, r() * h, 20, 20); }
} };
</script>"""


@unittest.skipUnless(HAS_CHROME, "needs Chrome or Chromium")
class AtelierTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "seeded.html").write_text(SEEDED)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_atelier(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                              timeout=180)

    def scene(self, name, html):
        p = self.dir / name
        p.write_text(html)
        return p

    def test_exact_size_and_scale(self):
        p = self.run_atelier("render", self.dir / "seeded.html", "--size", "321x123", "-o", self.dir / "a.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(png_info(self.dir / "a.png")[:2], (321, 123))
        p = self.run_atelier("render", self.dir / "seeded.html", "--size", "200x100", "--scale", "2",
                             "-o", self.dir / "b.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(png_info(self.dir / "b.png")[:2], (400, 200))

    def test_preset(self):
        p = self.run_atelier("render", self.dir / "seeded.html", "--size", "og-image", "-o", self.dir / "og.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(png_info(self.dir / "og.png")[:2], (1200, 630))

    def test_seed_is_deterministic(self):
        for name, seed in (("s1.png", 7), ("s2.png", 7), ("s3.png", 8)):
            p = self.run_atelier("render", self.dir / "seeded.html", "--size", "300x200", "--seed", seed,
                                 "-o", self.dir / name)
            self.assertEqual(p.returncode, 0, p.stderr)
        b = lambda n: (self.dir / n).read_bytes()  # noqa: E731
        self.assertEqual(b("s1.png"), b("s2.png"))
        self.assertNotEqual(b("s1.png"), b("s3.png"))

    def test_variations_and_times(self):
        p = self.run_atelier("render", self.dir / "seeded.html", "--size", "120x80", "--variations", "3",
                             "--at", "0,1", "--out-dir", self.dir / "v")
        self.assertEqual(p.returncode, 0, p.stderr)
        names = sorted(x.name for x in (self.dir / "v").glob("*.png"))
        self.assertEqual(names, [f"seeded-s{s}-t{t}.png" for s in (1, 2, 3) for t in (0, 1)])

    def test_transparent_png_has_alpha(self):
        scene = self.scene("dot.html", "<!doctype html><style>html,body{margin:0}</style>"
                           "<div style='width:50px;height:50px;background:red;border-radius:50%'></div>"
                           "<script>window.atelier={render(){}}</script>")
        p = self.run_atelier("render", scene, "--size", "100x100", "--transparent", "-o", self.dir / "t.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("checks: ok", p.stdout)
        self.assertEqual(png_info(self.dir / "t.png")[2], 6)  # RGBA

    def test_formats(self):
        for name, magic in (("x.jpg", b"\xff\xd8"), ("x.webp", b"RIFF")):
            p = self.run_atelier("render", self.dir / "seeded.html", "--size", "100x100", "-o", self.dir / name)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual((self.dir / name).read_bytes()[:len(magic)], magic)

    def test_never_overwrites_and_sidecar(self):
        for _ in range(2):
            p = self.run_atelier("render", self.dir / "seeded.html", "--size", "100x100", "--seed", "5",
                                 "-o", self.dir / "same.png", *(["--keep-source"] if _ == 0 else []))
            self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((self.dir / "same.png").exists() and (self.dir / "same-2.png").exists())
        self.assertFalse((self.dir / "same-2.png.json").exists())  # no source kept by default
        meta = json.loads((self.dir / "same.png.json").read_text())
        self.assertEqual((meta["seed"], meta["size"], meta["pixels"]), (5, [100, 100], [100, 100]))
        self.assertEqual(meta["source"], SEEDED)
        self.assertEqual(meta["problems"], [])

    def test_problems_are_reported(self):
        scene = self.scene("bad.html", "<!doctype html><style>html,body{margin:0}</style><img src='nope.png'>"
                           "<h1 style='position:absolute;left:-40px;top:0;margin:0'>Cut title</h1>"
                           "<script>window.atelier={render(){console.error('kaput')}}</script>")
        p = self.run_atelier("render", scene, "--size", "300x200", "-o", self.dir / "bad.png", "--strict")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        for needle in ("404", "kaput", "text cut off", "Cut title"):
            self.assertIn(needle, p.stdout)

    def test_blank_image_is_flagged(self):
        scene = self.scene("blank.html", "<!doctype html><script>window.atelier={render(){}}</script>")
        p = self.run_atelier("render", scene, "--size", "100x100", "-o", self.dir / "blank.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("one flat colour", p.stdout)

    def test_missing_render_fails_with_page_error(self):
        scene = self.scene("never.html", "<!doctype html><script>throw new Error('typo here')</script>")
        p = self.run_atelier("render", scene, "--size", "100x100", "--timeout", "3", "-o", self.dir / "n.png")
        self.assertEqual(p.returncode, 1)
        self.assertIn("typo here", p.stderr)
        self.assertFalse((self.dir / "n.png").exists())  # reserved name is cleaned up

    def test_three_js_is_bundled(self):
        scene = self.scene("t3.html", """<!doctype html><style>html,body{margin:0}canvas{display:block}</style>
<script type="importmap">{"imports":{"three":"/_atelier/three/three.module.js","three/addons/":"/_atelier/three/addons/"}}</script>
<script type="module">
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
window.atelier = { render({ w, h }) {
  const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  r.setSize(w, h); document.body.appendChild(r.domElement);
  const s = new THREE.Scene(); s.background = new THREE.Color('#222');
  const c = new THREE.PerspectiveCamera(50, w / h, 0.1, 10); c.position.z = 3;
  s.add(new THREE.Mesh(new RoundedBoxGeometry(1, 1, 1, 4, 0.1), new THREE.MeshNormalMaterial()));
  r.render(s, c);
} };
</script>""")
        p = self.run_atelier("render", scene, "--size", "160x120", "-o", self.dir / "t3.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("checks: ok", p.stdout)

    def test_templates_render_clean(self):
        for t in sorted((ROOT / "templates").glob("*.html")):
            if t.stem == "sculta":
                continue  # needs a GLB: covered by Sculta3DTest
            p = self.run_atelier("render", t, "--size", "480x270", "-o", self.dir / f"{t.stem}.png")
            self.assertEqual(p.returncode, 0, f"{t.name}: {p.stderr}")
            self.assertIn("checks: ok", p.stdout, f"{t.name}: {p.stdout}")

    def test_bad_input(self):
        for args, needle in ((["--size", "20000x10"], "16384"), (["--size", "banana"], "bad --size"),
                             (["--transparent", "--format", "jpeg"], "JPEG has no transparency")):
            p = self.run_atelier("render", self.dir / "seeded.html", *args)
            self.assertEqual(p.returncode, 2)
            self.assertIn(needle, p.stderr)

    def test_routes_are_enforced(self):
        three = ROOT / "templates" / "three.html"
        for scene, route, needle in ((self.dir / "seeded.html", "three", "route three needs a three.js scene"),
                                     (three, "2d", "imports three.js")):
            p = self.run_atelier("render", scene, "--route", route, "--size", "320x180", "-o", self.dir / "x.png")
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertIn(needle, p.stderr)
        for scene, route in ((self.dir / "seeded.html", "2d"), (three, "three")):
            p = self.run_atelier("render", scene, "--route", route, "--size", "320x180", "-o", self.dir / f"{route}.png")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("checks: ok", p.stdout)

    def test_html_text_on_three_route_is_flagged(self):
        html = (ROOT / "templates" / "three.html").read_text().replace(
            "</body>", '<h1 style="position:fixed;top:10px;left:10px;color:#fff">Hello</h1></body>')
        self.assertIn("Hello", html)
        p = self.run_atelier("render", self.scene("t.html", html), "--route", "three", "--size", "480x270",
                             "-o", self.dir / "t.png")
        self.assertIn("page shows HTML text", p.stdout + p.stderr)

    def test_analyze_reference(self):
        self.run_atelier("render", self.dir / "seeded.html", "--size", "320x180", "-o", self.dir / "ref.png")
        p = self.run_atelier("analyze", self.dir / "ref.png", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("palette", p.stdout)
        data = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertEqual((data["w"], data["h"]), (320, 180))
        self.assertTrue(data["palette"][0]["hex"].startswith("#"))
        self.assertNotEqual(self.run_atelier("analyze", self.dir / "nope.png").returncode, 0)

    def test_default_out_dir(self):
        out = self.dir / "prod"
        p = subprocess.run([sys.executable, str(SCRIPT), "render", str(self.dir / "seeded.html"), "--size", "64x64"],
                           capture_output=True, text=True, timeout=180, cwd=self.dir,
                           env={**__import__("os").environ, "ATELIER_OUT_DIR": str(out)})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(list(out.glob("*.png"))), 1, p.stdout)

    def test_new_copies_template_once(self):
        dest = self.dir / "mine.html"
        p = self.run_atelier("new", "three", dest)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(dest.read_text(), (ROOT / "templates" / "three.html").read_text())
        p = self.run_atelier("new", "three", dest)
        self.assertEqual(p.returncode, 2)


import sculpt  # noqa: E402

HAS_3D = not sculpt.missing() and not sculpt.missing(still=True)
WATCH = ROOT / "tests" / "fixtures" / "watch.sculta"


def lit_share(path):
    """Share of pixels that differ from the top-left colour. Pure stdlib PNG decode."""
    import zlib
    data = Path(path).read_bytes()
    w, h, depth, ctype = struct.unpack(">IIBB", data[16:26])
    idat, i = b"", 8
    while i < len(data):
        n, kind = struct.unpack(">I4s", data[i:i + 8])
        if kind == b"IDAT":
            idat += data[i + 8:i + 8 + n]
        i += 12 + n
    raw, bpp = zlib.decompress(idat), {2: 3, 6: 4}[ctype]
    stride, prev, rows = w * bpp, bytearray(w * bpp), []
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b, c = prev[x], prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line); prev = line
    bg = rows[0][:3]
    diff = sum(1 for r in rows for x in range(0, stride, bpp) if sum(abs(r[x + k] - bg[k]) for k in range(3)) > 30)
    return diff / (w * h)


class SculptMissingTest(unittest.TestCase):
    def test_missing_engines_fail_clearly(self):
        env = dict(__import__("os").environ, STACK_REPOS="/nonexistent", ATELIER_CACHE=tempfile.mkdtemp())
        p = subprocess.run([sys.executable, str(SCRIPT), "sculpt", WATCH, "-o", "/tmp/never.glb"],
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("missing", p.stderr)
        self.assertIn("git clone", p.stderr)
        self.assertFalse(Path("/tmp/never.glb").exists())


@unittest.skipUnless(HAS_CHROME and HAS_3D, "needs Chrome and the Sculta engines (STACK_REPOS)")
class Sculta3DTest(unittest.TestCase):
    """End to end: Sculta watch -> GLB -> three.js (PNG, JPEG, transparent, custom size) and Jolteon."""
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.glb = self.dir / "watch.glb"
        p = self.run_atelier("sculpt", WATCH, "-o", self.glb)
        self.assertEqual(p.returncode, 0, p.stderr)
        scene = (ROOT / "templates" / "sculta.html").read_text().replace('"model.glb"', '"watch.glb"')
        (self.dir / "watch.html").write_text(scene)
        (self.dir / "clear.html").write_text(scene.replace('background: "#16171b"', "background: null"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    run_atelier = AtelierTest.run_atelier

    def test_glb_is_real(self):
        data = self.glb.read_bytes()
        self.assertEqual(data[:4], b"glTF")
        self.assertGreater(len(data), 10_000)

    def test_three_js_png_jpeg_transparent(self):
        for args, out in ((["--size", "640x360"], "a.png"), (["--size", "300x500", "--format", "jpeg"], "b.jpg"),
                          (["--size", "400x400", "--transparent"], "c.png")):
            src = "clear.html" if "--transparent" in args else "watch.html"
            p = self.run_atelier("render", self.dir / src, *args, "-o", self.dir / out)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("checks: ok", p.stdout)
        self.assertEqual(png_info(self.dir / "a.png")[:2], (640, 360))
        self.assertEqual(png_info(self.dir / "c.png")[2], 6)
        self.assertEqual((self.dir / "b.jpg").read_bytes()[:2], b"\xff\xd8")
        self.assertGreater(lit_share(self.dir / "a.png"), 0.03, "model not visible")

    def test_jolteon_render(self):
        p = self.run_atelier("render3d", self.glb, "--size", "320x180", "-o", self.dir / "j.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(png_info(self.dir / "j.png")[:2], (320, 180))
        self.assertGreater(lit_share(self.dir / "j.png"), 0.01, "model not visible")


    def test_jolteon_title(self):
        p = self.run_atelier("render3d", self.glb, "--size", "480x270", "--title", "Chronos One",
                             "--kicker", "Titanium", "-o", self.dir / "t.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("checks: ok", p.stdout)
        self.assertEqual(png_info(self.dir / "t.png")[:2], (480, 270))


class OfflineTest(unittest.TestCase):
    def test_lib_paths_cannot_escape(self):
        h = atelier.Handler.__new__(atelier.Handler)
        h.directory = "/tmp"
        self.assertEqual(h.translate_path("/_atelier/../scripts/atelier.py"), str(atelier.LIB / "__nope__"))
        self.assertTrue(h.translate_path("/_atelier/atelier.js").endswith("lib/atelier.js"))

    def test_size_parsing(self):
        self.assertEqual(atelier.parse_size("youtube-thumbnail"), (1280, 720))
        self.assertEqual(atelier.parse_size("640X480"), (640, 480))


if __name__ == "__main__":
    unittest.main(verbosity=2)
