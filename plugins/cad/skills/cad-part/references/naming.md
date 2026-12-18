# Naming and versioning

```
{product:04}_k{kit:02}_p{part:02}[variant a-z]_{Name}[,{Modifier}](v{n}-{d.m.yy})
0099_k01_p02a_Bracket,Left(v1-8.12.26)
```

| field | meaning | rule |
|---|---|---|
| product | the thing being built | 4 digits; constant per project |
| kit | a kit/assembly within the product | 2 digits |
| part `p` | one physical part, for life | 2 digits; never reused; `Name` is constant per id |
| variant | sibling of the same part | one letter a-z, optional |
| Name | what it is | PascalCase alphanumerics only (no spaces, commas, parens) |
| Modifier | distinguishes siblings | alphanumerics, after a comma, optional |
| v{n} | revision | integer from 1; +1 on every geometry change |
| d.m.yy | date the version was created | no zero padding; frozen with the version |

## Which one do I change?
- *"Make a new part / give it a new name and id"* -> new `p` id, `v1`, new Name.
- *Same part, mirrored / resized / alternate fit* -> variant letter (+ Modifier). Each variant has its own version counter.
- *Tweak, fix, tolerance change, added fillet* -> same id, `v+1`.
- *Same geometry, different print orientation* -> a new version if the file differs (the STEP/STL is what gets printed), noting orientation in CHANGELOG.

## Version lifecycle
1. Highest version = **live**: builder uses current constants; date omitted in the registry (stamped today on export).
2. Starting v(n+1): move v(n) to a frozen builder `frozen(globals(), {CONST: value_at_v_n, ...}, build)` and give it its explicit date. `cad check` fails if a superseded version has no date (its stamp would drift) or dates go backwards.
3. Tested/printed versions stay reproducible forever: never edit a frozen builder; a frozen version's constants dict is its record.
4. Chains of frozen builders may wrap each other (v6 wraps v7 wraps v8) so each carries only its own overrides; whichever pattern, re-export and compare volume before trusting a refactor.
5. Re-exporting an unchanged version regenerates the same filename (same date): that is intended; the file is overwritten.

## CHANGELOG.md
One line per version, newest first: `p05 BspBayonetAdapter v9 (17.12.26): added cone-to-vane fillets (DIFF_CONE_FILLET); v8 frozen`.
