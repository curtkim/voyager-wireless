#!/usr/bin/env bash
# ergogen PCB → 케이스 STL/STEP (FreeCAD 헤드리스)
#
# 결과물: output/case/{left,right}_{tray,plate,cover}.{stl,step}
#         output/case/plate_test_*.stl  (판 스위치 구멍 크기 시험 조각)
# 필요: python(pcbnew), freecadcmd  (nix run .#case 가 모두 제공)
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/output

[ -d "$OUT/pcbs" ] || { echo "output/pcbs 없음: 먼저 'nix run .#build'" >&2; exit 1; }
rm -rf "$OUT/case"; mkdir -p "$OUT/case"

for side in left right; do
  pcb=$OUT/pcbs/voyager_$side.kicad_pcb
  python3 "$ROOT/scripts/case_data.py" "$pcb" "$OUT/case/$side.json"
  (cd "$ROOT" && freecadcmd -c "import sys; sys.argv=['case.py', 'output/case/$side.json', 'output/case/$side']; exec(open('scripts/case.py').read())" 2>&1 \
    | grep -E "^output/case|Error|Traceback|Exception" || true)
  for part in tray plate cover; do
    [ -s "$OUT/case/${side}_$part.stl" ] || { echo "missing ${side}_$part.stl" >&2; exit 1; }
  done
done
(cd "$ROOT" && freecadcmd -c "import sys; sys.argv=['case.py', 'coupons', 'output/case']; exec(open('scripts/case.py').read())" 2>&1 \
  | grep -E "^output/case|Error|Traceback|Exception" || true)
ls "$OUT"/case/*.stl
