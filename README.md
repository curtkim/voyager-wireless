# voyager-wireless
voyager(https://www.zsa.io/voyager) split 키보드 PCB/케이스를 [ergogen](https://ergogen.xyz)으로 생성하는 프로젝트입니다. `config.yaml`이 소스이고, 산출물(`output/`)은 커밋하지 않습니다.

툴체인은 Nix flake로 고정되어 있습니다 — ergogen, KiCAD, FreeCAD, Konnect

## reference
- https://github.com/carrefinho/forager

## notes
- voyager의 keycap, switch, layout을 최대한 유지함. config.yaml은 참조용임
- footprints에 있는 부품을 활용
- 결과물 : pcb설계, case 설계(3D printing), 필요한 부품목록
- build_guide.md를 작성해줘. 조립과정에서 주의해야 할 사항을 포함해서 

## build
```sh
git clone --recursive <repo>      # 또는 clone 후 git submodule update --init
nix run .#build                   # ergogen . -o output --svg
nix run .#route                   # build + Freerouting 자동 배선 + DRC + JLCPCB 거버 zip
nix run .#case                    # build + 키캡 간격 검사 + 케이스 STL/STEP (FreeCAD 헤드리스)
nix run .#assembly                # 간이 3D 모델 + PCB STEP + FreeCAD 조립 파일 + 간섭 검사
nix run .#all                     # 위 전부
nix develop                       # ergogen / kicad / freecad / konnect 셸
```
- 결과: `output/routed/voyager_{left,right}.kicad_pcb`(배선 완료), `output/gerbers/voyager_{left,right}.zip`(JLCPCB 업로드용)
- 케이스: `output/case/{left,right}_{tray,plate,cover}.{stl,step}`, `plate_test_*.stl`(판 구멍 시험 조각) — 치수는 `scripts/case.py` 상단 상수
- 조립 파일: `output/assembly/voyager_{left,right}.FCStd` (FreeCAD Assembly, 전 부품 Grounded), `pcb_{left,right}.step`(PCB+부품)
  - 부품 3D 모델은 외형 치수만 반영한 간이 모델(`scripts/models.py` → `output/models/`). KiCad 3D 뷰에서도 보임
- 엄지 클러스터(`thumb_rotate`, `thumb_shift_x`, `thumb_gap`)를 바꾼 뒤엔 `nix run .#all` — 배선 DRC, 키캡 간격(0.5mm 미만 실패), 케이스-부품 간섭을 자동 검사
- 부품 목록: [BOM.md](BOM.md), 조립: [build_guide.md](build_guide.md)
- PCB는 좌/우 전용 2종 (리버서블 아님). 좌/우 펌웨어 핀 매핑 동일
- `footprints/ceoloide`는 [ceoloide/ergogen-footprints](https://github.com/ceoloide/ergogen-footprints) submodule (48935f5 고정)
