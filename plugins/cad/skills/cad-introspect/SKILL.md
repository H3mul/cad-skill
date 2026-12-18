---
name: cad-introspect
description: Use to locate, measure or describe a specific spot on a 3D part (a registry part, STEP or STL) for the user to point at: which overhang, which face, how thick a wall, what is at elevation Z or compass direction N. Uses trimesh in memory and asks the user for the most useful location cues. Trigger on "that surface", "the lip near the top", "where is...", "check the NE side", orientation or overhang questions.
---

# cad-introspect

Command: `bash <skills dir>/../../scripts/cad` (alias it `cad`). If it reports missing dependencies, tell the user which, then run `cad env`. SPEC = `parts.py:6[@v]`, `x.step` or `x.stl`.
Output is budgeted (40 lines, full text in `.cad/reports/`). For more than ~3 probes, delegate to the `cad-inspector` agent and take only its verdict.

## Frame: ask once, then remember
Default frame = **the file as-is**: +Z up, z=0 is the print bed, north = +Y, azimuth clockwise as seen from above, axis = bbox centre. Every command prints a `frame:` line saying where the lowest point sits relative to the bed.
Ask the user (AskUserQuestion) only when it matters, i.e. the frame line shows the part is *not* on the bed, or the user's words imply another orientation (print vs use orientation, "the end that points down"). Options: file as-is / flipped for print (`--rot x180 --bed`) / other. Persist with `cad cfg rot=x180 bed=true north=+y view=above`.

## Commands
| need | command |
|---|---|
| overview, axis, section profile, largest patches | `cad look SPEC` |
| find regions (default: overhangs) by cue | `cad pick SPEC [--where all\|up\|down\|side\|overhang] [--z 150:185] [--sector NE] [--az 80:130] [--r 0:30] [--facing down]` |
| what is at this point (surface, normal, elevation, compass, wall thickness) | `cad at SPEC x,y,z` |
| material entry/exit along a line (thickness, gaps, fillet presence) | `cad ray SPEC ox,oy,oz dx,dy,dz` |
| diameters, wall rings, holes at a height | `cad section SPEC z` |
| compare versions | `cad review SPEC --vs SPEC2` |

## Cue-driven pickup (the point of this skill)
1. Run `cad pick SPEC ...` with whatever filters the user already gave. Matching regions are numbered `R1..` with area, elevation, compass, azimuth, radius, facing, slope.
2. If exactly one region matches, proceed. If several, the output ends with a **ranked cue list** (lowest ambiguity first). **Ask the user using the top one or two cues**, offering the listed options as choices. Do not ask about cues that don't split the candidates, and don't list all cues.
3. Re-run `pick` with the answer as a filter (`--z`, `--sector`, `--az`, `--r`, `--facing`) until one region remains; then `at`/`ray`/`section` on its centroid.
4. Cue meanings and phrasing for questions: `references/cues.md`. Say "clockwise seen from above" or "seen from below" explicitly; people mix these up.

## Gotchas
- Regions near the overhang threshold (slope within ~1 deg of `--thr`) fragment into many tiny patches; re-run with `--thr` +/-2 or filter `--min-area 2`.
- STL/STEP files carry no orientation intent; trust the `frame:` line, not assumptions.
- Never read the exported STL by hand: let the tool load it.
