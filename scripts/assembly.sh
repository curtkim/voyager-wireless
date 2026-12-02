#!/usr/bin/env bash
# 간이 3D 모델 → PCB(+부품) STEP → FreeCAD 조립 파일
#
# 결과물: output/models/*.step                   간이 3D 모델 (KiCad footprint가 참조)
#         output/assembly/pcb_{left,right}.step   PCB + 부품
#         output/assembly/voyager_{left,right}.FCStd (+ .png 미리보기)
#         간섭 검사 (scripts/interference.py) — 간섭이 있으면 실패
# 필요: freecad, freecadcmd, kicad-cli  (nix run .#assembly 가 모두 제공)
# 선행: output/routed (nix run .#route) 또는 output/pcbs, output/case (nix run .#case)
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/output
cd "$ROOT"

[ -f "$OUT/case/left_meta.json" ] || { echo "output/case 없음: 먼저 'nix run .#case'" >&2; exit 1; }

freecadcmd -c "import sys; sys.argv=['models.py', 'output/models']; exec(open('scripts/models.py').read())" 2>&1 \
  | grep -E "^output/models|Error|Traceback" || true

mkdir -p "$OUT/assembly"
for side in left right; do
  pcb=$OUT/routed/voyager_$side.kicad_pcb
  [ -f "$pcb" ] || pcb=$OUT/pcbs/voyager_$side.kicad_pcb
  kicad-cli pcb export step --subst-models --force -o "$OUT/assembly/pcb_$side.step" "$pcb" \
    | grep -iE "error|not found|cannot" || true

  rm -f "$OUT/assembly/voyager_$side.FCStd" "$OUT/assembly/voyager_$side.png"
  ASM_SIDE=$side QT_QPA_PLATFORM=offscreen freecad scripts/assembly.py >/dev/null 2>&1 || true
  [ -s "$OUT/assembly/voyager_$side.FCStd" ] || { echo "assembly $side 실패" >&2; exit 1; }
  echo "output/assembly/voyager_$side.FCStd"
done

freecadcmd -c "exec(open('scripts/interference.py').read())" 2>&1 | grep -E "^INTERF|Error|Traceback" || true
[ ! -f "$OUT/assembly/INTERFERENCE" ] || { echo "간섭 있음 (위 목록 참고)" >&2; exit 1; }
