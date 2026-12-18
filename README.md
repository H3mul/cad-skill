# cad-skill

A Claude Code plugin marketplace for build123d part work: one naming/versioning scheme, one `cad` CLI,
compact in-memory trimesh review, and cue-driven introspection. Output is budgeted so geometry checks don't flood the conversation.

## Install
```
/plugin marketplace add H3mul/cad-skill        # or a local path: /plugin marketplace add ~/dev/cad-skill
/plugin install cad@cad-skill
bash <plugin>/scripts/cad env                  # once: installs the locked deps into a venv (see Dependencies)
```

## Dependencies
Declared in `plugins/cad/pyproject.toml` and pinned in `plugins/cad/uv.lock` (build123d, trimesh, numpy, scipy, rtree, shapely, networkx; Python 3.11-3.14).
- `cad env` runs `uv sync --frozen` (pip from pyproject if uv is absent) into `$CADKIT_VENV`, else `$CLAUDE_PLUGIN_DATA/venv`, else `~/.cache/cadkit/venv`.
- Nothing installs silently. A SessionStart hook (`hooks/hooks.json`) and every `cad` command name any missing package to the user and Claude, who then runs `cad env`. `cad doctor` checks on demand.
- Changing deps: edit `pyproject.toml`, run `uv lock` in `plugins/cad`, and keep `MODS` in `scripts/cad` in step. `tests/test_deps.py` fails if the three drift or the lock is stale.

## What's inside (`plugins/cad`)
| piece | purpose |
|---|---|
| skill `cad-part` | the edit -> review -> export loop, naming + versioning rules |
| skill `cad-introspect` | locate/measure spots on a part; asks the user for the most discriminating cues |
| agent `cad-inspector` | runs multi-probe inspections and returns a <=10 line verdict (context encapsulation) |
| `scripts/cad` + `scripts/cadkit/` | the single tool entry point (env bootstrap, registry, review, probes) |

## The `cad` CLI
```
cad init [dir]                    scaffold parts.py + CHANGELOG.md
cad name P K N Name V [--variant a --modifier Left --date d.m.yy]    / cad parse FILE / cad ls DIR
cad check parts.py                naming + versioning rules          cad export parts.py [ids] [--formats step]
cad review SPEC [--vs SPEC2]      validity, volume, bbox, overhang bands + regions
cad look | pick | at | ray | section SPEC ...      introspection (frame flags: --rot --bed --north --view --axis --thr)
cad cfg rot=x180 bed=true         persist frame defaults in .cad.json
```
SPEC: `parts.py:6`, `parts.py:6@3` (version), `parts.py:5a` (variant), `x.step`, `x.stl`.
Parts and STEP files are tessellated in memory; STL files are copied to a temp dir before loading (slow drives).

## Naming
`{product:04}_k{kit:02}_p{part:02}[variant]_{Name}[,{Modifier}](v{n}-{d.m.yy})`: see
`plugins/cad/skills/cad-part/references/naming.md`. Enforced in code by `Registry.check()`: unique versions, constant Name per
part id, explicit dates on superseded versions, no dates going backwards or into the future.

## Develop
```
python tests/test_rules.py        # naming/registry rules, no CAD deps
python tests/test_deps.py         # pyproject <-> scripts/cad <-> uv.lock consistency
bash tests/smoke.sh               # end-to-end (needs `cad env`; CADKIT_VENV overrides the venv path)
```
