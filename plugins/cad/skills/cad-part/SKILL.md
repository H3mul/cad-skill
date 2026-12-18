---
name: cad-part
description: Use when creating, changing, versioning, reviewing or exporting build123d parts (STEP/STL for 3D printing). Enforces the part naming/versioning scheme, frozen reproducible versions, and a compact trimesh review loop. Trigger on "new part", "new version", "export", "review the model", build123d work, or anything touching a parts.py registry.
---

# cad-part

All tooling is one command, `cad` = `<this skill dir>/../../scripts/cad` (run it as `bash <path>/cad ...`;
dependencies come from `pyproject.toml` + `uv.lock` in the plugin root). **If `cad` reports MISSING DEPENDENCIES (or the session-start hook did), tell the user which ones are missing, then run `bash <path>/cad env`** (uv sync from the lock, pip fallback) and continue. `cad doctor` checks without installing. Define a shell
alias for it once per session and reuse. Do not hand-write review scripts, probes or filename code: use the commands below.

## The loop (one part, one edit at a time)
1. **Edit** the builder in the project's `parts.py` (new project: `cad init .`). Every dimension is a module constant; builders read constants at call time.
2. **Review** that part only: `cad review parts.py:<id>` (add `--vs parts.py:<id>@<n>` to diff against an older version). In-memory tessellation, never an STL. Output is capped at 40 lines; the full text lands in `.cad/reports/`.
3. **Export** that part only: `cad export parts.py <id>` (`--formats step` for STEP only, `--dry-run` to see names). Never run a bare export of everything unless asked: it re-exports every part.
4. **Report** in at most 5 lines: what changed, validity/watertight/volume/bbox, overhang verdict, caveats. Put detail in `CHANGELOG.md`, not chat.

## Naming + versioning (enforced by `cad check`, which export runs first)
`{product:04}_k{kit:02}_p{part:02}[variant]_{Name}[,{Modifier}](v{n}-{d.m.yy})`, e.g. `0001_k01_p06_LoaderWye3WayFlipped(v1-17.12.26)`.
Decide with `references/naming.md` (new part vs variant vs new version). Short form:
- **New part** (new name or genuinely different thing): new `p` id, v1. The Name is constant per id.
- **Variant**: same part, sibling form (Left/Right, size): add a letter `a-z` (and `,Modifier`).
- **New version**: any geometry change to an existing part. Bump `v`. The previous builder becomes a *frozen* one: `frozen(globals(), {OLD_CONST: old_value}, current_builder)` with an explicit date; the new live version is dated today. Never edit a frozen builder.
- Names: `cad name <product> <kit> <part> <Name> <v> [--variant a] [--modifier Left] [--date d.m.yy]`; decode with `cad parse`; list outputs with `cad ls`.

## Rules
- Constants only; no magic numbers in builders. Terminators/connectors stay swappable.
- Booleans: avoid coplanar/tangent faces; overlap joins by 0.1–1.5 mm.
- Overhang metric: down-facing faces under 44 deg from horizontal are bad; the first layer on the bed is ignored.
- Heavy geometry questions ("is this fillet there?", "wall thickness at X?", "what overhangs?") go through the `cad-introspect` skill, ideally delegated to the `cad-inspector` agent so probe output stays out of this context.
- Anything over ~60 s (large exports): run in background, wait for completion, don't poll.
- Long slow drives (/mnt, network): the tools already tessellate in memory and copy meshes to temp; don't open exported STLs by hand.

## Setup notes
Frame defaults (north, azimuth direction, rotation) persist in `.cad.json` via `cad cfg k=v`. Record decisions that outlive a session (units, product/kit numbers, print orientation) in the project's `CHANGELOG.md` or memory, not in this skill.
