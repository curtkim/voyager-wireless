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

      # ergogen . -o output --svg  (footprints/ 폴더를 쓰려면 디렉터리를 넘겨야 함)
      build = pkgs.writeShellApplication {
        name = "build";
        runtimeInputs = [ pkgs.ergogen ];
        text = ''
          if [ ! -f footprints/ceoloide/switch_choc_v1_v2.js ]; then
            echo "footprints submodule missing: run 'git submodule update --init'" >&2
            exit 1
          fi
          rm -rf output
          ergogen . -o output --svg "$@"
        '';
      };
    in {
      packages.${system} = {
        konnect = konnect.packages.${system}.konnect;
        inherit build;

        default = pkgs.symlinkJoin {
          name = "voyager-wireless-tools";
          paths = tools;
        };
      };

      apps.${system}.build = {
        type = "app";
        program = "${build}/bin/build";
      };

      devShells.${system}.default = pkgs.mkShell {
        packages = tools ++ [ build ];
      };
    };
}
