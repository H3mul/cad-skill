"""Dependency declarations stay consistent: pyproject.toml <-> scripts/cad MODS <-> uv.lock. python tests/test_deps.py"""
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins/cad"


def dist(req):
    return re.split(r"[<>=!~ \[;]", req, maxsplit=1)[0].lower().replace("_", "-")


def test_consistent():
    deps = {dist(d) for d in tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]}
    mods = set(re.search(r"MODS=\(([^)]*)\)", (ROOT / "scripts/cad").read_text())[1].split())
    assert deps == mods, f"pyproject {sorted(deps)} != scripts/cad MODS {sorted(mods)} (import names must equal dist names)"
    locked = set(re.findall(r'^name = "([^"]+)"', (ROOT / "uv.lock").read_text(), re.M))
    assert deps <= locked, f"uv.lock missing {sorted(deps - locked)}: run `uv lock` in plugins/cad"


def test_lock_fresh():
    if shutil.which("uv"):
        r = subprocess.run(["uv", "lock", "--check", "--project", str(ROOT)], capture_output=True, text=True)
        assert r.returncode == 0, "uv.lock is stale: run `uv lock` in plugins/cad\n" + r.stderr


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
