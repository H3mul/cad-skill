"""Load anything reviewable into a trimesh in the requested frame. Never needs an STL: registry parts and
STEP files are tessellated in memory (fast, and no slow fine-STL parse).

SPEC grammar:
    parts.py:6        latest version of part 6        parts.py:6@3   v3        parts.py:5a   variant a
    some.step / some.stl                              (STL is copied to a temp dir first: slow network drives)
"""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh

SPEC = re.compile(r"^(?P<path>.+?\.py)(?::(?P<part>\d+)(?P<var>[a-z]?))?(?:@(?P<ver>\d+))?$")
DEFAULTS = dict(rot="", bed=False, north="+y", view="above", axis=None, thr=44.0)


def load_cfg(directory="."):
    f = Path(directory) / ".cad.json"
    return {**DEFAULTS, **(json.loads(f.read_text()) if f.exists() else {})}


def save_cfg(updates, directory="."):
    f = Path(directory) / ".cad.json"
    cfg = json.loads(f.read_text()) if f.exists() else {}
    cfg.update(updates)
    f.write_text(json.dumps(cfg, indent=1) + "\n")
    return {**DEFAULTS, **cfg}


@dataclass
class Loaded:
    mesh: trimesh.Trimesh
    label: str
    shape: object = None          # build123d shape when available (exact validity/solids checks)
    note: str = ""


def tessellate(shape, tol=0.05, ang=0.2):
    v, f = shape.tessellate(tol, ang)
    return trimesh.Trimesh([(p.X, p.Y, p.Z) for p in v], f)


def load_registry(path):
    path = Path(path).resolve()
    sys.path.insert(0, str(path.parent))
    s = importlib.util.spec_from_file_location("cad_parts", path)
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    if not hasattr(mod, "REG"):
        raise SystemExit(f"{path}: no REG = Registry(...) found")
    return mod.REG


def load(spec):
    m = SPEC.match(spec)
    if m:
        reg = load_registry(m["path"])
        if m["part"] is None:
            ids = sorted({(e.part, e.variant) for e in reg.entries()})
            if len(ids) != 1:
                raise SystemExit(f"{spec}: pick a part, e.g. {m['path']}:{ids[0][0]}  (have {ids})")
            part, var = ids[0]
        else:
            part, var = int(m["part"]), m["var"]
        e = reg.resolve(part, var, int(m["ver"]) if m["ver"] else None)
        shape = e.build()
        return Loaded(tessellate(shape), reg.filename(e), shape)
    p = Path(spec)
    if not p.exists():
        raise SystemExit(f"not found: {spec}")
    if p.suffix.lower() in (".step", ".stp"):
        from build123d import import_step
        shape = import_step(str(p))
        return Loaded(tessellate(shape), p.stem, shape)
    tmp = Path(tempfile.mkdtemp()) / p.name
    shutil.copy(p, tmp)
    mesh = trimesh.load(tmp, force="mesh")
    return Loaded(mesh, p.stem, None, "from mesh file: solid validity not checked")


def apply_frame(mesh, cfg):
    """Reorient: cfg['rot'] like 'x180' or 'x90,z45' (degrees, applied in order); cfg['bed'] drops min z to 0."""
    mesh = mesh.copy()
    for tok in filter(None, (t.strip() for t in cfg["rot"].split(","))):
        axis = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[tok[0].lower()]
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(float(tok[1:])), axis))
    if cfg["bed"]:
        mesh.apply_translation((0, 0, -mesh.bounds[0][2]))
    return mesh


def frame_note(mesh, cfg):
    z0 = mesh.bounds[0][2]
    bed = "on the bed (z=0)" if abs(z0) < 0.05 else f"{z0:+.2f} mm from the bed plane (z=0)"
    return (f"frame: {'file as-is' if not cfg['rot'] and not cfg['bed'] else 'rot=' + (cfg['rot'] or '-') + (' +bed' if cfg['bed'] else '')};"
            f" up=+Z, north={cfg['north']}, azimuth CW viewed from {cfg['view']}; lowest point {bed}")
