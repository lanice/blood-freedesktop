{
  description = "Blood clients for Linux desktop services";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  outputs =
    { self, nixpkgs }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      blood = pkgs.stdenv.mkDerivation {
        pname = "blood";
        version = "0.0.28";
        src = pkgs.fetchurl {
          url = "https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-linux-x86_64.tar.gz";
          hash = "sha256-ZyL0jsBAcBdZXAU5aCB3EyOFYHcQ8WV+N2aISmSDNls=";
        };
        nativeBuildInputs = [ pkgs.autoPatchelfHook ];
        # The archive has no top directory. Unpacked in the build directory, it would mix
        # with stdenv's env-vars, which refers to the whole build environment.
        dontUnpack = true;
        dontBuild = true;
        dontStrip = true;
        installPhase = ''
          runHook preInstall
          mkdir -p $out/bin $out/lib/blood
          tar -xzf $src -C $out/lib/blood
          ln -s $out/lib/blood/blood $out/bin/blood
          runHook postInstall
        '';
      };
      session = pkgs.callPackage ./nix/session.nix { };
      secrets = pkgs.callPackage ./nix/secrets.nix { };
      clang = pkgs.llvmPackages_21.clang;
      compiler = [
        blood
        clang
        pkgs.gitMinimal
        pkgs.cacert
      ];
      tools = compiler ++ [
        (pkgs.callPackage ./nix/portal.nix { })
        (pkgs.callPackage ./nix/prompt.nix { })
        pkgs.nixfmt
        pkgs.ruff
        pkgs.shellcheck
        pkgs.dbus
        pkgs.gnome-keyring
        pkgs.glib.bin
        (pkgs.python3.withPackages (p: [ p.dbus-fast ]))
      ];
      deps = pkgs.stdenvNoCC.mkDerivation {
        name = "blood-freedesktop-deps-${
          builtins.substring 0 12 (builtins.hashFile "sha256" ./package.lock)
        }";
        src = self;
        nativeBuildInputs = [
          blood
          pkgs.gitMinimal
          pkgs.cacert
        ];
        outputHashMode = "recursive";
        outputHash = "sha256-e/tGv/gZuEzaDDCIVkoOV6143zK7NbzqYhyN7kmiJg4=";
        dontFixup = true;
        buildPhase = ''
          export HOME=$TMPDIR BLOOD_TOOLCHAIN=local BLOOD_PKG_CACHE=$TMPDIR/packages
          blood pkg fetch
        '';
        installPhase = ''
          rm -r "$BLOOD_PKG_CACHE/git"
          cp -r "$BLOOD_PKG_CACHE" "$out"
        '';
      };
      env = {
        BLOOD_TOOLCHAIN = "local";
        NIX_NO_SELF_RPATH = "1";
        BLOOD_CC = "${clang}/bin/clang";
      };
      cryptoHook = ''export NIX_LDFLAGS="-rpath ${pkgs.openssl.out}/lib $NIX_LDFLAGS"'';
    in
    {
      packages.x86_64-linux.blood = blood;
      packages.x86_64-linux.default = session;
      packages.x86_64-linux.secrets = secrets;
      checks.x86_64-linux.private =
        pkgs.runCommand "blood-freedesktop-check"
          (
            env
            // {
              nativeBuildInputs = tools;
              buildInputs = [
                session
                secrets
              ];
            }
          )
          ''
            ${cryptoHook}
            export HOME=$TMPDIR BLOOD_PKG_CACHE=$TMPDIR/packages BLOOD_OFFLINE=1
            cp -r --no-preserve=mode ${deps} "$BLOOD_PKG_CACHE"
            cp -r ${self} source
            chmod -R u+w source
            cd source
            patchShebangs scripts
            scripts/check
            touch "$out"
          '';
      # Minimal shells for applications. Only contributors need the private
      # daemons, virtual displays and Python test peers below.
      devShells.x86_64-linux.portal = pkgs.mkShell (
        env
        // {
          packages = compiler;
          buildInputs = [ session ];
        }
      );
      devShells.x86_64-linux.secrets = pkgs.mkShell (
        env
        // {
          packages = compiler;
          buildInputs = [
            session
            secrets
          ];
          shellHook = cryptoHook;
        }
      );
      devShells.x86_64-linux.default = pkgs.mkShell (
        env
        // {
          buildInputs = [
            session
            secrets
          ];
          shellHook = cryptoHook;
          packages = tools;
        }
      );
    };
}
