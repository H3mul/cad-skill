"""The part naming scheme. Pure stdlib: no CAD deps.

    {product:04}_k{kit:02}_p{part:02}[variant a-z]_{Name}[,{Modifier}](v{n}-{d.m.yy})
    e.g. 0099_k01_p02a_Bracket,Left(v1-8.12.26)

Rules (see skills/cad-part/references/naming.md for the versioning policy):
  product/kit/part  integers; part id identifies one physical part for its whole life
  variant           optional single letter a-z: a sibling of the same part (Left/Right, size A/B)
  Name / Modifier   PascalCase alphanumerics, no spaces; Name is constant per part id
  v{n}              integer >= 1, bumped on every geometry change
  d.m.yy            date the version was created (no zero padding); a tested version keeps it forever
"""
import re
from datetime import date

_TOKEN = r"[A-Za-z0-9]+"
PATTERN = re.compile(
    rf"^(?P<product>\d{{4}})_k(?P<kit>\d{{2}})_p(?P<part>\d{{2}})(?P<variant>[a-z]?)"
    rf"_(?P<name>{_TOKEN})(?:,(?P<modifier>{_TOKEN}))?"
    r"\(v(?P<version>\d+)-(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.(?P<y>\d{2})\)$")


class NamingError(ValueError):
    pass


def format_name(product, kit, part, name, version, d=None, variant="", modifier=""):
    d = d or date.today()
    if not (0 <= product <= 9999 and 0 <= kit <= 99 and 0 <= part <= 99):
        raise NamingError(f"product/kit/part out of range: {product}/{kit}/{part}")
    if variant and not re.fullmatch(r"[a-z]", variant):
        raise NamingError(f"variant must be one letter a-z, got {variant!r}")
    for what, tok in (("name", name), ("modifier", modifier)):
        if (what == "name" or tok) and not re.fullmatch(_TOKEN, tok):
            raise NamingError(f"{what} must be alphanumeric, no spaces/commas/parens: {tok!r}")
    if version < 1:
        raise NamingError(f"version must be >= 1, got {version}")
    mod = f",{modifier}" if modifier else ""
    return f"{product:04}_k{kit:02}_p{part:02}{variant}_{name}{mod}(v{version}-{d.day}.{d.month}.{d.year % 100:02})"


def parse_name(filename):
    """Inverse of format_name (extension ignored). Returns a dict, or raises NamingError."""
    stem = re.sub(r"\.(stl|step|stp|3mf)$", "", filename.rsplit("/", 1)[-1], flags=re.I)
    m = PATTERN.match(stem)
    if not m:
        raise NamingError(f"not a valid part filename: {filename!r}")
    g = m.groupdict()
    return dict(product=int(g["product"]), kit=int(g["kit"]), part=int(g["part"]), variant=g["variant"],
                name=g["name"], modifier=g["modifier"] or "", version=int(g["version"]),
                date=date(2000 + int(g["y"]), int(g["m"]), int(g["d"])))
