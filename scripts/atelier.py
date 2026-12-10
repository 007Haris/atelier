#!/usr/bin/env python3
"""Atelier: make 2D and 3D images from code in Claude Code.

Python 3.8+ standard library plus Chrome or Chromium. No API keys, no npm, no internet.
A scene is one HTML file (canvas, SVG, HTML/CSS or three.js) that defines
window.atelier.render({w, h, seed, t, scale}). Atelier opens it in headless Chrome at the
exact size and saves PNG, JPEG or WebP, and, with --keep-source, a JSON sidecar holding the source and settings.

  render   scene.html -> image(s), with checks for errors, blank output and cut-off text
           (--route 2d|three refuses a scene that mixes routes)
  sculpt   model.sculta -> model.glb with Sculta, for the `sculta` three.js template (optional engines)
  render3d model.sculta|.glb -> image rendered by Jolteon: fast engine or path tracer (optional engines)
  analyze  image file or URL -> palette, light, contrast and shape of a reference image
  new      copy a starter template (canvas2d, svg, poster, three, isometric, sculta)
  presets  list size presets
  doctor   show the Chrome, three.js and 3D engines Atelier will use
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # sculpt.py sits next to this script
import argparse
import base64
import datetime
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "lib"
TEMPLATES = ROOT / "templates"
MAX_SIDE = 16384  # Chrome's largest texture; screenshots beyond this fail or come back blank
PRESETS = {
    "youtube-thumbnail": (1280, 720), "og-image": (1200, 630), "twitter-post": (1600, 900),
    "instagram-post": (1080, 1080), "instagram-portrait": (1080, 1350), "story": (1080, 1920),
    "tiktok": (1080, 1920), "pinterest": (1000, 1500), "linkedin-banner": (1584, 396),
    "youtube-banner": (2560, 1440), "hd": (1920, 1080), "4k": (3840, 2160),
    "desktop-wallpaper": (3840, 2160), "phone-wallpaper": (1170, 2532), "square": (2048, 2048),
    "icon": (1024, 1024), "logo": (1024, 1024), "favicon": (512, 512), "avatar": (800, 800),
    "a4": (2480, 3508), "a4-landscape": (3508, 2480), "letter": (2550, 3300),
    "poster": (3600, 5400), "slide": (1920, 1080),
}
OUT_DIR = Path(os.environ.get("ATELIER_OUT_DIR") or Path.home() / "Atelier-Production").expanduser()
ROUTES = ("2d", "three", "sculpta", "sculpta-pt")
FORMATS = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}
EXT = {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}


def die(msg, code=1):
    print(f"atelier: {msg}", file=sys.stderr)
    sys.exit(code)


def warn(msg):
    print(f"atelier: warning: {msg}", file=sys.stderr)


def lowprio():
    """Child processes run at nice 10 so the desktop stays responsive while rendering."""
    if hasattr(os, "nice"):
        os.nice(10)


def cpu_temp():
    """Hottest thermal zone in degrees C, or None where the OS doesn't expose it (macOS, Windows)."""
    temps = []
    for z in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            temps.append(int(z.read_text()) / 1000)
        except (OSError, ValueError):
            pass
    return max(temps) if temps else None


def cool_down(hot=None):
    """Pause before starting heavy work while the CPU is above ATELIER_MAX_TEMP (85 C), until it drops 10 C."""
    hot = hot or float(os.environ.get("ATELIER_MAX_TEMP", 85))
    t = cpu_temp()
    if t is None or t < hot:
        return
    print(f"atelier: CPU at {t:.0f} C, pausing until it cools", file=sys.stderr, flush=True)
    while (t := cpu_temp()) is not None and t > hot - 10:
        time.sleep(3)


def sidecar(image):
    """x.png -> x.png.json (named after the full file name so x.png and x.jpg never share one)."""
    return image.with_name(image.name + ".json")


def unique(path):
    """Never overwrite: a taken name gets -2, -3, ... (checked for the image and its .json)."""
    path = Path(path)
    for k in range(1, 10000):
        p = path if k == 1 else path.with_name(f"{path.stem}-{k}{path.suffix}")
        if not p.exists() and not sidecar(p).exists():
            return p
    die(f"no free file name for {path}")


def http(url, data=None, headers=None, timeout=600):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        die(f"HTTP {e.code} from {url.split('?')[0]}: {e.read().decode('utf-8', 'replace')[:2000]}")
    except urllib.error.URLError as e:
        die(f"cannot reach {url.split('?')[0]}: {e.reason}")



# ---------------------------------------------------------------- Chrome DevTools (minimal WebSocket client)

class WS:
    def __init__(self, url):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port), timeout=float(os.environ.get("ATELIER_TIMEOUT", 120)))
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            chunk = self.s.recv(4096)
            if not chunk:
                die("Chrome closed the DevTools connection during handshake")
            self.buf += chunk
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            die(f"DevTools handshake failed: {head[:200]!r}")

    def _read(self, n):
        parts, have = [self.buf], len(self.buf)
        while have < n:
            chunk = self.s.recv(min(1 << 20, max(65536, n - have)))
            if not chunk:
                die("Chrome closed the DevTools connection (did the page crash?)")
            parts.append(chunk)
            have += len(chunk)
        data = b"".join(parts)
        self.buf = data[n:]
        return data[:n]

    def send(self, text):
        data = text.encode()
        n = len(data)
        head = bytearray([0x81])
        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        body = (int.from_bytes(data, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
        self.s.sendall(bytes(head) + mask + body)

    def recv(self):
        parts = []
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            payload = self._read(n)
            if mask:
                payload = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
            op = b0 & 0x0F
            if op == 8:
                die("Chrome closed the DevTools connection")
            if op >= 8:
                continue
            parts.append(payload)
            if b0 & 0x80:
                return b"".join(parts).decode("utf-8", "replace")


def find_chrome():
    env = os.environ.get("ATELIER_CHROME")
    if env:
        return env
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge"):
        if shutil.which(name):
            return shutil.which(name)
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if os.path.exists(p):
            return p
    die("Chrome or Chromium not found. Install it or set ATELIER_CHROME to its path.", 2)


class Chrome:
    def __init__(self, w, h):
        self.dir = tempfile.mkdtemp(prefix="atelier-chrome-")
        # WebGL on the integrated GPU (Mesa) unless ATELIER_GPU=0; the env pins Mesa so a discrete NVIDIA GPU stays off
        gpu = ["--enable-gpu", "--use-angle=gl", "--ignore-gpu-blocklist"] if os.environ.get("ATELIER_GPU", "1") != "0" \
            else ["--enable-unsafe-swiftshader"]
        env = {**os.environ, "DRI_PRIME": "0", "__NV_PRIME_RENDER_OFFLOAD": "0", "__GLX_VENDOR_LIBRARY_NAME": "mesa"}
        self.proc = subprocess.Popen(
            [find_chrome(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.dir}",
             "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--mute-audio", *gpu,
             "--disable-background-timer-throttling",
             "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
             f"--window-size={max(w, 800)},{max(h, 600)}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
            preexec_fn=lowprio if os.name == "posix" else None)
        self.errors, self.n = [], 0
        port_file, deadline = Path(self.dir) / "DevToolsActivePort", time.time() + 30
        try:
            while not (port_file.exists() and port_file.read_text().strip()):
                if self.proc.poll() is not None:
                    die(f"Chrome exited at startup (code {self.proc.returncode})")
                if time.time() > deadline:
                    die("Chrome did not start within 30s")
                time.sleep(0.1)
            port = port_file.read_text().split()[0]
            for _ in range(50):
                pages = json.loads(http(f"http://127.0.0.1:{port}/json/list", timeout=10))
                page = next((p for p in pages if p.get("type") == "page"), None)
                if page:
                    break
                time.sleep(0.1)
            else:
                die("Chrome started without a page")
            self.ws = WS(page["webSocketDebuggerUrl"])
        except BaseException:
            self.close()
            raise

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    die(f"DevTools {method} failed: {m['error'].get('message')}")
                return m.get("result", {})
            ev, p = m.get("method"), m.get("params", {})
            if ev == "Runtime.exceptionThrown":
                d = p.get("exceptionDetails", {})
                self.errors.append((d.get("exception") or {}).get("description") or d.get("text", ""))
            elif ev == "Runtime.consoleAPICalled" and p.get("type") == "error":
                self.errors.append(" ".join(str(x.get("value", x.get("description", ""))) for x in p.get("args", [])))
            elif (ev == "Log.entryAdded" and p.get("entry", {}).get("level") == "error"
                  and not p["entry"].get("url", "").endswith("/favicon.ico")):
                e = p["entry"]
                self.errors.append(f"{e.get('text', '')} {e.get('url', '')}".strip())

    def eval(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            die("scene error: " + ((d.get("exception") or {}).get("description") or d.get("text", "")))
        return r.get("result", {}).get("value")

    def page_errors(self):
        return ("\npage errors:\n  " + "\n  ".join(self.errors[-10:])) if self.errors else ""

    def close(self):
        try:
            self.proc.terminate()
            self.proc.wait(10)
        except Exception:
            self.proc.kill()
        shutil.rmtree(self.dir, ignore_errors=True)




class Handler(SimpleHTTPRequestHandler):
    """Serves the scene's folder, /_atelier/ from the skill's lib/, and /_out/N for checking renders."""
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".json": "application/json",
                      ".svg": "image/svg+xml"}
    outputs = {}

    def translate_path(self, path):
        p = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        if p.startswith("/_atelier/"):
            target = (LIB / p[len("/_atelier/"):]).resolve()
            return str(target) if LIB in target.parents else str(LIB / "__nope__")
        if p.startswith("/_out/"):
            return str(self.outputs.get(p[len("/_out/"):], LIB / "__nope__"))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


# Runs in the page after the screenshot: fetches the saved image back and measures it.
ANALYZE = """(async (url) => {
  const bmp = await createImageBitmap(await (await fetch(url)).blob());
  const W = bmp.width, H = bmp.height, s = 96;
  const c = new OffscreenCanvas(s, s), x = c.getContext('2d', {willReadFrequently: true});
  x.drawImage(bmp, 0, 0, s, s);
  const d = x.getImageData(0, 0, s, s).data;
  let aMax = 0, n = 0, sum = 0, sum2 = 0, lo = [255,255,255], hi = [0,0,0];
  const cols = new Set();
  for (let i = 0; i < d.length; i += 4) {
    const a = d[i+3]; aMax = Math.max(aMax, a);
    if (a < 8) continue;
    n++;
    const L = 0.2126*d[i] + 0.7152*d[i+1] + 0.0722*d[i+2];
    sum += L; sum2 += L*L;
    for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], d[i+k]); hi[k] = Math.max(hi[k], d[i+k]); }
    cols.add((d[i]>>4)<<8 | (d[i+1]>>4)<<4 | (d[i+2]>>4));
  }
  const mean = n ? sum/n : 0;
  return {w: W, h: H, alphaMax: aMax, opaqueShare: n/(s*s), mean: Math.round(mean),
          spread: Math.round(Math.sqrt(Math.max(0, n ? sum2/n - mean*mean : 0))),
          range: Math.max(hi[0]-lo[0], hi[1]-lo[1], hi[2]-lo[2]), colours: cols.size};
})"""

# Finds text that is cut off by the image edge, and pages bigger than the image.
OVERFLOW = """(() => {
  const W = innerWidth, H = innerHeight, out = [], de = document.documentElement;
  if (de.scrollWidth > W + 1 || de.scrollHeight > H + 1)
    out.push(`page is ${de.scrollWidth}x${de.scrollHeight} but the image is ${W}x${H}: content past the edge is lost (set body margin:0, overflow:hidden?)`);
  const walker = document.createTreeWalker(document.body || de, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode() && out.length < 6) {
    const node = walker.currentNode, el = node.parentElement;
    if (!el || seen.has(el) || !node.textContent.trim() || ['SCRIPT','STYLE'].includes(el.tagName)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const r = range.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if (r.left < -1 || r.top < -1 || r.right > W + 1 || r.bottom > H + 1)
      out.push(`text cut off at the edge: "${node.textContent.trim().slice(0, 40)}" at ${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}`);
    else if (el.scrollWidth > el.clientWidth + 1 && /hidden|clip/.test(cs.overflowX + cs.overflow))
      out.push(`text clipped by its box: "${node.textContent.trim().slice(0, 40)}"`);
  }
  return out;
})()"""


# Visible HTML text on the page (the three route draws all text in WebGL).
DOM_TEXT = """(() => {
  const w = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT), out = [];
  while (w.nextNode() && out.length < 3) {
    const n = w.currentNode, el = n.parentElement;
    if (!el || !n.textContent.trim() || ['SCRIPT','STYLE','TITLE'].includes(el.tagName)) continue;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0 && r.width && r.height)
      out.push(n.textContent.trim().slice(0, 40));
  }
  return out;
})()"""

# Reference analysis: palette (shares), brightness, contrast, saturation, warmth, where the detail sits.
PALETTE = """(async (url) => {
  const bmp = await createImageBitmap(await (await fetch(url)).blob());
  const s = 128, c = new OffscreenCanvas(s, s), x = c.getContext('2d', {willReadFrequently: true});
  x.drawImage(bmp, 0, 0, s, s);
  const d = x.getImageData(0, 0, s, s).data, bins = new Map(), L = new Float32Array(s * s);
  let sum = 0, sat = 0, warm = 0, n = 0;
  for (let i = 0, p = 0; i < d.length; i += 4, p++) {
    const r = d[i], g = d[i+1], b = d[i+2], mx = Math.max(r, g, b), mn = Math.min(r, g, b);
    L[p] = 0.2126*r + 0.7152*g + 0.0722*b; sum += L[p]; n++;
    sat += mx ? (mx - mn) / mx : 0; warm += (r - b) / 255;
    const k = (r >> 5) << 6 | (g >> 5) << 3 | (b >> 5), e = bins.get(k) || [0, 0, 0, 0];
    e[0]++; e[1] += r; e[2] += g; e[3] += b; bins.set(k, e);
  }
  const mean = sum / n;
  let v = 0; for (const l of L) v += (l - mean) ** 2;
  const sorted = [...L].sort((a, b) => a - b), q = (f) => sorted[Math.floor(f * (n - 1))];
  const hx = (v) => Math.round(v).toString(16).padStart(2, '0');
  const pal = [...bins.values()].sort((a, b) => b[0] - a[0]).slice(0, 8)
    .map(e => ({hex: '#' + hx(e[1]/e[0]) + hx(e[2]/e[0]) + hx(e[3]/e[0]), share: +(e[0] / n).toFixed(3)}));
  const g3 = Array.from({length: 9}, () => 0);
  for (let y = 1; y < s - 1; y++) for (let xx = 1; xx < s - 1; xx++) {
    const p = y * s + xx, e = Math.abs(L[p+1] - L[p-1]) + Math.abs(L[p+s] - L[p-s]);
    g3[Math.min(2, Math.floor(y * 3 / s)) * 3 + Math.min(2, Math.floor(xx * 3 / s))] += e;
  }
  const tot = g3.reduce((a, b) => a + b, 0) || 1;
  return {w: bmp.width, h: bmp.height, mean: Math.round(mean), contrast: Math.round(Math.sqrt(v / n)),
          shadows: Math.round(q(0.05)), highlights: Math.round(q(0.95)), saturation: +(sat / n).toFixed(2),
          warmth: +(warm / n).toFixed(2), palette: pal, detail: g3.map(e => +(e / tot).toFixed(2))};
})"""


def parse_size(text):
    text = text.strip().lower()
    if text in PRESETS:
        return PRESETS[text]
    m = re.fullmatch(r"(\d+)\s*[x×]\s*(\d+)", text)
    if not m:
        die(f"bad --size {text!r}: use WIDTHxHEIGHT (e.g. 1920x1080) or a preset ({', '.join(PRESETS)})", 2)
    return int(m.group(1)), int(m.group(2))


def problems_from(stats, transparent):
    p = []
    if stats["alphaMax"] < 8:
        p.append("image is fully transparent: nothing was drawn")
    elif stats["opaqueShare"] < 0.98:
        pass  # shapes on a transparent background: one colour is fine (silhouettes, icons)
    elif stats["range"] <= 6:
        p.append(f"image is one flat colour (mean brightness {stats['mean']}): the scene probably drew nothing")
    elif stats["colours"] <= 2 and stats["spread"] < 4:
        p.append("image is almost one colour: check the scene drew what you expected")
    if transparent and stats["opaqueShare"] > 0.999:
        p.append("asked for a transparent background but the image is fully opaque (the scene paints a background)")
    return p


def route_problems(source, route):
    """Static half of the route check: which engine the scene's source uses."""
    three = bool(re.search(r"""from\s*["'](three|/_atelier/three/)|"three"\s*:""", source))
    if route == "2d" and three:
        return ["route 2d uses Canvas 2D, SVG and HTML/CSS only, but this scene imports three.js (use --route three)"]
    if route == "three" and not three:
        return ["route three needs a three.js scene, but this one does not import three.js"]
    return []


def render(scene, jobs, w, h, scale, fmt, quality, transparent, timeout, route=None, keep_source=False):
    """jobs: list of (out_path, seed, t). Renders each, returns a list of result dicts."""
    scene = Path(scene).resolve()
    if not scene.is_file():
        die(f"no such scene: {scene}", 2)
    source = scene.read_text("utf-8", "replace")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(scene.parent)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    chrome = Chrome(w, h)
    results = []
    try:
        for domain in ("Runtime", "Log", "Page"):
            chrome.call(f"{domain}.enable")
        chrome.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)
        if transparent:
            chrome.call("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
        for i, (out, seed, t) in enumerate(jobs):
            chrome.errors = []
            params = {"w": w, "h": h, "seed": seed, "t": t, "scale": scale}
            q = urllib.parse.urlencode(params)
            chrome.call("Page.navigate", url=f"http://127.0.0.1:{srv.server_port}/{urllib.parse.quote(scene.name)}?{q}")
            deadline = time.time() + timeout
            while not chrome.eval("document.readyState === 'complete' && "
                                  "typeof (window.atelier || {}).render === 'function'"):
                if time.time() > deadline:
                    die(f"{scene.name} never defined window.atelier.render() within {timeout:g}s{chrome.page_errors()}")
                time.sleep(0.1)
            chrome.eval(f"Promise.resolve(window.atelier.render({json.dumps(params)}))"
                        ".then(() => document.fonts.ready)"
                        ".then(() => Promise.all([...document.images].map(i => i.decode().catch(() => {}))))"
                        ".then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))))")
            cut = chrome.eval(OVERFLOW) or []
            if route == "three":
                cut += [f"route three draws text in WebGL (overlay/textPlane), but the page shows HTML text: \"{t}\""
                        for t in chrome.eval(DOM_TEXT) or []]
            shot = {"format": fmt, "fromSurface": True}
            if fmt != "png":
                shot["quality"] = quality
            data = base64.b64decode(chrome.call("Page.captureScreenshot", **shot)["data"])
            out.parent.mkdir(parents=True, exist_ok=True)
            part = out.with_name(out.name + ".part")
            part.write_bytes(data)
            part.replace(out)
            Handler.outputs[str(i)] = out
            stats = chrome.eval(f"{ANALYZE}('/_out/{i}')")
            problems = [f"page error: {e}" for e in dict.fromkeys(chrome.errors)]
            problems += problems_from(stats, transparent) + cut
            if (stats["w"], stats["h"]) != (round(w * scale), round(h * scale)):
                problems.append(f"image is {stats['w']}x{stats['h']}, expected {round(w * scale)}x{round(h * scale)}")
            meta = {"image": out.name, "scene": str(scene), "size": [w, h], "scale": scale,
                    "pixels": [stats["w"], stats["h"]], "seed": seed, "t": t, "format": fmt,
                    "transparent": transparent, "route": route, "created": datetime.datetime.now().isoformat(timespec="seconds"),
                    "problems": problems, "source": source}
            if keep_source:
                sidecar(out).write_text(json.dumps(meta, indent=2))
            results.append({"out": out, "pixels": (stats["w"], stats["h"]), "bytes": len(data), "seed": seed,
                            "t": t, "problems": problems})
    finally:
        chrome.close()
        srv.shutdown()
        srv.server_close()
    return results


def cmd_render(a):
    w, h = parse_size(a.size)
    scale = a.scale
    if not 0.25 <= scale <= 8:
        die("--scale must be between 0.25 and 8", 2)
    pw, ph = round(w * scale), round(h * scale)
    if min(w, h) < 1 or max(pw, ph) > MAX_SIDE:
        die(f"{pw}x{ph} px is outside 1..{MAX_SIDE} per side (Chrome's limit). "
            f"Render smaller, or split a huge print into tiles.", 2)
    if pw * ph > 120_000_000:
        warn(f"{pw}x{ph} is {pw * ph / 1e6:.0f} megapixels: this may be slow or run out of GPU memory")
    fmt = a.format
    if a.out and Path(a.out).suffix.lower() in FORMATS:
        fmt = fmt or FORMATS[Path(a.out).suffix.lower()]
    fmt = fmt or "png"
    if fmt == "jpeg" and a.transparent:
        die("JPEG has no transparency: use --format png or webp with --transparent", 2)
    seeds = [a.seed + k for k in range(a.variations)]
    times = [float(x) for x in a.at.split(",")] if a.at else [0.0]
    scene = Path(a.scene)
    if a.out:
        base = Path(a.out)
        base = base.with_suffix(EXT[fmt]) if base.suffix.lower() not in FORMATS else base
    else:
        base = Path(a.out_dir or OUT_DIR).expanduser() / (scene.stem + EXT[fmt])
    route = getattr(a, "route", None)
    if route in ("sculpta", "sculpta-pt"):
        die(f"route {route} renders with `render3d` (Jolteon), not `render`", 2)
    if route and Path(a.scene).is_file():
        bad = route_problems(Path(a.scene).read_text("utf-8", "replace"), route)
        if bad:
            die(bad[0], 2)
    jobs = []
    for s in seeds:
        for t in times:
            tag = (f"-s{s}" if len(seeds) > 1 else "") + (f"-t{t:g}" if len(times) > 1 else "")
            out = unique(base.with_name(base.stem + tag + base.suffix))
            jobs.append((out.resolve(), s, t))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.touch()  # reserve the name so the next job in this run can't take it
    try:
        results = render(scene, jobs, w, h, scale, fmt, a.quality, a.transparent, a.timeout, route,
                         getattr(a, "keep_source", False))
    except BaseException:
        for out, _, _ in jobs:
            if out.exists() and out.stat().st_size == 0:
                out.unlink()
        raise
    bad = 0
    for r in results:
        extra = (f"  seed {r['seed']}" if len(seeds) > 1 else "") + (f"  t={r['t']:g}" if len(times) > 1 else "")
        print(f"{r['out']}  {r['pixels'][0]}x{r['pixels'][1]}  {r['bytes'] // 1024} KB{extra}")
        for p in r["problems"]:
            print(f"  ! {p}")
        bad += bool(r["problems"])
    print("checks: ok" if not bad else f"checks: {bad} image(s) with problems (listed above). Fix the scene and re-render.")
    return 3 if bad and a.strict else 0


def html_escape(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def cmd_analyze(a):
    """Measure a reference image (file or URL): palette, light, contrast, warmth and where the detail sits."""
    src, tmp = a.image, None
    try:
        if re.match(r"https?://", src):
            tmp = tempfile.mkdtemp(prefix="atelier-ref-")
            name = re.sub(r"[^\w.-]", "_", Path(urllib.parse.urlsplit(src).path).name) or "ref"
            path = Path(tmp) / name
            path.write_bytes(http(src, headers={"User-Agent": "Mozilla/5.0"}, timeout=60))
        else:
            path = Path(src).expanduser().resolve()
            if not path.is_file():
                die(f"no such image: {src}", 2)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(path.parent)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        chrome = Chrome(800, 600)
        try:
            chrome.call("Runtime.enable")
            chrome.call("Page.enable")
            chrome.call("Page.navigate", url=f"http://127.0.0.1:{srv.server_port}/")
            deadline = time.time() + 30
            while chrome.eval("document.readyState") != "complete":
                if time.time() > deadline:
                    die("analysis page did not load")
                time.sleep(0.1)
            st = chrome.eval(f"{PALETTE}('/{urllib.parse.quote(path.name)}')")
        finally:
            chrome.close()
            srv.shutdown()
            srv.server_close()
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)   # downloaded references never stay behind
    if not st:
        die(f"could not read {src} as an image")
    w, h = st["w"], st["h"]
    tone = "dark/low-key" if st["mean"] < 85 else "bright/high-key" if st["mean"] > 170 else "mid-key"
    con = "high" if st["contrast"] > 65 else "low/soft" if st["contrast"] < 35 else "medium"
    sat = "muted" if st["saturation"] < 0.2 else "vivid" if st["saturation"] > 0.5 else "moderate"
    warm = "warm" if st["warmth"] > 0.06 else "cool" if st["warmth"] < -0.06 else "neutral"
    names = ["top-left", "top", "top-right", "left", "centre", "right", "bottom-left", "bottom", "bottom-right"]
    busiest = sorted(range(9), key=lambda i: -st["detail"][i])[:2]
    print(f"{src}\n  size {w}x{h} (aspect {w / h:.3f})")
    print(f"  light {tone}: mean {st['mean']}, shadows {st['shadows']}, highlights {st['highlights']}")
    print(f"  contrast {con} ({st['contrast']}), colour {sat} ({st['saturation']}), {warm} ({st['warmth']:+})")
    print("  palette " + "  ".join(f"{p['hex']} {p['share'] * 100:.0f}%" for p in st["palette"]))
    print(f"  detail sits {names[busiest[0]]} and {names[busiest[1]]} "
          f"(3x3 grid {' '.join(f'{v:.2f}' for v in st['detail'])}); quiet areas are where text fits")
    if a.json:
        print(json.dumps(st))


def cmd_new(a):
    src = TEMPLATES / f"{a.template}.html"
    if not src.is_file():
        die(f"no template {a.template!r}. Templates: {', '.join(sorted(p.stem for p in TEMPLATES.glob('*.html')))}", 2)
    dest = Path(a.dest)
    if dest.suffix != ".html":
        dest = dest / f"{a.template}.html" if dest.is_dir() else dest.with_suffix(".html")
    if dest.exists():
        die(f"{dest} already exists (Atelier never overwrites)", 2)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    print(dest)


def cmd_presets(a):
    for k, (w, h) in PRESETS.items():
        print(f"{k:20} {w}x{h}")


def cmd_doctor(a):
    path = find_chrome()
    ver = subprocess.run([path, "--version"], capture_output=True, text=True).stdout.strip()
    three = re.search(r"REVISION = '(\d+)'", (LIB / "three" / "three.core.js").read_text())
    print(f"chrome: {path} ({ver or 'version unknown'}), "
          f"{'Intel/Mesa GPU' if os.environ.get('ATELIER_GPU', '1') != '0' else 'software (ATELIER_GPU=0)'}")
    print(f"output: {OUT_DIR}")
    print(f"three.js: r{three.group(1) if three else '?'} bundled at {LIB / 'three'}")
    print(f"templates: {', '.join(sorted(p.stem for p in TEMPLATES.glob('*.html')))}")
    import sculpt
    gone, still = sculpt.missing(), sculpt.missing(still=True)
    print(f"sculta 3D: {sculpt.REPOS} -> sculpt {'ready' if not gone else 'missing ' + ', '.join(gone)}, "
          f"render3d {'ready' if not still else 'missing ' + ', '.join(still)}")
    if still:
        print(sculpt.INSTALL)


def cmd_sculpt(a):
    import sculpt
    src = Path(a.model)
    if not src.is_file():
        die(f"no such model: {src}", 2)
    sculpt.ready_or_die(die)
    t0 = time.time()
    try:
        out = sculpt.glb(src, a.out, a.condition)
    except Exception as e:
        die(f"sculta failed on {src}:\n{str(e).strip()[-1500:]}")
    print(f"{out}  ({out.stat().st_size // 1024} KB, {time.time() - t0:.1f}s)")


def cmd_render3d(a):
    import sculpt
    src = Path(a.model)
    if not src.is_file() or src.suffix not in (".sculta", ".glb"):
        die(f"render3d needs a .sculta or .glb file, got {src}", 2)
    if a.transparent:
        die("Jolteon stills have a backdrop: for a transparent image use the `sculta` template with `render`", 2)
    sculpt.ready_or_die(die, still=True)
    w, h = parse_size(a.size)
    pw, ph = round(w * a.scale), round(h * a.scale)
    with tempfile.TemporaryDirectory(prefix="atelier-3d-") as tmp:
        cool_down()
        t0 = time.time()
        try:
            sculpt.still(src, Path(tmp) / "hero.png", pw, ph, a.engine, a.spp, a.az, a.el, a.fov, a.fill,
                         lights=a.lights, note=warn)
        except Exception as e:
            die(f"jolteon failed on {src}:\n{str(e).strip()[-1500:]}")
        print(f"jolteon {a.engine}: {pw}x{ph} in {time.time() - t0:.1f}s")
        # pass the still through the normal render: formats and checks work as for any scene
        # text is burned in by one fixed treatment (Montserrat, bottom-left), the same on both Sculpta routes
        text = ""
        if a.title or a.kicker:
            m = f"min({w}px,{h}px)"
            text = (f'<div style="position:fixed;left:calc({m}*.06);right:calc({m}*.06);bottom:calc({m}*.06);'
                    f"color:{a.ink};font-family:Montserrat,'Helvetica Neue',Arial,sans-serif\">"
                    f'<div style="font-weight:600;font-size:calc({m}*.022);line-height:1.2;letter-spacing:.12em;text-transform:uppercase;'
                    f'opacity:.75;margin-bottom:calc({m}*.02)">{html_escape(a.kicker or "")}</div>'
                    f'<div style="font-weight:800;font-size:calc({m}*.065);line-height:1.05;letter-spacing:-.02em">{html_escape(a.title or "")}</div></div>')
        (Path(tmp) / "scene.html").write_text(
            '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden}'
            'img{display:block;width:100vw;height:100vh}</style><img src="hero.png">' + text +
            '<script>window.atelier={render(){return document.images[0].decode()}}</script>')
        a.scene, a.seed, a.variations, a.at = str(Path(tmp) / "scene.html"), 1, 1, None
        a.route = None
        return cmd_render(a)


def main():
    ap = argparse.ArgumentParser(prog="atelier", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="scene.html -> image(s)")
    r.add_argument("scene")
    out_args(r)
    r.add_argument("--transparent", action="store_true", help="transparent background (PNG/WebP)")
    r.add_argument("--seed", type=int, default=1, help="passed to the scene; same seed, same image")
    r.add_argument("--variations", type=int, default=1, help="render N seeds: seed, seed+1, ...")
    r.add_argument("--at", help="comma-separated times in seconds for animated scenes, e.g. 0,1.5,3")
    r.add_argument("--route", choices=["2d", "three"], help="refuse a scene that mixes routes: 2d = no three.js, "
                   "three = three.js with all text in WebGL")
    s = sub.add_parser("sculpt", help="model.sculta -> model.glb (Sculta), for the `sculta` template")
    s.add_argument("model")
    s.add_argument("-o", "--out", help="GLB path (default: next to the model)")
    s.add_argument("--condition", action="store_true", help="Hullyeah mesh cleanup (drops glass transmission)")
    j = sub.add_parser("render3d", help="model.sculta|.glb -> image rendered by Jolteon")
    j.add_argument("model")
    out_args(j)
    j.add_argument("--transparent", action="store_true", help=argparse.SUPPRESS)
    j.add_argument("--engine", choices=["realtime", "fast", "pt"], default="fast",
                   help="fast (default, seconds) or pt: path tracer with real glass refraction (minutes)")
    j.add_argument("--spp", type=int, default=64, help="path-tracer samples per pixel (default 64)")
    j.add_argument("--az", type=float, default=30, help="camera azimuth in degrees (default 30)")
    j.add_argument("--el", type=float, default=22, help="camera elevation in degrees (default 22)")
    j.add_argument("--fov", type=float, default=36, help="field of view in degrees (default 36)")
    j.add_argument("--fill", type=float, default=0.62, help="share of the frame the model fills (default 0.62)")
    j.add_argument("--lights", help="Jolteon lighting/backdrop lines replacing the default studio (env, area_light, studio_cyclorama)")
    j.add_argument("--title", help="headline burned in bottom-left (Montserrat)")
    j.add_argument("--kicker", help="small uppercase line above the title")
    j.add_argument("--ink", default="#f2f2f2", help="text colour (default #f2f2f2)")
    z = sub.add_parser("analyze", help="reference image (file or URL) -> palette, light, contrast, layout")
    z.add_argument("image")
    z.add_argument("--json", action="store_true", help="also print the raw measurements as JSON")
    n = sub.add_parser("new", help="copy a starter template")
    n.add_argument("template")
    n.add_argument("dest")
    sub.add_parser("presets", help="list size presets")
    sub.add_parser("doctor", help="show the Chrome, three.js and 3D engines Atelier will use")
    a = ap.parse_args()
    if a.cmd == "render" and not 1 <= a.variations <= 64:
        die("--variations must be 1..64", 2)
    sys.exit({"render": cmd_render, "new": cmd_new, "presets": cmd_presets, "doctor": cmd_doctor,
              "sculpt": cmd_sculpt, "render3d": cmd_render3d, "analyze": cmd_analyze}[a.cmd](a) or 0)


def out_args(r):
    r.add_argument("--size", default="1920x1080", help="WIDTHxHEIGHT or a preset (see `presets`). Default 1920x1080")
    r.add_argument("--scale", type=float, default=1.0, help="pixel density: 2 renders 2x the pixels for print or retina")
    r.add_argument("--format", choices=["png", "jpeg", "webp"], help="default: from -o's extension, else png")
    r.add_argument("--quality", type=int, default=92, help="JPEG/WebP quality 1-100 (default 92)")
    r.add_argument("-o", "--out", help="output file (never overwritten; a taken name gets -2, -3)")
    r.add_argument("--out-dir", help="output folder (default $ATELIER_OUT_DIR or ~/Atelier-Production)")
    r.add_argument("--timeout", type=float, default=float(os.environ.get("ATELIER_TIMEOUT", 120)),
                   help="seconds to wait for the scene (default 120)")
    r.add_argument("--strict", action="store_true", help="exit 3 when checks find problems")
    r.add_argument("--keep-source", action="store_true",
                   help="also save <image>.json with the scene source and settings (off by default: only the image is kept)")


if __name__ == "__main__":
    main()
