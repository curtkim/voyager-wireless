{
  description = "voyager-wireless: ergogen split keyboard (Voyager layout, BLE)";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
    konnect.url = "github:mixelpixx/Konnect";
  };

  outputs = { self, nixpkgs, konnect }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };

      tools = with pkgs; [
        ergogen
        kicad
        freecad
        konnect.packages.${system}.konnect
      ];

      # ergogen . -o output --svg --debug  (points.yaml 은 케이스 스크립트가 키 폭을 읽는 데 사용; footprints/ 폴더를 쓰려면 디렉터리를 넘겨야 함)
      build = pkgs.writeShellApplication {
        name = "build";
        runtimeInputs = [ pkgs.ergogen ];
        text = ''
          if [ ! -f footprints/ceoloide/switch_choc_v1_v2.js ]; then
            echo "footprints submodule missing: run 'git submodule update --init'" >&2
            exit 1
          fi
          # ergogen 산출물만 지움 (routed/, gerbers/, case/ 는 유지)
          rm -rf output/pcbs output/outlines output/cases output/points output/source
          ergogen . -o output --svg --debug "$@"
        '';
      };

      # build + Freerouting 자동 배선 + DRC + 거버 (scripts/route.sh)
      route = pkgs.writeShellApplication {
        name = "route";
        runtimeInputs = [ build pkgs.freerouting pkgs.kicad pkgs.python3 ];
        text = ''
          export PYTHONPATH=${pcbnewPath}''${PYTHONPATH:+:$PYTHONPATH}
          build
          bash scripts/route.sh "$@"
        '';
      };

      pcbnewPath = "${pkgs.kicad.base}/lib/${pkgs.python3.libPrefix}/site-packages";

      # build + 케이스 STL/STEP (scripts/case.sh)
      case_ = pkgs.writeShellApplication {
        name = "build-case";
        runtimeInputs = [ build pkgs.freecad (pkgs.python3.withPackages (p: [ p.pyyaml ])) pkgs.librsvg ];
        text = ''
          export PYTHONPATH=${pcbnewPath}''${PYTHONPATH:+:$PYTHONPATH}
          build
          bash scripts/case.sh
        '';
      };

      # 간이 3D 모델 + PCB STEP + FreeCAD 조립 파일 (scripts/assembly.sh, build 안 함)
      assembly = pkgs.writeShellApplication {
        name = "assembly";
        runtimeInputs = [ pkgs.freecad pkgs.kicad ];
        text = ''
          bash scripts/assembly.sh
        '';
      };

      # build + 배선/거버 + 케이스 + 조립 파일 전부
      all = pkgs.writeShellApplication {
        name = "all";
        runtimeInputs = [ route case_ assembly ];
        text = ''
          route
          build-case
          assembly
        '';
      };
    in {
      packages.${system} = {
        konnect = konnect.packages.${system}.konnect;
        inherit build route assembly all;
        case = case_;

        default = pkgs.symlinkJoin {
          name = "voyager-wireless-tools";
          paths = tools;
        };
      };

      apps.${system} = {
        build = { type = "app"; program = "${build}/bin/build"; };
        route = { type = "app"; program = "${route}/bin/route"; };
        case = { type = "app"; program = "${case_}/bin/build-case"; };
        assembly = { type = "app"; program = "${assembly}/bin/assembly"; };
        all = { type = "app"; program = "${all}/bin/all"; };
      };

      devShells.${system}.default = pkgs.mkShell {
        packages = tools ++ [ build route case_ pkgs.freerouting ];
      };
    };
}
