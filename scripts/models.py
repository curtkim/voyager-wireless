"""간이 3D 모델 생성 (FreeCAD 헤드리스) — 외형 치수만 반영한 블록 모델. 간섭/높이 확인용.

usage: freecadcmd -c "import sys; sys.argv=['models.py', '<out_dir>']; exec(open('scripts/models.py').read())"

좌표계 (KiCad 모델 규칙, 실측 확인):
  앞면(F) footprint : 모델 (x, y, z) → footprint 로컬 (x, -y), z=0 이 PCB 윗면
  뒷면(B) footprint : 모델 (x, y)   → footprint 로컬 (x, y), z 는 PCB 아랫면에서 아래로
                      (윗면에 둘 모델은 config.yaml 에서 rotate x=180, offset z=-PCB두께)
  아래 각 모델의 치수는 footprint 로컬(y 아래가 +) 기준 위치를 주석으로 남김.
"""
import os
import sys

import FreeCAD
import Part

V = FreeCAD.Vector


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def fuse(*shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out.fuse(s)
    return out.removeSplitter()


def choc_v1():
    """Kailh Choc v1 (PG1350): 아래 하우징 15x15, 위 하우징 13.8x13.8, 스템, 가운데 기둥.
    z: 0~0.8 아래 하우징(판 아래), 0.8~3.0 위 하우징(판 구멍 통과), 3.0~5.0 스템."""
    return fuse(
        box(-7.5, 7.5, -7.5, 7.5, 0, 0.8),
        box(-6.9, 6.9, -6.9, 6.9, 0.8, 3.0),
        box(-3.45, -2.25, -1.5, 1.5, 3.0, 5.0),   # 스템 두 기둥
        box(2.25, 3.45, -1.5, 1.5, 3.0, 5.0),
        cyl(0, 0, 3.2, -2.2, 0),                  # 가운데 기둥 (PCB 관통)
    )


def keycap(units_w=1.0, units_h=1.0):
    """키캡: 1U = 18x18, 폭 = 18 + (units-1)*19.05 (x = 행 방향, y = 열 방향). 아랫면 PCB 위 3.6mm, 두께 2.8mm."""
    w = 18.0 + (units_w - 1) * 19.05
    h = 18.0 + (units_h - 1) * 19.05
    return box(-w / 2, w / 2, -h / 2, h / 2, 3.6, 6.4)


def choc_socket():
    """Kailh Choc 핫스왑 소켓 (뒷면). 로컬 구멍 (0,-5.95), (5,-3.75), 패드 x=-3.275, 8.275.
    뒷면 footprint 라 모델 xy = 로컬 xy."""
    return fuse(
        box(-2.0, 6.8, -7.6, -2.1, 0, 1.85),       # 몸체
        box(-4.4, -2.0, -6.9, -5.0, 0, 0.3),       # 패드 탭 1
        box(6.8, 9.4, -4.7, -2.8, 0, 0.3),         # 패드 탭 2
    )


def supermini():
    """nRF52840 SuperMini 18x33, 기판 아랫면 PCB 위 1.0mm (핀헤더 받침 없이 납땜).
    USB-C 는 로컬 y=-16.5 쪽(보드 바깥) → 모델 y=+."""
    return fuse(
        box(-9, 9, -16.5, 16.5, 1.0, 2.0),          # 기판
        box(-4.47, 4.47, 16.5 - 7.35 + 0.7, 16.5 + 0.7, 2.0, 5.2),  # USB-C
        box(-3.5, 3.5, -2, 5, 2.0, 2.9),            # nRF52840
        box(-5, 5, -14, -10, 2.0, 2.6),             # 기타 부품
    )


def power_switch():
    """Alps SSSS811101 측면 슬라이드 스위치. 몸체 로컬 x±1.425, y±3.45, 레버 +x."""
    return fuse(
        box(-1.425, 1.425, -3.45, 3.45, 0, 1.5),
        box(1.425, 3.0, -0.75, 0.75, 0.3, 1.2),     # 레버
    )


def jst_ph_side():
    """JST S2B-PH-K-S 측면 삽입. 핀 로컬 y=0 줄, 입구는 로컬 +y(배터리 쪽) → 모델 -y."""
    return box(-3.0, 3.0, -6.0, 1.6, 0, 4.8)


def tact_pts636():
    """C&K PTS636 SM43 (THT) 6x3.5, 몸체 3.5mm, 버튼 끝 4.3mm. (footprint 에 모델 옵션이 없어 조립 파일에서만 사용)"""
    return fuse(
        box(-3.0, 3.0, -1.75, 1.75, 0, 3.5),
        box(-1.2, 1.2, -0.9, 0.9, 3.5, 4.3),
    )


def battery_401230():
    """LiPo 401230: 4 x 12 x 30 (조립 파일에서만 사용). 중심 기준, 긴 변 y."""
    return box(-6, 6, -15, 15, 0, 4.0)


MODELS = {
    "choc_v1": choc_v1,
    "keycap_1u": keycap,
    "keycap_1_5u_v": lambda: keycap(1.0, 1.5),   # 세로 1.5U (엄지 t2)
    "choc_socket": choc_socket,
    "supermini_nrf52840": supermini,
    "power_switch_ssss811101": power_switch,
    "jst_ph_s2b": jst_ph_side,
    "tact_pts636": tact_pts636,
    "battery_401230": battery_401230,
}


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name, fn in MODELS.items():
        shape = fn()
        path = os.path.join(out_dir, name + ".step")
        shape.exportStep(path)
        b = shape.BoundBox
        print(f"{path}: {b.XLength:.1f} x {b.YLength:.1f} x {b.ZLength:.1f}")


main(sys.argv[1])
