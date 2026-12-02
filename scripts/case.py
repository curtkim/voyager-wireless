"""3D 프린팅 케이스 생성 (FreeCAD 헤드리스).

usage:
  freecadcmd -c "import sys; sys.argv=['case.py', '<data.json>', '<out_prefix>']; exec(open('scripts/case.py').read())"
  freecadcmd -c "import sys; sys.argv=['case.py', 'coupons', '<out_dir>']; exec(open('scripts/case.py').read())"

입력: scripts/case_data.py 가 만든 JSON (PCB 외곽선 + 부품 위치, y 위가 +)
출력: <out_prefix>_{tray,plate,cover}.{stl,step}
      coupons: <out_dir>/plate_test_<hole>.stl  (판 구멍 크기 시험용 2x2 조각)

구조 (z=0 이 책상 면)
  tray  : 바닥 + PCB 둘레 벽(윗면 = PCB 윗면) + 나사 보스.
          PCB 아래 공간에는 핫스왑 소켓/다이오드/스루홀 리드만 들어감
  plate : 스위치 격자 판(PCB 위 1.0mm, 두께 1.2mm, Choc v1 표준) + 외곽 베젤(윗면 평평).
          스위치 걸쇠가 판에 걸림. 위치맞춤 핀으로 트레이 벽에 끼움.
          출력: 윗면을 베드에 (서포트 없음)
  cover : MCU/배터리 덮개. 판의 MCU 영역 구멍에 들어가고 screw_5(MH5)로 PCB와 함께 고정.
          출력: 천장을 베드에
"""
import json
import math
import os
import sys

import FreeCAD
import Part

V = FreeCAD.Vector

# ---------------------------------------------------------------- 치수 (mm)
FLOOR = 1.5          # 바닥 두께
CAVITY = 2.5         # 바닥 윗면 ~ PCB 아랫면 (핫스왑 소켓 1.85, 리드는 1.5mm 이하로 자름)
PCB_T = 1.6
GAP = 0.5            # PCB 가장자리 ~ 벽 안쪽
WALL = 2.0           # 벽 두께
U = 19.05
STRIP_W = U          # config.yaml strip_w
MCU_H = 33.0         # config.yaml mcu_h
KEYCAP = 18.0        # config.yaml kx/ky
KEYCAP_CLEAR = 0.8   # 베젤(판보다 두꺼운 외곽) ~ 키캡 여유
MIN_WEB = 1.2        # 이보다 가는 베젤 조각은 제거
PLATE_GAP = 1.0      # PCB 윗면 ~ 판 아랫면 (Choc v1 표준)
PLATE_T = 1.2        # 판 두께 (Choc v1 표준)
PLATE_HOLE = float(os.environ.get("CASE_PLATE_HOLE", 14.0))  # 스위치 구멍 (시험 조각으로 결정)
# 스위치 풀러용 홈: 구멍 위/아래(열 방향) 가장자리 가운데. 0 이면 없음
PULLER_NOTCH_W = float(os.environ.get("CASE_PULLER_NOTCH_W", 4.5))   # 홈 폭 (가장자리 방향)
PULLER_NOTCH_D = float(os.environ.get("CASE_PULLER_NOTCH_D", 1.0))   # 홈 깊이 (구멍 밖으로)
SCREW_HEAD_CLEAR_D = 5.0   # 판 아래 키 사이 나사 머리 자리
MCU_Z = 1.0          # PCB 윗면 ~ MCU 기판 아랫면 (핀헤더 소켓 없이 직접 납땜)
COVER_INNER = 5.5    # MCU/배터리 덮개 안쪽 높이 (MCU+USB 4.2, 배터리 4.0, 리셋 ~4.3)
COVER_T = 1.5        # 덮개 천장 두께
COVER_SKIRT = 1.2    # 덮개 옆벽 두께
COVER_FIT = 0.3      # 판 구멍 ~ 덮개 사이 틈
KEEPOUT_CLEAR = 0.3  # 덮개 ~ 안쪽 부품(MCU, 배터리, JST, 스위치) 여유
# 배터리 401230 (4 x 12 x 30, 보호회로/선 여유 포함 12.5 x 31) — MCU 중심 기준 위치
BAT_W, BAT_L = 12.5, 31.0
BAT_DX, BAT_DY = 2.0, -53.0      # DX: 바깥(키 반대) 방향 +
BOSS_D = 4.4         # 나사 보스 지름 (PCB 구멍 keepout 4.6 이내)
PILOT_D = 1.7        # M2 셀프태핑 파일럿 구멍
SCREW_CLEAR_D = 2.4  # M2 통과 구멍
SCREW_HEAD_D = 4.2   # M2 머리 카운터보어
SCREW_HEAD_H = 1.4
PIN_D, PIN_L = 1.5, 1.8          # 판 위치맞춤 핀
PIN_HOLE_D, PIN_HOLE_L = 1.8, 2.2
PIN_PITCH = 35.0
USB_W, USB_H = 12.5, 6.5         # USB-C 플러그 몰드 여유
PWR_SLOT_W, PWR_SLOT_H = 8.0, 3.3
RESET_HOLE_D = 3.0

Z_PCB_BOT = FLOOR + CAVITY
Z_PCB_TOP = Z_PCB_BOT + PCB_T
Z_PLATE_BOT = Z_PCB_TOP + PLATE_GAP
Z_PLATE_TOP = Z_PLATE_BOT + PLATE_T
Z_COVER_TOP = Z_PCB_TOP + COVER_INNER + COVER_T


# ---------------------------------------------------------------- helpers
def switch_hole(x, y, rot):
    """판 스위치 구멍 + 풀러 홈 (스위치 로컬 y = 열 방향의 위/아래)."""
    hole = rect(x, y, PLATE_HOLE, PLATE_HOLE, rot)
    if PULLER_NOTCH_W > 0 and PULLER_NOTCH_D > 0:
        a = math.radians(rot)
        for sgn in (1, -1):
            dy = sgn * (PLATE_HOLE / 2 + PULLER_NOTCH_D / 2 - 0.05)   # 구멍과 살짝 겹치게
            cx, cy = x - dy * math.sin(a), y + dy * math.cos(a)
            hole = hole.fuse(rect(cx, cy, PULLER_NOTCH_W, PULLER_NOTCH_D + 0.1, rot))
    return hole


def keycap_w(sw):
    """키캡 폭: 1U 키캡(KEYCAP) + (키 폭 - U). 키 폭은 ergogen points.yaml 의 width (case_data.py)."""
    return KEYCAP + sw.get("key_w", U) - U


def keycap_h(sw):
    return KEYCAP + sw.get("key_h", U) - U


def face_from_pts(pts):
    vs = [V(x, y, 0) for x, y in pts]
    if (vs[0] - vs[-1]).Length > 1e-6:
        vs.append(vs[0])
    return Part.Face(Part.makePolygon(vs))


def offset(face, d, join=0):
    return face.makeOffset2D(d, join, False, False, False)


def faces_of(shape):
    return Part.makeCompound(shape.Faces) if len(shape.Faces) != 1 else shape.Faces[0]


def prism(face, z0, z1):
    f = face.copy()
    f.translate(V(0, 0, z0))
    return f.extrude(V(0, 0, z1 - z0))


def rect(cx, cy, w, h, rot=0.0):
    hw, hh = w / 2, h / 2
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    pts = [(cx + x * c - y * s, cy + x * s + y * c)
           for x, y in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    return face_from_pts(pts)


def union(faces):
    out = None
    for f in faces:
        out = f if out is None else out.fuse(f)
    return out


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def export(shape, path, step=True):
    shape = shape.removeSplitter()
    if step:
        shape.exportStep(path + ".step")
    shape.exportStl(path + ".stl")
    return shape


def points_along(wire, pitch, avoid):
    """wire 위에 pitch 간격 점들 (avoid(p)가 True면 건너뜀)."""
    n = max(1, int(wire.Length // pitch))
    return [p for p in wire.discretize(Number=n + 1)[:-1] if not avoid(p)]


def dims(sh):
    b = sh.BoundBox
    return f"{b.XLength:.1f} x {b.YLength:.1f} x {b.ZLength:.1f} mm (valid={sh.isValid()}, solids={len(sh.Solids)})"


# ---------------------------------------------------------------- case
def build(data_path, prefix):
    data = json.load(open(data_path))
    parts = {p["ref"]: p for p in data["parts"]}
    pcb = face_from_pts(data["outline"])

    inner = offset(pcb, GAP)
    outer = offset(pcb, GAP + WALL)
    wall_mid = offset(pcb, GAP + WALL / 2).OuterWire

    mcu = parts["MCU1"]
    pwr = parts["PWR1"]
    rst = parts["RST1"]
    screws = [p for p in data["parts"] if p["kind"] == "mounting_hole_npth"]
    switches = [p for p in data["parts"] if p["kind"].startswith("switch_")]
    cover_screw = parts["MH5"]

    # 키 쪽 방향: MCU가 보드 중심보다 오른쪽이면 키는 왼쪽(-x)
    cx = sum(x for x, _ in data["outline"]) / len(data["outline"])
    keys_dir = -1 if mcu["x"] > cx else 1

    strip_top = mcu["y"] + MCU_H / 2
    strip_key_edge = mcu["x"] + keys_dir * STRIP_W / 2
    bat_y = mcu["y"] + BAT_DY
    cover_bot = bat_y - BAT_L / 2 - COVER_SKIRT - 1.0

    # ---------------- tray
    tray = prism(outer, 0, FLOOR)
    tray = tray.fuse(prism(outer, FLOOR, Z_PCB_TOP).cut(prism(inner, FLOOR, Z_PCB_TOP)))
    for s in screws:
        tray = tray.fuse(cyl(s["x"], s["y"], BOSS_D, FLOOR - 0.01, Z_PCB_BOT))
    for s in screws:
        tray = tray.cut(cyl(s["x"], s["y"], PILOT_D, 0.6, Z_PCB_BOT + 0.01))

    # ---------------- 영역 계산
    caps = union(rect(sw["x"], sw["y"], keycap_w(sw) + 2 * KEYCAP_CLEAR, keycap_h(sw) + 2 * KEYCAP_CLEAR, sw["rot"])
                 for sw in switches)
    bezel = faces_of(outer.cut(caps))
    bezel = offset(offset(bezel, -MIN_WEB / 2), MIN_WEB / 2)    # 가는 조각 제거

    # MCU/배터리 덮개 영역: 키 쪽 가장자리 ~ 바깥, strip 위 ~ 배터리 아래 (∩ 베젤)
    far = 30.0
    x_a = strip_key_edge - keys_dir * 0.6
    x_b = mcu["x"] - keys_dir * (STRIP_W / 2 + far)
    raised = face_from_pts([(min(x_a, x_b), cover_bot), (max(x_a, x_b), cover_bot),
                            (max(x_a, x_b), strip_top + far), (min(x_a, x_b), strip_top + far)])
    raised = faces_of(raised.common(bezel))
    raised = max(raised.Faces, key=lambda f: f.Area)

    holes = union(switch_hole(sw["x"], sw["y"], sw["rot"]) for sw in switches)
    head_holes = union(face_from_pts([(s["x"] + SCREW_HEAD_CLEAR_D / 2 * math.cos(t), s["y"] + SCREW_HEAD_CLEAR_D / 2 * math.sin(t))
                                      for t in [i * math.pi / 24 for i in range(48)]])
                       for s in screws if s is not cover_screw)
    raised_clear = offset(raised, COVER_FIT)

    # ---------------- plate: 격자 판(PCB+1.0 ~ +2.2) + 베젤(PCB 윗면 ~ 판 윗면)
    plate_fp = faces_of(outer.cut(holes).cut(raised_clear).cut(head_holes))
    bezel_fp = faces_of(bezel.cut(raised_clear))
    plate = prism(plate_fp, Z_PLATE_BOT, Z_PLATE_TOP)
    plate = plate.fuse(prism(bezel_fp, Z_PCB_TOP, Z_PLATE_TOP))

    # ---------------- cover
    cover = prism(raised, Z_PCB_TOP, Z_COVER_TOP)
    cover = cover.cut(prism(offset(raised, -COVER_SKIRT), Z_PCB_TOP - 0.1, Z_COVER_TOP - COVER_T))
    s = cover_screw
    cover = cover.fuse(cyl(s["x"], s["y"], 5.0, Z_PCB_TOP, Z_COVER_TOP))
    cover = cover.cut(cyl(s["x"], s["y"], SCREW_CLEAR_D, Z_PCB_TOP - 0.1, Z_COVER_TOP + 0.1))
    cover = cover.cut(cyl(s["x"], s["y"], SCREW_HEAD_D, Z_COVER_TOP - SCREW_HEAD_H, Z_COVER_TOP + 0.1))
    cover = cover.cut(cyl(rst["x"], rst["y"], RESET_HOLE_D, Z_PCB_TOP, Z_COVER_TOP + 0.1))

    # 덮개 안 부품 자리 비우기 (옆벽이 MCU 기판/배터리 모서리를 파고들지 않도록; scripts/models.py 외형 + 여유)
    def keepout(part, dx, dy, w, h, height):
        a = math.radians(part["rot"])
        c, s_ = math.cos(a), math.sin(a)
        x = part["x"] + dx * c - dy * s_
        y = part["y"] + dx * s_ + dy * c
        return prism(rect(x, y, w + 2 * KEEPOUT_CLEAR, h + 2 * KEEPOUT_CLEAR, part["rot"]),
                     Z_PCB_TOP - 0.1, Z_PCB_TOP + height + KEEPOUT_CLEAR)

    bat_part = {"x": mcu["x"] - keys_dir * BAT_DX, "y": bat_y, "rot": 0.0}
    for ko in (keepout(mcu, 0, 0.35, 18.0, 33.7, MCU_Z + 1.0 + 3.2),   # 기판 + USB-C 돌출
               keepout(bat_part, 0, 0, BAT_W, BAT_L, 4.0),
               keepout(parts["JST1"], 0, -2.2, 6.0, 7.6, 4.8),
               keepout(rst, 0, 0, 6.0, 3.5, 4.3),
               keepout(pwr, 0.79, 0, 4.4, 6.9, 1.5)):
        cover = cover.cut(ko)

    # ---------------- 개구부 (전 부품 공통)
    usb_zc = Z_PCB_TOP + MCU_Z + 1.6
    usb = box(mcu["x"] - USB_W / 2, mcu["x"] + USB_W / 2,
              strip_top - 3, strip_top + 15,
              usb_zc - USB_H / 2, usb_zc + USB_H / 2)
    a = math.radians(pwr["rot"])
    dx, dy = math.cos(a), math.sin(a)            # 레버 방향(footprint +x)
    slot_len = 12.0
    slot_c = (pwr["x"] + dx * (1 + slot_len / 2), pwr["y"] + dy * (1 + slot_len / 2))
    slot = prism(rect(slot_c[0], slot_c[1], slot_len, PWR_SLOT_W, pwr["rot"]),
                 Z_PCB_TOP - 0.3, Z_PCB_TOP - 0.3 + PWR_SLOT_H)
    for cut in (usb, slot):
        tray = tray.cut(cut)
        plate = plate.cut(cut)
        cover = cover.cut(cut)

    # ---------------- 위치맞춤 핀 (판 아래 → 트레이 벽 윗면 구멍), 덮개 영역 제외
    raised_big = offset(raised, 3.0)

    def avoid(p):
        return raised_big.isInside(V(p.x, p.y, 0), 1e-6, True)

    pins = points_along(wall_mid, PIN_PITCH, avoid)
    for p in pins:
        tray = tray.cut(cyl(p.x, p.y, PIN_HOLE_D, Z_PCB_TOP - PIN_HOLE_L, Z_PCB_TOP + 0.1))
        plate = plate.fuse(cyl(p.x, p.y, PIN_D, Z_PCB_TOP - PIN_L, Z_PCB_TOP + 0.01))

    # 조립 파일(scripts/assembly.py)용 메타 정보
    json.dump({
        "z_pcb_bot": Z_PCB_BOT, "z_pcb_top": Z_PCB_TOP,
        "z_plate": [Z_PLATE_BOT, Z_PLATE_TOP], "z_cover_top": Z_COVER_TOP,
        "battery": {"x": mcu["x"] - keys_dir * BAT_DX, "y": bat_y, "w": BAT_W, "l": BAT_L},
        "reset": {"x": rst["x"], "y": rst["y"], "rot": rst["rot"]},
    }, open(prefix + "_meta.json", "w"), indent=1)

    tray = export(tray, prefix + "_tray")
    plate = export(plate, prefix + "_plate")
    cover = export(cover, prefix + "_cover")

    print(f"{prefix}: tray {dims(tray)}; plate {dims(plate)}; cover {dims(cover)}; pins {len(pins)}; "
          f"z: pcb_top {Z_PCB_TOP:.1f}, plate {Z_PLATE_BOT:.1f}-{Z_PLATE_TOP:.1f}, cover {Z_COVER_TOP:.1f}")


# ---------------------------------------------------------------- 판 구멍 시험 조각
def coupons(out_dir, sizes=(13.8, 13.9, 14.0, 14.1, 14.2)):
    border = 3.0
    w = 2 * U + 2 * border
    for h in sizes:
        global PLATE_HOLE
        PLATE_HOLE = h
        c = Part.makeBox(w, w, PLATE_T)
        for i in range(2):
            for j in range(2):
                hole = switch_hole(border + U / 2 + i * U, border + U / 2 + j * U, 0.0)
                c = c.cut(prism(hole, -0.1, PLATE_T + 0.1))
        # 크기 표시: 가장자리 노치 개수 = (h-13.7)*10
        for k in range(int(round((h - 13.7) * 10))):
            c = c.cut(Part.makeBox(1.0, 1.6, PLATE_T + 0.2, V(border + k * 2.0, -0.1, -0.1)))
        path = os.path.join(out_dir, f"plate_test_{h:.1f}")
        export(c, path, step=False)
        print(f"{path}.stl")


if sys.argv[1] == "coupons":
    coupons(sys.argv[2])
else:
    build(sys.argv[1], sys.argv[2])
