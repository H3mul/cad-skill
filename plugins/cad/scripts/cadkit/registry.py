"""Part registry: the single place where id/name/version/date live, with the versioning rules enforced.

A project's parts.py builds a `Registry` named REG:

    REG = Registry(product=1, kit=1, out_dir=Path(__file__).parent)
    REG.add(6, "LoaderWye3WayFlipped", build_wye_flipped, 1, date(2026, 12, 17))   # frozen: explicit date
    REG.add(6, "LoaderWye3WayFlipped", build_wye_v2, 2)                            # live: dated today

Frozen builders are `frozen(globals(), {CONST: old_value}, current_builder)`.
"""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable, Optional

from .naming import format_name


def frozen(ns, overrides, builder):
    """Run builder() with module constants temporarily set to `overrides` (reproduces an old version).
    Builders must read the constants at call time (not as default args). Unknown names are an error:
    a typo here would silently build the wrong geometry."""
    bad = [k for k in overrides if k not in ns]
    if bad:
        raise KeyError(f"frozen(): not module constants: {bad}")
    saved = {k: ns[k] for k in overrides}
    ns.update(overrides)
    try:
        return builder()
    finally:
        ns.update(saved)


@dataclass(frozen=True)
class Entry:
    part: int
    name: str
    build: Callable
    version: int
    date: Optional[date] = None      # None = live (today); required for every non-latest version
    variant: str = ""
    modifier: str = ""


class Registry:
    def __init__(self, product, kit, out_dir="."):
        self.product, self.kit, self.out_dir = product, kit, Path(out_dir)
        self._entries = []

    def add(self, part, name, build, version, d=None, variant="", modifier=""):
        e = Entry(part, name, build, version, d, variant, modifier)
        self._entries.append(e)
        return e

    def entries(self, part=None, variant=None):
        return [e for e in self._entries if (part is None or e.part == part) and (variant is None or e.variant == variant)]

    def resolve(self, part, variant="", version=None):
        es = self.entries(part, variant)
        if not es:
            raise KeyError(f"no part p{part:02}{variant}; have: {sorted({(e.part, e.variant) for e in self._entries})}")
        if version is None:
            return max(es, key=lambda e: e.version)
        for e in es:
            if e.version == version:
                return e
        raise KeyError(f"p{part:02}{variant} has no v{version}; have {sorted(e.version for e in es)}")

    def filename(self, e):
        return format_name(self.product, self.kit, e.part, e.name, e.version, e.date, e.variant, e.modifier)

    def check(self):
        """Return a list of rule violations (empty = ok)."""
        errs, today = [], date.today()
        names = {}
        for e in self._entries:
            try:
                self.filename(e)
            except ValueError as x:
                errs.append(f"p{e.part:02}{e.variant} v{e.version}: {x}")
            if names.setdefault(e.part, e.name) != e.name:
                errs.append(f"p{e.part:02}: name must be constant per part id ({names[e.part]} vs {e.name}); new name => new part id")
            if e.date and e.date > today:
                errs.append(f"p{e.part:02}{e.variant} v{e.version}: date {e.date} is in the future")
        groups = {}
        for e in self._entries:
            groups.setdefault((e.part, e.variant), []).append(e)
        for (p, v), es in groups.items():
            tag = f"p{p:02}{v}"
            vers = [e.version for e in es]
            if len(set(vers)) != len(vers):
                errs.append(f"{tag}: duplicate version numbers {sorted(vers)}")
            es = sorted(es, key=lambda e: e.version)
            for e in es[:-1]:
                if e.date is None:
                    errs.append(f"{tag} v{e.version}: superseded version needs an explicit date (its stamp would drift)")
            dated = [e for e in es if e.date]
            for a, b in zip(dated, dated[1:]):
                if b.date < a.date:
                    errs.append(f"{tag}: v{b.version} is dated before v{a.version}")
        return errs

    def export(self, parts=None, formats=("step", "stl"), stl_tol=0.005, dry=False, log=print):
        """Build + validate + write each selected entry (parts = list of ids, None = all). Returns paths."""
        errs = self.check()
        if errs:
            raise ValueError("registry rules violated:\n  " + "\n  ".join(errs))
        out = []
        for e in self._entries:
            if parts and e.part not in parts:
                continue
            base = self.filename(e)
            if dry:
                log(base)
                continue
            from build123d import export_step, export_stl   # lazy: naming/check need no CAD deps
            shape = e.build()
            assert shape.is_valid and shape.volume > 0, f"{base}: invalid or empty solid"
            n = len(shape.solids())
            assert n == 1, f"{base}: {n} disconnected solids"
            bb = shape.bounding_box()
            log(f"{base}: vol={shape.volume/1000:.1f} cm3  size={bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f}")
            self.out_dir.mkdir(parents=True, exist_ok=True)
            if "step" in formats:
                out.append(str(self.out_dir / f"{base}.step"))
                export_step(shape, out[-1])
            if "stl" in formats:
                out.append(str(self.out_dir / f"{base}.stl"))
                export_stl(shape, out[-1], tolerance=stl_tol, angular_tolerance=0.02)
        return out
