#!/usr/bin/env bash
# ergogen 출력(output/pcbs/*.kicad_pcb) → Freerouting 자동 배선 → DRC → JLCPCB용 거버 zip
#
# 결과물:
#   output/routed/<board>.kicad_pcb   배선된 보드 (KiCad로 열어 확인/수정)
#   output/routed/<board>.drc.json    DRC 리포트
#   output/gerbers/<board>.zip        JLCPCB 업로드용 (거버 + 드릴)
#
# 필요: python(pcbnew), freerouting, kicad-cli  (nix run .#route 가 모두 제공)
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/output
PASSES=${ROUTE_PASSES:-100}

[ -d "$OUT/pcbs" ] || { echo "output/pcbs 없음: 먼저 'nix run .#build'" >&2; exit 1; }

mkdir -p "$OUT/routed" "$OUT/gerbers"
status=0

for src in "$OUT"/pcbs/*.kicad_pcb; do
  name=$(basename "$src" .kicad_pcb)
  work=$OUT/routed/$name
  pcb=$OUT/routed/$name.kicad_pcb
  rm -rf "$work"; mkdir -p "$work"
  echo "== $name"

  python3 "$ROOT/scripts/route.py" export "$src" "$pcb" "$work/board.dsn"

  (cd "$work" && freerouting -de board.dsn -do board.ses \
      --router.autorouter.max_passes="$PASSES" \
      --router.automatic_neckdown=false \
      --router.copper_to_edge_clearance_um=500 \
      --gui.enabled=false > freerouting.log 2>&1)
  grep -oE "final score: .*violations\)" "$work/freerouting.log" | tail -1 || true

  python3 "$ROOT/scripts/route.py" import "$pcb" "$work/board.ses"

  kicad-cli pcb drc --severity-error --format json -o "$OUT/routed/$name.drc.json" "$pcb" >/dev/null
  read -r nviol nunconn < <(python3 -c '
import json,sys; d=json.load(open(sys.argv[1]))
print(len(d["violations"]), len(d["unconnected_items"]))' "$OUT/routed/$name.drc.json")
  echo "   DRC: violations=$nviol unconnected=$nunconn"
  [ "$nviol" = 0 ] && [ "$nunconn" = 0 ] || status=1

  g=$work/gerbers; mkdir -p "$g"
  kicad-cli pcb export gerbers -o "$g/" \
    --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask "$pcb" >/dev/null
  kicad-cli pcb export drill -o "$g/" --format excellon --excellon-units mm \
    --drill-origin absolute --excellon-separate-th "$pcb" >/dev/null
  rm -f "$OUT/gerbers/$name.zip"
  (cd "$g" && python3 -c '
import sys,zipfile,os
with zipfile.ZipFile(sys.argv[1],"w",zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(".")): z.write(f)' "$OUT/gerbers/$name.zip")
  echo "   -> output/gerbers/$name.zip"
done

exit $status
