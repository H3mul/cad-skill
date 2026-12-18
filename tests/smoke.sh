#!/usr/bin/env bash
# End-to-end: scaffold a project in a temp dir, check/export/review/introspect. Needs `cad env` once.
set -euo pipefail
CAD="bash $(cd "$(dirname "$0")/../plugins/cad/scripts" && pwd)/cad"
T="$(mktemp -d)"; cd "$T"
$CAD init . >/dev/null
$CAD check parts.py
$CAD export parts.py 1 --formats step >/dev/null
$CAD ls . | grep -q "latest v2"
$CAD review parts.py:1 --vs parts.py:1@1 | grep -q "watertight=True"
$CAD pick parts.py:1 --where all | grep -q "ambiguity"
$CAD pick parts.py:1 --rot x180 --bed | grep -q "unique match"
$CAD ray parts.py:1 3,0,50 0,0,-1 | grep -q "enters material"
$CAD section parts.py:1 10 | grep -q "hole 0: dia~4.00"
$CAD review "$(ls -1 ./*v2-*.step | head -1)" | grep -q "valid=True"
echo "smoke ok ($T)"
