"""FreeCAD 조립 파일 생성 (FreeCAD GUI를 offscreen으로 실행 — 색/조인트 저장에 GUI 필요).

usage: ASM_SIDE=left QT_QPA_PLATFORM=offscreen freecad scripts/assembly.py

입력
  output/assembly/pcb_<side>.step   KiCad가 내보낸 PCB + 부품 3D 모델 (scripts/assembly.sh)
  output/case/<side>_{tray,plate,cover}.step, <side>_meta.json   (scripts/case.py)
  output/models/{battery_401230,tact_pts636}.step                 (scripts/models.py)
출력
  output/assembly/voyager_<side>.FCStd   Assembly(전 부품 Grounded) + 색상
  output/assembly/voyager_<side>.png     미리보기 (가능한 경우)
"""
import json
import os
import sys
import traceback

import FreeCAD as App
import FreeCADGui as Gui
import ImportGui
import Part

V = App.Vector
ROOT = os.getcwd()
SIDE = os.environ["ASM_SIDE"]
OUT = os.path.join(ROOT, "output", "assembly")

COLORS = {
    "tray": (0.30, 0.33, 0.38),
    "plate": (0.85, 0.85, 0.82),
    "cover": (0.85, 0.85, 0.82),
    "battery": (0.20, 0.35, 0.75),
    "reset": (0.15, 0.15, 0.15),
}
# KiCad STEP 안의 부품 이름(모델 파일명) → 색
MODEL_COLORS = {
    "choc_v": (0.15, 0.15, 0.15),
    "keycap_": (0.93, 0.92, 0.88),
    "d_sod-": (0.10, 0.10, 0.10),
    "choc_socket": (0.95, 0.95, 0.95),
    "supermini": (0.10, 0.25, 0.60),
    "power_switch": (0.75, 0.75, 0.78),
    "jst_ph": (0.95, 0.93, 0.85),
}

# KiCad STEP 부품 이름(모델 파일명) → PCB 아래 그룹.
# FreeCAD는 이름이 겹치면 끝 숫자를 올림(choc_v1 → choc_v2, D_SOD-123 → D_SOD-124) → 앞부분으로 매칭
GROUPS = [
    ("keycap_", "Keycaps"),
    ("choc_socket", "Sockets"),
    ("choc_v", "Switches"),
    ("d_sod-", "Diodes"),
    ("supermini", "Electronics"),
    ("power_switch", "Electronics"),
    ("jst_ph", "Electronics"),
]


def color(obj, rgb):
    vo = obj.ViewObject
    if vo is not None and hasattr(vo, "ShapeAppearance"):
        vo.ShapeAppearance = [App.Material(DiffuseColor=rgb)]


def add_shape(doc, asm, name, shape, rgb, z=0.0):
    obj = doc.addObject("Part::Feature", name)
    shape = shape.copy()
    shape.translate(V(0, 0, z))
    obj.Shape = shape          # Placement를 따로 지정하면 shape의 위치가 덮어써짐
    asm.addObject(obj)
    color(obj, rgb)
    return obj


def main():
    import JointObject

    meta = json.load(open(os.path.join(ROOT, "output", "case", f"{SIDE}_meta.json")))
    doc = App.newDocument(f"voyager_{SIDE}")
    asm = doc.addObject("Assembly::AssemblyObject", "Assembly")
    joints = asm.newObject("Assembly::JointGroup", "Joints")

    parts = []
    for name in ("tray", "plate", "cover"):
        shape = Part.read(os.path.join(ROOT, "output", "case", f"{SIDE}_{name}.step"))
        parts.append(add_shape(doc, asm, name.capitalize(), shape, COLORS[name]))

    # PCB + 부품 (KiCad STEP: 보드 아랫면 z=0 → 케이스의 PCB 아랫면 높이로)
    before = set(o.Name for o in doc.Objects)
    ImportGui.insert(os.path.join(OUT, f"pcb_{SIDE}.step"), doc.Name)
    new = [o for o in doc.Objects if o.Name not in before]
    tops = [o for o in new if not any(o in p.OutList for p in new if p is not o)]
    pcb = doc.addObject("App::Part", "PCB")
    for o in tops:
        pcb.addObject(o)
    pcb.Placement = App.Placement(V(0, 0, meta["z_pcb_bot"]), App.Rotation())
    asm.addObject(pcb)
    parts.append(pcb)
    # 부품 그룹: 이름(= 모델 파일명)으로 분류해 PCB 아래 그룹으로 옮김 (전역 위치 보존)
    groups = {}
    for o in list(new):
        if not o.isDerivedFrom("App::Part"):
            continue
        label = o.Label.lower()
        gname = next((g for key, g in GROUPS if label.startswith(key)), None)
        if gname is None:
            continue
        if gname not in groups:
            groups[gname] = pcb.newObject("App::DocumentObjectGroup", gname)
        glob = o.getGlobalPlacement()
        parent = o.getParentGeoFeatureGroup()
        if parent is not None:
            parent.removeObject(o)
        groups[gname].addObject(o)
        o.Placement = pcb.Placement.inverse().multiply(glob)
    for g in groups.values():
        print(f"ASM group {g.Label}: {len(g.Group)}")

    for o in new:   # 이름은 App::Part 컨테이너에, 형상은 하위 Part::Feature 에 있음
        label = o.Label.lower()
        for key, rgb in MODEL_COLORS.items():
            if label.startswith(key):
                for child in [o] + o.OutListRecursive:
                    if child.isDerivedFrom("Part::Feature"):
                        color(child, rgb)

    # 배터리 (PCB 윗면에 붙임), 리셋 스위치 (footprint에 모델 옵션이 없어 여기서 배치)
    models = os.path.join(ROOT, "output", "models")
    b = meta["battery"]
    bat = Part.read(os.path.join(models, "battery_401230.step"))
    bat.translate(V(b["x"], b["y"], meta["z_pcb_top"]))
    parts.append(add_shape(doc, asm, "Battery", bat, COLORS["battery"]))
    r = meta["reset"]
    rst = Part.read(os.path.join(models, "tact_pts636.step"))
    rst.rotate(V(0, 0, 0), V(0, 0, 1), r["rot"])
    rst.translate(V(r["x"], r["y"], meta["z_pcb_top"]))
    parts.append(add_shape(doc, asm, "ResetSwitch", rst, COLORS["reset"]))

    for p in parts:
        g = joints.newObject("App::FeaturePython", "Grounded_" + p.Name)
        JointObject.GroundedJoint(g, p)

    doc.recompute()
    path = os.path.join(OUT, f"voyager_{SIDE}.FCStd")
    doc.saveAs(path)
    print(f"ASM saved {path}")

    try:
        Gui.ActiveDocument.ActiveView.viewAxonometric()
        Gui.SendMsgToActiveView("ViewFit")
        Gui.ActiveDocument.ActiveView.saveImage(os.path.join(OUT, f"voyager_{SIDE}.png"), 1600, 1000, "White")
        print("ASM image saved")
    except Exception as e:  # offscreen GL가 없으면 건너뜀
        print(f"ASM image skipped: {e}")


try:
    main()
except Exception:
    traceback.print_exc()
    print("ASM FAILED")
finally:
    sys.stdout.flush()
    os._exit(0)
