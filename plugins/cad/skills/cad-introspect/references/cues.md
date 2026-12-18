# Location cues

All measured in the active frame (default: file as-is, +Z up, z=0 = print bed).

| cue | meaning | ask it as | filter |
|---|---|---|---|
| **elevation** | height above z=0 (mm, and % of part height) | "Near the bed, mid-height, or the top end (z ~ N mm)?" | `--z lo:hi` |
| **compass** | N/NE/E/SE/S/SW/W/NW of the region centroid from the vertical axis, seen from above; N = +Y by default | "Which side seen from above: N, E, S or W?" | `--sector NE` |
| **azimuth** | degrees clockwise from north, seen from above (or below with `--view below`) | "How many degrees clockwise from north?" | `--az 80:130` (wraps through 0) |
| **radius** | distance from the vertical axis (bbox centre unless `--axis x,y`) | "Near the axis/bore, or out at the rim?" | `--r lo:hi` |
| **facing** | up / down / side (mean normal) | "A ceiling-like (down), floor-like (up) or wall (side) surface?" | `--facing down` |
| **slope** | degrees from horizontal: 0 flat, 90 vertical wall | rarely worth asking; use to explain | - |

## Direction conventions
- **Clockwise/counter-clockwise are always relative to a viewpoint.** Default: seen from above (+Z looking down, slicer top view). `--view below` mirrors azimuth (what a user looking at the underside sees).
- Compass is a plan-view label, not geography: change what N means with `--north -y|+x|-x` (e.g. to match "the front of the printer").
- Mirrored/chiral parts (threads, bayonets): confirm viewpoint before saying "left-hand" or "clockwise".

## Choosing what to ask
`cad pick` ranks cues by ambiguity = average share of candidate regions that share your label (100% = useless, `1/n` = unique). Rules of thumb:
- A cue under ~40% is worth one question; combos (`elevation+compass`) when no single cue gets under ~40%.
- Prefer elevation for tall parts, compass for flat ones, radius for turned (axisymmetric) parts.
- If the user already named a cue ("the top one"), apply it as a filter before ranking.
