{ stdenv, openssl }:
stdenv.mkDerivation {
  pname = "blood-secrets";
  version = "0.1.3";
  src = ../secrets/crypto.c;
  dontUnpack = true;
  propagatedBuildInputs = [ openssl ];
  buildPhase = ''
    $CC -std=c17 -Wall -Wextra -Werror -O2 -fPIC -c "$src" -o crypto.o
    $AR rcs libblood_secrets.a crypto.o
  '';
  installPhase = "install -Dm644 libblood_secrets.a $out/lib/libblood_secrets.a";
}
