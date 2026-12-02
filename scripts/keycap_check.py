"""키캡 간격 검사 (FreeCAD 헤드리스). 엄지 클러스터 회전/이동을 바꿀 때 키캡끼리 겹치는지 확인.

usage: freecadcmd -c "import sys; sys.argv=['keycap_check.py', 'output/case/left.json', ...]; exec(open('scripts/keycap_check.py').read())"

입력: scripts/case_data.py 가 만든 JSON (스위치 위치/회전)
출력: 'KEYCAP <file> min <gap>mm' + 가까운 쌍 목록. MIN_GAP 미만이면 output/case/KEYCAP_OVERLAP 파일 생성.
키캡은 사각형(1U = KEYCAP, 폭은 key_w 반영. 모서리 둥글림 무시 → 실제보다 보수적).
"""
import json
import math
import os
import sys

import FreeCAD as App
import Part

V = App.Vector
KEYCAP = 18.0     # config.yaml kx/ky, scripts/case.py KEYCAP
MIN_GAP = 0.5     # 이보다 가까우면 실패 (일반 키 사이 간격은 19.05-18 = 1.05)
REPORT = 1.0      # 이보다 가까운 쌍은 목록에 출력


U = 19.05


def cap(sw):
    w = (KEYCAP + sw.get("key_w", U) - U) / 2   # 1.5U 등 키 폭 반영 (case_data.py 의 key_w)
    h = (KEYCAP + sw.get("key_h", U) - U) / 2
    a = math.radians(sw["rot"])
    c, s = math.cos(a), math.sin(a)
    pts = [V(sw["x"] + x * c - y * s, sw["y"] + x * s + y * c, 0)
           for x, y in ((-w, -h), (w, -h), (w, h), (-w, h), (-w, -h))]
    return Part.Face(Part.makePolygon(pts))


def check(path):
    data = json.load(open(path))
    sws = [p for p in data["parts"] if p["kind"].startswith("switch_")]
    caps = [(sw["ref"], cap(sw)) for sw in sws]
    pairs = []
    for i in range(len(caps)):
        for j in range(i + 1, len(caps)):
            (ra, fa), (rb, fb) = caps[i], caps[j]
            if fa.BoundBox.Center.distanceToPoint(fb.BoundBox.Center) > 3 * KEYCAP:
                continue
            overlap = fa.common(fb).Area
            gap = -math.sqrt(overlap) if overlap > 1e-6 else fa.distToShape(fb)[0]
            pairs.append((gap, ra, rb))
    pairs.sort()
    gmin = pairs[0][0]
    print(f"KEYCAP {path} min {gmin:.2f}mm ({len(sws)} keycaps)")
    for gap, ra, rb in pairs:
        if gap >= REPORT:
            break
        flag = "  <-- 겹침/너무 가까움" if gap < MIN_GAP else ""
        print(f"KEYCAP   {ra}-{rb}: {gap:.2f}mm{flag}")
    return gmin


bad = [p for p in sys.argv[1:] if check(p) < MIN_GAP]
flag = os.path.join("output", "case", "KEYCAP_OVERLAP")
if bad:
    open(flag, "w").write("\n".join(bad) + "\n")
elif os.path.exists(flag):
    os.remove(flag)
