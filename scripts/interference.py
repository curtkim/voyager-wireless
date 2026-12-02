"""간섭 검사: 케이스(tray/plate/cover) ↔ PCB 부품, 배터리, 리셋 스위치 (FreeCAD 헤드리스).

usage: freecadcmd -c "exec(open('scripts/interference.py').read())"
입력: output/case/<side>_*.step, <side>_meta.json, output/assembly/pcb_<side>.step, output/models/*.step
출력: 'INTERF <side> <n>' 와 겹치는 부피(mm^3) 목록. 하나라도 있으면 output/assembly/INTERFERENCE 파일 생성.
"""
import json
import os

import FreeCAD as App
import Part

V = App.Vector
total = 0
for side in ('left','right'):
    meta=json.load(open(f'output/case/{side}_meta.json'))
    case={n:Part.read(f'output/case/{side}_{n}.step') for n in ('tray','plate','cover')}
    pcb=Part.read(f'output/assembly/pcb_{side}.step'); pcb.translate(V(0,0,meta['z_pcb_bot']))
    comps=[s for s in pcb.Solids if s.Volume<5000]   # 보드 제외
    board=[s for s in pcb.Solids if s.Volume>=5000][0]
    b=meta['battery']; bat=Part.makeBox(12,30,4,V(b['x']-6,b['y']-15,meta['z_pcb_top']))
    r=meta['reset']; rst=Part.read('output/models/tact_pts636.step'); rst.rotate(V(),V(0,0,1),r['rot']); rst.translate(V(r['x'],r['y'],meta['z_pcb_top']))
    items=[('comp%d'%i,s) for i,s in enumerate(comps)]+[('battery',bat),('reset',rst)]
    hits=[]
    for cn,cs in case.items():
        for n,s in items+[('board',board)]:
            if not cs.BoundBox.intersect(s.BoundBox): continue
            v=cs.common(s).Volume
            if v>0.01:
                bb=s.BoundBox; hits.append((cn,n,round(v,2),(round(bb.XLength,1),round(bb.YLength,1),round(bb.ZLength,1)),(round(bb.Center.x,1),round(bb.Center.y,1))))
    # 배터리 vs 부품
    for n,s in items:
        if n=='battery': continue
        v=bat.common(s).Volume
        if v>0.01: hits.append(('battery',n,round(v,2),None,None))
    print('INTERF', side, len(hits))
    for h in hits[:30]:
        print('INTERF  ', h)
    total += len(hits)

flag = 'output/assembly/INTERFERENCE'
if total:
    open(flag, 'w').write(f'{total} interference(s)\n')
elif os.path.exists(flag):
    os.remove(flag)
