"""Pure-Python rule tests (no CAD deps): python tests/test_rules.py"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/cad/scripts"))
from cadkit import NamingError, Registry, format_name, frozen, parse_name


def raises(exc, fn, *a, **k):
    try:
        fn(*a, **k)
    except exc:
        return True
    raise AssertionError(f"{fn.__name__} did not raise {exc.__name__}")


def test_naming():
    n = format_name(99, 1, 2, "Bracket", 1, date(2026, 12, 8), "a", "Left")
    assert n == "0099_k01_p02a_Bracket,Left(v1-8.12.26)", n
    p = parse_name(n + ".stl")
    assert (p["product"], p["part"], p["variant"], p["modifier"], p["version"], p["date"]) == (99, 2, "a", "Left", 1, date(2026, 12, 8))
    assert parse_name(format_name(1, 1, 6, "LoaderWye3WayFlipped", 12, date(2027, 1, 31)))["version"] == 12
    raises(NamingError, format_name, 1, 1, 1, "Bad Name", 1)
    raises(NamingError, format_name, 1, 1, 1, "Ok", 0)
    raises(NamingError, format_name, 1, 1, 1, "Ok", 1, variant="AB")
    raises(NamingError, parse_name, "bracket.stl")


def test_registry_rules():
    b = lambda: None
    r = Registry(1, 1)
    r.add(1, "A", b, 1, date(2026, 1, 1)); r.add(1, "A", b, 2)
    assert r.check() == [], r.check()
    assert r.resolve(1).version == 2 and r.resolve(1, version=1).version == 1
    r = Registry(1, 1); r.add(1, "A", b, 1); r.add(1, "A", b, 2)
    assert any("explicit date" in e for e in r.check())
    r = Registry(1, 1); r.add(1, "A", b, 1, date(2026, 1, 1)); r.add(1, "A", b, 1)
    assert any("duplicate" in e for e in r.check())
    r = Registry(1, 1); r.add(1, "A", b, 1, date(2026, 5, 1)); r.add(1, "A", b, 2, date(2026, 1, 1)); r.add(1, "A", b, 3)
    assert any("before" in e for e in r.check())
    r = Registry(1, 1); r.add(1, "A", b, 1); r.add(1, "B", b, 1)
    assert any("constant per part id" in e for e in r.check())
    r = Registry(1, 1); r.add(1, "A", b, 1, date.today() + timedelta(days=3))
    assert any("future" in e for e in r.check())
    raises(ValueError, r.export)           # export refuses a registry that breaks the rules


def test_frozen():
    ns = {"W": 5, "H": 2}
    assert frozen(ns, {"W": 9}, lambda: ns["W"]) == 9 and ns["W"] == 5          # patched, then restored
    raises(KeyError, frozen, ns, {"TYPO": 1}, lambda: 0)
    try:
        frozen(ns, {"W": 7}, lambda: 1 / 0)
    except ZeroDivisionError:
        pass
    assert ns["W"] == 5                                                           # restored even on failure


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
