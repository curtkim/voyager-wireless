#!/usr/bin/env bash
# ergogen PCB → 케이스 STL/STEP (FreeCAD 헤드리스)
#
# 키캡 간격 검사(scripts/keycap_check.py) 후
# 결과물: output/case/{left,right}_{tray,plate,cover}.{stl,step}
#         output/case/plate_test_*.stl  (판 스위치 구멍 크기 시험 조각)
#         output/print/layout_{left,right}.pdf  (종이 출력용 1:1 키 배열, A4 가로)
# 필요: python(pcbnew), freecadcmd, rsvg-convert  (nix run .#case 가 모두 제공)
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/output

[ -d "$OUT/pcbs" ] || { echo "output/pcbs 없음: 먼저 'nix run .#build'" >&2; exit 1; }
rm -rf "$OUT/case"; mkdir -p "$OUT/case"

for side in left right; do
  python3 "$ROOT/scripts/case_data.py" "$OUT/pcbs/voyager_$side.kicad_pcb" "$OUT/case/$side.json" "$OUT/points/points.yaml"
done

# 종이 출력용 1:1 배열 (A4 가로 PDF)
python3 "$ROOT/scripts/print_layout.py" "$OUT/case/left.json" "$OUT/case/right.json" "$OUT/print" >/dev/null
for side in left right; do
  rsvg-convert -f pdf -o "$OUT/print/layout_$side.pdf" "$OUT/print/layout_$side.svg"
  echo "output/print/layout_$side.pdf"
done

# 키캡 간격 검사 (엄지 회전/이동 변경 시 겹침 확인)
(cd "$ROOT" && freecadcmd -c "import sys; sys.argv=['keycap_check.py', 'output/case/left.json', 'output/case/right.json']; exec(open('scripts/keycap_check.py').read())" 2>&1 \
  | grep -E "^KEYCAP|Error|Traceback" || true)
[ ! -f "$OUT/case/KEYCAP_OVERLAP" ] || { echo "키캡 간격 부족 (위 목록 참고): thumb_gap/thumb_shift_x/thumb_rotate 조정" >&2; exit 1; }

for side in left right; do
  (cd "$ROOT" && freecadcmd -c "import sys; sys.argv=['case.py', 'output/case/$side.json', 'output/case/$side']; exec(open('scripts/case.py').read())" 2>&1 \
    | grep -E "^output/case|Error|Traceback|Exception" || true)
  for part in tray plate cover; do
    [ -s "$OUT/case/${side}_$part.stl" ] || { echo "missing ${side}_$part.stl" >&2; exit 1; }
  done
done
(cd "$ROOT" && freecadcmd -c "import sys; sys.argv=['case.py', 'coupons', 'output/case']; exec(open('scripts/case.py').read())" 2>&1 \
  | grep -E "^output/case|Error|Traceback|Exception" || true)
ls "$OUT"/case/*.stl
