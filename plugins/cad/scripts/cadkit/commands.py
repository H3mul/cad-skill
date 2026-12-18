"""review + introspection commands. Each returns a list of lines; __main__ budgets and prints them."""
import math

import numpy as np

from . import meshio
from .regions import azimuth, compass, face_mask, regions, select, suggest, axis_xy


def _prep(spec, cfg):
    ld = meshio.load(spec)
    return ld, meshio.apply_frame(ld.mesh, cfg)


def _head(ld, m, cfg):
    bb = m.bounds
    s = (f"{ld.label}\n  solids={len(ld.shape.solids()) if ld.shape is not None else '?'} "
         f"valid={ld.shape.is_valid if ld.shape is not None else '?'} watertight={m.is_watertight} "
         f"vol={m.volume/1000:.1f}cm3 bbox={np.round(bb[1]-bb[0],1).tolist()}")
    return s.split("\n") + ["  " + meshio.frame_note(m, cfg)] + (["  note: " + ld.note] if ld.note else [])


def _overhang_bands(m, thr, band):
    mask = face_mask(m, "overhang", thr)
    z = m.triangles_center[mask, 2]
    a = m.area_faces[mask]
    out = {}
    for zi, ai in zip(z, a):
        k = int(zi // band) * band
        out[k] = out.get(k, 0) + ai
    return float(a.sum()), dict(sorted(out.items()))


def review(spec, cfg, vs=None, band=10, top=5):
    ld, m = _prep(spec, cfg)
    L = _head(ld, m, cfg)
    tot, bands = _overhang_bands(m, cfg["thr"], band)
    L.append(f"overhang (<{cfg['thr']:.0f} deg from horizontal, above first layer): {tot:.1f} mm2")
    L += [f"  z {k:g}-{k+band:g}: {v:.1f} mm2" for k, v in bands.items() if v >= 0.5]
    rs = regions(m, face_mask(m, "overhang", cfg["thr"]), cfg)
    L += ["  " + r.line() for r in rs[:top]] + ([f"  ... {len(rs)-top} more regions (cad pick)"] if len(rs) > top else [])
    if vs:
        ld2, m2 = _prep(vs, cfg)
        t2, _ = _overhang_bands(m2, cfg["thr"], band)
        L.append(f"vs {ld2.label}: vol {(m.volume-m2.volume)/1000:+.2f}cm3  overhang {tot-t2:+.1f}mm2  "
                 f"bbox {np.round((m.bounds[1]-m.bounds[0])-(m2.bounds[1]-m2.bounds[0]),2).tolist()}")
    return L


def look(spec, cfg, top=6):
    ld, m = _prep(spec, cfg)
    L = _head(ld, m, cfg)
    cx, cy = axis_xy(m, cfg)
    ext = m.bounds[1] - m.bounds[0]
    L.append(f"  axis (vertical) through x={cx:.1f} y={cy:.1f}; centre of mass {np.round(m.center_mass,1).tolist()}")
    zs = np.linspace(m.bounds[0][2] + 0.01, m.bounds[1][2] - 0.01, 8)
    prof = []
    for z in zs:
        s = m.section(plane_origin=(0, 0, z), plane_normal=(0, 0, 1))
        prof.append(f"{z:.0f}:{s.to_2D()[0].area:.0f}" if s is not None else f"{z:.0f}:-")
    L.append("  cross-section area mm2 by z: " + "  ".join(prof))
    rs = regions(m, face_mask(m, "all", 0), cfg, min_area=max(2.0, 0.002 * m.area))
    L.append(f"largest surface patches ({len(rs)} total):")
    L += ["  " + r.line() for r in rs[:top]]
    L.append(f"orientation hint: extents X{ext[0]:.0f} Y{ext[1]:.0f} Z{ext[2]:.0f}; to view another way pass --rot (e.g. x180) / --bed")
    return L


def pick(spec, cfg, where="overhang", z=None, az=None, r=None, sector=None, facing=None, top=8, want_suggest=True, min_area=0.5):
    ld, m = _prep(spec, cfg)
    L = ["  " + meshio.frame_note(m, cfg)]
    rs = regions(m, face_mask(m, where, cfg["thr"]), cfg, min_area=min_area)
    sel = select(rs, z, az, r, sector, facing)
    L.append(f"{ld.label}: {len(sel)} of {len(rs)} '{where}' regions match" + (f" (filters z={z} az={az} r={r} sector={sector} facing={facing})" if any((z, az, r, sector, facing)) else ""))
    L += ["  " + x.line() for x in sel[:top]] + ([f"  ... {len(sel)-top} more"] if len(sel) > top else [])
    if want_suggest and len(sel) > 1:
        singles, pairs = suggest(sel)
        L.append("cues that best tell these apart (lower ambiguity = better; ASK the user for the top one or two):")
        for k, amb, opts in singles + pairs:
            L.append(f"  {k:<18} ambiguity {amb:4.0%}  options: {'; '.join(opts[:8])}")
    elif len(sel) == 1:
        L.append("unique match: no disambiguation needed.")
    return L


def at(spec, cfg, point):
    import trimesh
    ld, m = _prep(spec, cfg)
    p = np.array(point, float)
    cp, dist, tri = trimesh.proximity.closest_point(m, [p])
    n = m.face_normals[tri[0]]
    cx, cy = axis_xy(m, cfg)
    q = cp[0]
    az = azimuth(q[0] - cx, q[1] - cy, cfg)
    H = m.bounds[1][2] - m.bounds[0][2]
    L = [f"  {meshio.frame_note(m, cfg)}",
         f"point {np.round(p,2).tolist()} is {'inside material' if m.contains([p])[0] else 'in air'}; nearest surface {np.round(q,2).tolist()} ({dist[0]:.2f} mm away)",
         f"  elevation z={q[2]:.2f} mm ({100*(q[2]-m.bounds[0][2])/H:.0f}% of height)   compass {compass(az)} az={az:.0f} deg (CW from {cfg['view']}, N={cfg['north']})   r={math.hypot(q[0]-cx,q[1]-cy):.2f} from axis",
         f"  surface normal {np.round(n,2).tolist()}  facing {'up' if n[2]>0.1 else 'down' if n[2]<-0.1 else 'side'}  slope {math.degrees(math.acos(min(1,abs(n[2])))):.0f} deg from horizontal"]
    hit = m.ray.intersects_location([q - n * 1e-3], [-n])[0]
    if len(hit):
        L.append(f"  wall thickness behind surface: {np.linalg.norm(hit - q, axis=1).min():.2f} mm")
    return L


def ray(spec, cfg, origin, direction):
    ld, m = _prep(spec, cfg)
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    locs, _, tri = m.ray.intersects_location([origin], [d])
    order = np.argsort(np.dot(locs - origin, d)) if len(locs) else []
    L = [f"  {meshio.frame_note(m, cfg)}", f"ray from {origin} dir {np.round(d,3).tolist()}: {len(locs)} hits"]
    prev = None
    for i in order:
        t = float(np.dot(locs[i] - origin, d))
        enter = np.dot(m.face_normals[tri[i]], d) < 0
        L.append(f"  t={t:8.2f}  {np.round(locs[i],2).tolist()}  {'enters material' if enter else 'leaves material'}"
                 + (f"  (segment {t-prev:.2f} mm)" if prev is not None and not enter else ""))
        prev = t
    return L


def section(spec, cfg, z):
    from shapely.geometry import Polygon
    ld, m = _prep(spec, cfg)
    s = m.section(plane_origin=(0, 0, z), plane_normal=(0, 0, 1))
    if s is None:
        return [f"no material at z={z}"]
    p2, _ = s.to_2D()
    L = [f"  {meshio.frame_note(m, cfg)}", f"section z={z}: {len(p2.polygons_full)} island(s)"]
    for i, poly in enumerate(p2.polygons_full):
        x0, y0, x1, y1 = poly.bounds
        L.append(f"  island {i}: net area {poly.area:.1f} mm2, size {x1-x0:.1f} x {y1-y0:.1f}, holes {len(poly.interiors)}")
        L += [f"    hole {j}: dia~{2*math.sqrt(Polygon(h).area/math.pi):.2f} mm" for j, h in enumerate(poly.interiors)]
    return L
