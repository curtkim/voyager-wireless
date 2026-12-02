"""종이 출력용 1:1 키 배열 (A4 가로 SVG, mm 단위). 손을 올려 배열을 확인하는 용도.

usage: python3 print_layout.py <case/left.json> <case/right.json> <out_dir>
출력: <out_dir>/layout_{left,right}.svg  (scripts/case.sh 에서 rsvg-convert로 PDF 변환)

출력 시 '실제 크기(100%)'로 인쇄하고, 100mm 눈금자를 자로 재서 확인.
"""
import json
import math
import os
import sys

PAGE_W, PAGE_H = 297.0, 210.0   # A4 가로
KEYCAP = 18.0                   # config.yaml kx/ky (1U 키캡)
U = 19.05
MCU_W, MCU_H = 18.0, 33.0


def rect_pts(cx, cy, w, h, rot):
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return [(cx + x * c - y * s, cy + x * s + y * c)
            for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def page(data, side, out):
    # JSON 좌표는 y 위가 + → SVG(y 아래가 +)로 뒤집고 페이지 가운데로
    xs = [x for x, _ in data["outline"]]
    ys = [y for _, y in data["outline"]]
    ox = PAGE_W / 2 - (min(xs) + max(xs)) / 2
    oy = PAGE_H / 2 + (min(ys) + max(ys)) / 2 + 5

    def tp(x, y):
        return x + ox, oy - y

    def poly(pts, **attr):
        p = " ".join(f"{a:.3f},{b:.3f}" for a, b in (tp(x, y) for x, y in pts))
        at = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attr.items())
        return f'<polygon points="{p}" {at}/>'

    el = [poly(data["outline"], fill="none", stroke="#000", stroke_width=0.3)]
    for p in data["parts"]:
        if p["kind"].startswith("switch_"):
            kw = KEYCAP + p.get("key_w", U) - U
            kh = KEYCAP + p.get("key_h", U) - U
            el.append(poly(rect_pts(p["x"], p["y"], kw, kh, p["rot"]),
                           fill="#eee", stroke="#000", stroke_width=0.25))
            x, y = tp(p["x"], p["y"])
            el.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="0.6" fill="#000"/>')
        elif p["kind"].startswith("mcu_"):
            el.append(poly(rect_pts(p["x"], p["y"], MCU_W, MCU_H, p["rot"]),
                           fill="none", stroke="#36c", stroke_width=0.25, stroke_dasharray="1.5,1"))
            x, y = tp(p["x"], p["y"])
            el.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="3.5" text-anchor="middle" fill="#36c">MCU</text>')

    # 100mm 눈금자 + 제목
    rx, ry = 15.0, PAGE_H - 12.0
    el.append(f'<line x1="{rx}" y1="{ry}" x2="{rx + 100}" y2="{ry}" stroke="#000" stroke-width="0.4"/>')
    for i in range(11):
        h = 3 if i % 5 == 0 else 1.8
        el.append(f'<line x1="{rx + i * 10}" y1="{ry}" x2="{rx + i * 10}" y2="{ry - h}" stroke="#000" stroke-width="0.3"/>')
    el.append(f'<text x="{rx + 50}" y="{ry + 5}" font-size="3.5" text-anchor="middle">100 mm — 자로 재서 정확히 100mm인지 확인</text>')
    el.append(f'<text x="15" y="12" font-size="5">voyager-wireless {side} — 1:1 (실제 크기 100%로 인쇄)</text>')
    el.append(f'<text x="15" y="18" font-size="3.2" fill="#555">키캡 {KEYCAP:.0f}x{KEYCAP:.0f}mm (엄지 t2는 세로 1.5U), 키 간격 19.05mm, 점 = 스위치 중심, 실선 = PCB 외곽</text>')

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}mm" height="{PAGE_H}mm" '
           f'viewBox="0 0 {PAGE_W} {PAGE_H}" font-family="sans-serif">\n'
           f'<rect width="{PAGE_W}" height="{PAGE_H}" fill="#fff"/>\n' + "\n".join(el) + "\n</svg>\n")
    open(out, "w").write(svg)
    print(out)


os.makedirs(sys.argv[3], exist_ok=True)
for path, side in ((sys.argv[1], "left"), (sys.argv[2], "right")):
    page(json.load(open(path)), side, os.path.join(sys.argv[3], f"layout_{side}.svg"))
