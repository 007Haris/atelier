"""Sculta 3D for Atelier, on the wrong-nebula engines through Sculta's official rigid-stack coordinator.

Sculta models precise solid geometry (.sculta) and exports GLB. Atelier loads the GLB in a three.js scene
(template `sculta`), or Jolteon renders it as a still (`render3d`, fast engine or path tracer).
Engines are found in $STACK_REPOS, else ~/.atelier/3d-engines, else ~/.prism/3d-engines (shared with Prism).
"""
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

_HOME = Path.home()
REPOS = Path(os.environ.get("STACK_REPOS") or next(
    (p for p in (_HOME / ".atelier" / "3d-engines", _HOME / ".prism" / "3d-engines") if p.is_dir()),
    _HOME / ".atelier" / "3d-engines"))
STACK = REPOS / "sculta" / "examples" / "rigid-stack"
CACHE = Path(os.environ.get("ATELIER_CACHE", _HOME / ".cache" / "atelier")) / "glb"
NEED = {"sculta": "sculta-mcp"}                                  # sculpt (GLB for three.js)
NEED_STILL = {**NEED, "hullyeah": "hullyeah-mcp", "jolteon": "jolteon-mcp"}   # render3d (Jolteon stills)
INSTALL = f"""Sculta 3D needs the wrong-nebula engines in {REPOS} (or set STACK_REPOS). Install once (Rust, ~10 min):
  curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
  mkdir -p {REPOS} && cd {REPOS}
  for r in sculta hullyeah jolteon; do git clone --depth 1 https://github.com/wrong-nebula/$r; done
  for e in "sculta sculta-mcp" "hullyeah hullyeah-mcp" "jolteon jolteon-mcp"; do
    set -- $e; (cd $1 && nice cargo build --release -j 2 -p $2); done
Licences: Sculta GPL-3.0-or-later, Hullyeah MIT/Apache-2.0, Jolteon MIT. They run as separate
programs and are not bundled with Atelier."""


def missing(still=False):
    """Engines that are not installed, as a list of names (empty = ready)."""
    gone = [] if (STACK / "coordination.py").is_file() else ["sculta rigid-stack recipe"]
    for repo, binary in (NEED_STILL if still else NEED).items():
        if not ((REPOS / repo / "target" / "release" / binary).is_file() or shutil.which(binary)):
            gone.append(binary)
    return gone


def ready_or_die(die, still=False):
    gone = missing(still)
    if gone:
        die(f"Sculta 3D engines missing: {', '.join(gone)}\n{INSTALL}\n"
            "Without them, model the object directly in three.js (template `three`).", 2)


def _ops(work):
    os.environ["STACK_REPOS"] = str(REPOS)
    if str(STACK) not in sys.path:
        sys.path.insert(0, str(STACK))
    from coordination import Operations
    return Operations(work)


def glb(src, out=None, condition=False):
    """Build src (.sculta) into a GLB. Cached by source, so the same model is never rebuilt.
    condition=True runs Hullyeah mesh cleanup (it drops glass transmission). Returns the GLB path."""
    code = Path(src).read_text()
    key = hashlib.sha256(f"{condition}\n{code}".encode()).hexdigest()[:16]
    cached = CACHE / f"{key}.glb"
    if not (cached.is_file() and cached.stat().st_size):
        CACHE.mkdir(parents=True, exist_ok=True)
        goal = "visual" if condition else "cad"
        with tempfile.TemporaryDirectory(prefix="atelier-sculta-") as work:
            op = _ops(Path(work))
            try:
                r = op.execute_request("achieve", {"geometry": code, "goals": [goal]})
                tmp = cached.with_suffix(".part")
                shutil.copyfile(Path(work) / r["files"][goal], tmp)
                tmp.replace(cached)
            finally:
                op.close()
    out = Path(out) if out else Path(src).with_suffix(".glb")
    if out.resolve() != cached.resolve():
        shutil.copyfile(cached, out)
    return out


def still(src, out, w, h, engine="fast", spp=64, az=30, el=22, fov=36, fill=0.62, lights=None, note=print):
    """Render src (.sculta or .glb) with Jolteon to a PNG at w x h. engine: realtime | fast | pt (path tracer)."""
    src = Path(src)
    asset = glb(src, condition="transmission" not in src.read_text()) if src.suffix == ".sculta" else src
    with tempfile.TemporaryDirectory(prefix="atelier-jolteon-") as work:
        op = _ops(Path(work))
        try:
            from stack import LIGHTS
            j = op.client("jolteon")
            extra = f',spp={int(spp)},denoise="atrous"' if engine == "pt" else ""
            setup = (f'import("{asset.resolve()}",as="stack-visual")\ncamera(fov={fov}) | '
                     f'frame(fill={fill},az={az},el={el})\n{lights or LIGHTS}')
            j.call("tx", action="reset")
            try:
                j.call("eval", code=setup, strict=True)
                strict = True
            except Exception as e:   # strict also rejects intended looks (liquid inside glass): say so, go on
                note(f"jolteon strict check failed, rendering without it:\n{str(e).strip()[-600:]}")
                strict = False
                j.call("tx", action="reset")
                j.call("eval", code=setup, strict=False)
            j.call("eval", code=f'render(engine="{engine}",res=({w},{h}),tone="agx"{extra})', strict=strict)
            j.call("export", path=str(Path(out).resolve()))
        finally:
            op.close()
    return Path(out)
