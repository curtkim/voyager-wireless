"""PCB(.kicad_pcb)에서 케이스 설계에 필요한 형상 데이터를 JSON으로 추출 (pcbnew python API).

usage: case_data.py <board.kicad_pcb> <out.json> [points.yaml]

points.yaml(ergogen --debug 출력)을 주면 스위치마다 키 폭/높이(key_w, key_h, mm)를 붙임.

좌표계: mm, KiCad의 y(아래가 +)를 뒤집어 y 위가 + 인 평면도 좌표로 저장.
"""
import json
import math
import sys

import pcbnew

try:
    import yaml
except ImportError:  # points.yaml 없이도 동작 (키 폭 = 기본값)
    yaml = None


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def key_sizes(points_path):
    """ergogen points.yaml → [(x, y, width, height)] (y 위가 +, KiCad 와 같은 평면도 좌표)."""
    if not points_path or yaml is None:
        return []
    pts = yaml.safe_load(open(points_path))
    return [(p["x"], p["y"], p["meta"]["width"], p["meta"]["height"]) for p in pts.values()]


def main(src, dst, points_path=None):
    board = pcbnew.LoadBoard(src)
    sizes = key_sizes(points_path)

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
        if parts[-1]["kind"].startswith("switch_") and sizes:
            x, y = parts[-1]["x"], parts[-1]["y"]
            px, py, w, h = min(sizes, key=lambda k: math.hypot(k[0] - x, k[1] - y))
            if math.hypot(px - x, py - y) < 0.01:
                parts[-1]["key_w"], parts[-1]["key_h"] = round(w, 4), round(h, 4)

    json.dump({"source": src, "outline": outline, "parts": parts},
              open(dst, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
