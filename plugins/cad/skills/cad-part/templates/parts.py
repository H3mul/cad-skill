"""Parts for this project. One module-level constant per dimension; builders read them at call time.

Workflow (see the cad-part skill):  edit a builder -> `cad review parts.py:<id>` -> `cad export parts.py <id>`
Versioning: the highest version of a part is LIVE (dated today). When you start v(n+1), copy the current
builder to a frozen one, give v(n) an explicit date, and add the new live version. Never edit a frozen one.
"""
from datetime import date
from pathlib import Path

from build123d import Box, Cylinder, Pos
from cadkit import Registry, frozen

# ---- constants (every dimension; mm) ----
BASE_W, BASE_D, BASE_H = 40.0, 30.0, 6.0
POST_DIA, POST_H = 10.0, 25.0
BORE_DIA = 4.0                      # v2: drilled through (v1 was solid)


def build():
    """Live geometry (latest version)."""
    p = Box(BASE_W, BASE_D, BASE_H) + Pos(0, 0, BASE_H / 2 + POST_H / 2) * Cylinder(POST_DIA / 2, POST_H)
    if BORE_DIA:
        p -= Cylinder(BORE_DIA / 2, 200)
    return Pos(0, 0, BASE_H / 2) * p            # sit on the bed (z=0)


def build_v1():
    return frozen(globals(), dict(BORE_DIA=0.0), build)


REG = Registry(product=1, kit=1, out_dir=Path(__file__).parent)
REG.add(1, "Bracket", build_v1, 1, date.today())        # frozen: replace with the real creation date
REG.add(1, "Bracket", build, 2)                         # live
