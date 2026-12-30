{ stdenv }:
stdenv.mkDerivation {
  pname = "blood-session";
  version = "0.1.1";
  src = ../session/socket.c;
  dontUnpack = true;
  buildPhase = ''
    $CC -std=c17 -O2 -fPIC -Wall -Wextra -Werror -c "$src" -o socket.o
    $AR rcs libblood_session.a socket.o
  '';
  installPhase = "install -Dm644 libblood_session.a $out/lib/libblood_session.a";
}
