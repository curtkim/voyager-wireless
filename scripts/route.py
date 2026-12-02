"""KiCad <-> Freerouting bridge (pcbnew python API).

usage:
  route.py export <in.kicad_pcb> <out.kicad_pcb> <out.dsn>   # 설계 규칙 적용 후 DSN 내보내기
  route.py import <pcb.kicad_pcb> <in.ses>                  # SES(배선 결과) 가져와 저장
"""
import os
import sys

import pcbnew

MM = pcbnew.FromMM

# JLCPCB 2층 기본 공정 안에서 여유 있게
# (환경변수 ROUTE_TRACK 등으로 덮어쓰기 가능)
TRACK = float(os.environ.get("ROUTE_TRACK", 0.25))
CLEARANCE = float(os.environ.get("ROUTE_CLEARANCE", 0.15))
VIA_DIA = float(os.environ.get("ROUTE_VIA_DIA", 0.6))
VIA_DRILL = float(os.environ.get("ROUTE_VIA_DRILL", 0.3))
POWER_TRACK = float(os.environ.get("ROUTE_POWER_TRACK", 0.4))
MIN_TRACK = 0.15  # DRC 최소 선폭 (JLCPCB 최소 0.127)
POWER_NETS = ("GND", "RAW", "BAT_P", "VCC")


def apply_rules(board):
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(MIN_TRACK)
    ns = ds.m_NetSettings
    default = ns.GetDefaultNetclass()
    default.SetTrackWidth(MM(TRACK))
    default.SetClearance(MM(CLEARANCE))
    default.SetViaDiameter(MM(VIA_DIA))
    default.SetViaDrill(MM(VIA_DRILL))

    power = pcbnew.NETCLASS("Power")
    power.SetTrackWidth(MM(POWER_TRACK))
    power.SetClearance(MM(CLEARANCE))
    power.SetViaDiameter(MM(VIA_DIA))
    power.SetViaDrill(MM(VIA_DRILL))
    ns.SetNetclass("Power", power)
    for net in POWER_NETS:
        ns.SetNetclassPatternAssignment(net, "Power")
    board.SynchronizeNetsAndNetClasses(True)


def main(argv):
    cmd = argv[1]
    if cmd == "export":
        src, dst, dsn = argv[2:5]
        board = pcbnew.LoadBoard(src)
        apply_rules(board)
        board.Save(dst)
        if not pcbnew.ExportSpecctraDSN(board, dsn):
            sys.exit("DSN export failed")
    elif cmd == "import":
        pcb, ses = argv[2:4]
        board = pcbnew.LoadBoard(pcb)
        if not pcbnew.ImportSpecctraSES(board, ses):
            sys.exit("SES import failed")
        board.Save(pcb)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
