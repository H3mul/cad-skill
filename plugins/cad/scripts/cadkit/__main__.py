"""cad CLI. Every analysis command prints a budgeted summary (default 40 lines) and saves the full text to
.cad/reports/ so long output never floods the conversation."""
import argparse
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

from . import commands, meshio
from .naming import NamingError, format_name, parse_name

TEMPLATE = Path(__file__).resolve().parents[2] / "skills/cad-part/templates"


def emit(lines, name, max_lines):
    lines = [l for ln in lines for l in str(ln).split("\n")]
    if len(lines) > max_lines:
        rep = Path(".cad/reports") / (re.sub(r"[^\w.-]+", "_", name) + ".txt")
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text("\n".join(lines) + "\n")
        lines = lines[:max_lines] + [f"... {len(lines)-max_lines} more lines, full report: {rep}"]
    print("\n".join(lines))


def floats(s):
    return [float(v) for v in s.split(",")]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cad", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    fr = argparse.ArgumentParser(add_help=False)          # frame/cue options shared by all analysis commands
    fr.add_argument("--rot", help="reorient first, degrees, e.g. x180 or x90,z45 (default: file as-is)")
    fr.add_argument("--bed", action="store_true", default=None, help="drop the lowest point to z=0")
    fr.add_argument("--north", help="axis treated as north: +y (default) -y +x -x")
    fr.add_argument("--view", choices=["above", "below"], help="azimuth is clockwise as seen from here (default above)")
    fr.add_argument("--axis", help="vertical symmetry axis x,y (default bbox centre)")
    fr.add_argument("--thr", type=float, help="overhang threshold, degrees from horizontal (default 44)")
    fr.add_argument("--max-lines", type=int, default=40)

    p = sub.add_parser("init", help="scaffold parts.py + CHANGELOG.md in DIR"); p.add_argument("dir", nargs="?", default=".")
    p = sub.add_parser("name", help="print a filename in the naming scheme")
    for a in ("product", "kit", "part"): p.add_argument(a, type=int)
    p.add_argument("name"); p.add_argument("version", type=int)
    p.add_argument("--variant", default=""); p.add_argument("--modifier", default="")
    p.add_argument("--date", help="d.m.yy (default today)")
    p = sub.add_parser("parse", help="decode filenames"); p.add_argument("files", nargs="+")
    p = sub.add_parser("ls", help="list exported parts in DIR (latest version per part)"); p.add_argument("dir", nargs="?", default=".")
    p = sub.add_parser("check", help="verify registry naming/versioning rules"); p.add_argument("registry")
    p = sub.add_parser("export", help="build + validate + write STEP/STL for parts"); p.add_argument("registry")
    p.add_argument("parts", nargs="*", type=int, help="part ids (default all)")
    p.add_argument("--formats", default="step,stl"); p.add_argument("--stl-tol", type=float, default=0.005)
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("cfg", help="show/set frame defaults in .cad.json (k=v ...)"); p.add_argument("pairs", nargs="*")

    p = sub.add_parser("review", parents=[fr], help="validity, volume, bbox, overhangs (SPEC)"); p.add_argument("spec")
    p.add_argument("--vs", help="compare against another SPEC"); p.add_argument("--band", type=float, default=10)
    p = sub.add_parser("look", parents=[fr], help="orientation + overview of a part"); p.add_argument("spec")
    p = sub.add_parser("pick", parents=[fr], help="find regions by cue; ranks the best cues to ask the user"); p.add_argument("spec")
    p.add_argument("--where", default="overhang", choices=["all", "up", "down", "side", "overhang"])
    p.add_argument("--z", help="elevation range mm, e.g. 150:185"); p.add_argument("--az", help="azimuth range deg, e.g. 80:130 (wraps)")
    p.add_argument("--r", help="radius range mm"); p.add_argument("--sector", help="N NE E SE S SW W NW")
    p.add_argument("--facing", choices=["up", "down", "side"]); p.add_argument("--top", type=int, default=8)
    p.add_argument("--min-area", type=float, default=0.5); p.add_argument("--no-suggest", action="store_true")
    p = sub.add_parser("at", parents=[fr], help="describe the surface nearest a point"); p.add_argument("spec"); p.add_argument("point")
    p = sub.add_parser("ray", parents=[fr], help="list material entry/exit along a ray"); p.add_argument("spec")
    p.add_argument("origin"); p.add_argument("direction")
    p = sub.add_parser("section", parents=[fr], help="horizontal slice at z"); p.add_argument("spec"); p.add_argument("z", type=float)

    a = ap.parse_args(argv)
    cfg = meshio.load_cfg()
    for k in ("rot", "bed", "north", "view", "axis", "thr"):
        if getattr(a, k, None) is not None:
            cfg[k] = getattr(a, k)
    ml = getattr(a, "max_lines", 40)

    try:
        if a.cmd == "init":
            d = Path(a.dir); d.mkdir(parents=True, exist_ok=True)
            for f in ("parts.py", "CHANGELOG.md"):
                if (d / f).exists(): print(f"keep {d/f}")
                else: shutil.copy(TEMPLATE / f, d / f); print(f"wrote {d/f}")
        elif a.cmd == "name":
            d = datetime.strptime(a.date, "%d.%m.%y").date() if a.date else None
            print(format_name(a.product, a.kit, a.part, a.name, a.version, d, a.variant, a.modifier))
        elif a.cmd == "parse":
            for f in a.files: print(f, "->", parse_name(f))
        elif a.cmd == "ls":
            best = {}
            for f in sorted(Path(a.dir).iterdir()):
                try: n = parse_name(f.name)
                except NamingError: continue
                k = (n["part"], n["variant"])
                if k not in best or n["version"] >= best[k]["version"]:
                    best[k] = {**n, "fmts": set()} if k not in best or n["version"] > best[k]["version"] else best[k]
                if n["version"] == best[k]["version"]: best[k]["fmts"].add(f.suffix[1:].lower())
            for (p_, v), n in sorted(best.items()):
                print(f"p{p_:02}{v} {n['name']}{',' + n['modifier'] if n['modifier'] else ''}  latest v{n['version']} ({n['date']})  [{','.join(sorted(n['fmts']))}]")
        elif a.cmd == "check":
            errs = meshio.load_registry(a.registry).check()
            print("\n".join(errs) if errs else "registry ok"); return 1 if errs else 0
        elif a.cmd == "export":
            meshio.load_registry(a.registry).export(a.parts or None, tuple(a.formats.split(",")), a.stl_tol, a.dry_run)
        elif a.cmd == "cfg":
            upd = dict(kv.split("=", 1) for kv in a.pairs)
            for k in ("thr",):
                if k in upd: upd[k] = float(upd[k])
            if "bed" in upd: upd["bed"] = upd["bed"].lower() in ("1", "true", "yes")
            print(meshio.save_cfg(upd) if upd else cfg)
        elif a.cmd == "review":
            emit(commands.review(a.spec, cfg, a.vs, a.band), "review-" + a.spec, ml)
        elif a.cmd == "look":
            emit(commands.look(a.spec, cfg), "look-" + a.spec, ml)
        elif a.cmd == "pick":
            emit(commands.pick(a.spec, cfg, a.where, a.z, a.az, a.r, a.sector, a.facing, a.top, not a.no_suggest, a.min_area), "pick-" + a.spec, ml)
        elif a.cmd == "at":
            emit(commands.at(a.spec, cfg, floats(a.point)), "at-" + a.spec, ml)
        elif a.cmd == "ray":
            emit(commands.ray(a.spec, cfg, floats(a.origin), floats(a.direction)), "ray-" + a.spec, ml)
        elif a.cmd == "section":
            emit(commands.section(a.spec, cfg, a.z), "section-" + a.spec, ml)
    except (NamingError, KeyError, ValueError, AssertionError) as e:
        print(f"cad {a.cmd}: {e}", file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
