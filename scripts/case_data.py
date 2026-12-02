"""PCB(.kicad_pcb)에서 케이스 설계에 필요한 형상 데이터를 JSON으로 추출 (pcbnew python API).

usage: case_data.py <board.kicad_pcb> <out.json>

좌표계: mm, KiCad의 y(아래가 +)를 뒤집어 y 위가 + 인 평면도 좌표로 저장.
"""
import json
import math
import sys

import pcbnew


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def main(src, dst):
    board = pcbnew.LoadBoard(src)

    polys = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(polys, True)
    if polys.OutlineCount() != 1:
        sys.exit(f"expected 1 board outline, got {polys.OutlineCount()}")
    line = polys.Outline(0)
    outline = []
    for i in range(line.PointCount()):
        p = line.CPoint(i)
        outline.append([mm(p.x), -mm(p.y)])

    parts = []
    for fp in board.GetFootprints():
        pos = fp.GetPosition()
        parts.append({
            "ref": fp.GetReference(),
            "kind": str(fp.GetFPID().GetLibItemName()),
            "x": mm(pos.x),
            "y": -mm(pos.y),
            # KiCad 표시 기준 반시계 각도. y를 뒤집어도 평면도에서 같은 방향(반시계)
            "rot": round(fp.GetOrientationDegrees(), 4),
            "side": "B" if fp.IsFlipped() else "F",
        })

    json.dump({"source": src, "outline": outline, "parts": parts},
              open(dst, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
