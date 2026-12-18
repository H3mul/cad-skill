"""Surface regions + the location cues used to talk about them.

Cues (all measured in the chosen frame; default = the file as-is, +Z up, z=0 = print bed):
  elev     height in mm above z=0 (and % of part height)
  compass  N/NE/E/... of the region centroid, seen from above, relative to the axis
  az       azimuth degrees, clockwise viewed from `view` (above|below), 0 = north
  r        radial distance from the vertical axis (default: bbox centre)
  facing   up / down / side      slope: degrees from horizontal (0 flat, 90 vertical wall)
`suggest` ranks which cues best tell a set of regions apart, so the caller asks the user about those only.
"""
import itertools
import math
from dataclasses import dataclass, field

import numpy as np
import trimesh

COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def north_angle(north):
    s = north.lower()
    sign = -1 if s[0] == "-" else 1
    vx, vy = (sign, 0) if s[-1] == "x" else (0, sign)
    return math.degrees(math.atan2(vy, vx))


def azimuth(dx, dy, cfg):
    """Clockwise angle from north viewed from above (view=below mirrors it)."""
    az = (north_angle(cfg["north"]) - math.degrees(math.atan2(dy, dx))) % 360
    return az if cfg["view"] == "above" else (360 - az) % 360


def compass(az):
    return COMPASS[int(round(az / 45.0)) % 8]


def axis_xy(mesh, cfg):
    if cfg["axis"]:
        x, y = (float(v) for v in str(cfg["axis"]).split(","))
        return x, y
    c = mesh.bounds.mean(axis=0)
    return float(c[0]), float(c[1])


@dataclass
class Region:
    id: str
    faces: np.ndarray
    area: float
    z0: float
    z1: float
    elev_pct: float
    az: float
    compass: str
    r: float
    r0: float
    r1: float
    slope: float
    facing: str
    centroid: tuple = field(default=())

    def line(self):
        return (f"{self.id:<4}{self.area:8.1f}mm2  z {self.z0:6.1f}..{self.z1:6.1f} ({self.elev_pct:3.0f}%)  "
                f"{self.compass:<2} az{self.az:4.0f}  r {self.r0:5.1f}..{self.r1:5.1f}  {self.facing:<4} slope {self.slope:4.0f}")


def face_mask(mesh, where, thr, bed_eps=0.3):
    nz = mesh.face_normals[:, 2]
    zc = mesh.triangles_center[:, 2]
    if where == "all":
        return np.ones(len(nz), bool)
    if where == "up":
        return nz > 0.1
    if where == "down":
        return nz < -0.1
    if where == "side":
        return np.abs(nz) <= 0.1
    if where == "overhang":      # down-facing and flatter than thr degrees from horizontal; ignore first layer on the bed
        ang = np.degrees(np.arccos(np.clip(-nz, -1, 1)))
        floor = mesh.bounds[0][2] + bed_eps
        return (nz < 0) & (ang < thr) & (zc > floor)
    raise ValueError(f"where must be all|up|down|side|overhang, got {where}")


def regions(mesh, mask, cfg, min_area=0.5, edge_deg=20.0):
    """Connected patches of `mask` faces, split at sharp (> edge_deg) edges. Sorted by area, ids R1..Rn."""
    adj, ang = mesh.face_adjacency, mesh.face_adjacency_angles
    keep = mask[adj[:, 0]] & mask[adj[:, 1]] & (ang < math.radians(edge_deg))
    comps = trimesh.graph.connected_components(adj[keep], nodes=np.where(mask)[0], min_len=1)
    cx, cy = axis_xy(mesh, cfg)
    H = max(mesh.bounds[1][2] - mesh.bounds[0][2], 1e-9)
    out = []
    for c in comps:
        a = mesh.area_faces[c]
        if a.sum() < min_area:
            continue
        tc = mesh.triangles_center[c]
        w = a / a.sum()
        cen = (tc * w[:, None]).sum(0)
        rr = np.hypot(tc[:, 0] - cx, tc[:, 1] - cy)
        nz = mesh.face_normals[c, 2]
        mnz = float((nz * w).sum())
        az = azimuth(cen[0] - cx, cen[1] - cy, cfg)
        out.append(Region("", c, float(a.sum()), float(tc[:, 2].min()), float(tc[:, 2].max()),
                          100 * (cen[2] - mesh.bounds[0][2]) / H, az, compass(az), float(np.hypot(cen[0] - cx, cen[1] - cy)),
                          float(rr.min()), float(rr.max()), float(np.degrees(np.arccos(min(1, abs(mnz))))),
                          "up" if mnz > 0.1 else "down" if mnz < -0.1 else "side", tuple(cen)))
    out.sort(key=lambda r: -r.area)
    for i, r in enumerate(out, 1):
        r.id = f"R{i}"
    return out


def select(rs, z=None, az=None, r=None, sector=None, facing=None):
    """Filter regions by user-given cues (ranges are 'lo-hi' strings, sector a compass name)."""
    def rng(s):
        lo, hi = (float(v) for v in s.split(":")) if ":" in s else (float(s.split("-")[0]), float(s.split("-")[1]))
        return lo, hi
    out = rs
    if z:
        lo, hi = rng(z); out = [x for x in out if x.z1 >= lo and x.z0 <= hi]
    if r:
        lo, hi = rng(r); out = [x for x in out if x.r1 >= lo and x.r0 <= hi]
    if az:
        lo, hi = rng(az)
        out = [x for x in out if (lo <= x.az <= hi if lo <= hi else x.az >= lo or x.az <= hi)]   # wraps through 0
    if sector:
        out = [x for x in out if x.compass == sector.upper()]
    if facing:
        out = [x for x in out if x.facing == facing]
    return out


# ---- cue ranking -----------------------------------------------------------------------------------------------
def _bins(vals, n, fmt):
    lo, hi = min(vals), max(vals)
    step = (hi - lo) / n or 1.0
    return [fmt(lo + min(int((v - lo) / step), n - 1) * step, lo + (min(int((v - lo) / step), n - 1) + 1) * step) for v in vals]


def cue_labels(rs):
    """label per region for each cue; a cue that can't split anything (one label) is dropped."""
    if len(rs) < 2:
        return {}
    cues = {
        "elevation": _bins([x.z0 + (x.z1 - x.z0) / 2 for x in rs], 4, lambda a, b: f"z {a:.0f}-{b:.0f} mm"),
        "compass": [x.compass if x.r > 2 else "on-axis" for x in rs],
        "facing": [x.facing for x in rs],
        "radius": _bins([x.r for x in rs], 3, lambda a, b: f"r {a:.0f}-{b:.0f} mm"),
        "slope": ["<20" if x.slope < 20 else "20-44" if x.slope < 44 else "44-70" if x.slope < 70 else "70+" for x in rs],
    }
    return {k: v for k, v in cues.items() if len(set(v)) > 1}


def ambiguity(labels):
    """Average fraction of regions sharing your label: 1.0 = cue tells nothing apart, 1/n = every region unique."""
    n = len(labels)
    return sum(labels.count(l) for l in labels) / (n * n)


def suggest(rs, top=3):
    """Ranked [(cue or 'a+b', ambiguity, options)] best first. options = the label values to offer the user."""
    cues = cue_labels(rs)
    singles = sorted(((k, ambiguity(v), sorted(set(v))) for k, v in cues.items()), key=lambda t: t[1])
    pairs = []
    for a, b in itertools.combinations(cues, 2):
        comb = [f"{x} / {y}" for x, y in zip(cues[a], cues[b])]
        pairs.append((f"{a}+{b}", ambiguity(comb), sorted(set(comb))))
    pairs.sort(key=lambda t: t[1])
    return singles[:top], pairs[:1]
