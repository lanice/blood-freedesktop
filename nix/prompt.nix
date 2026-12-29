{
  writeShellScriptBin,
  writeText,
  gcr_3,
  xvfb-run,
  xdotool,
  dejavu_fonts,
}:
let
  fonts = writeText "fonts.conf" ''
    <fontconfig><dir>${dejavu_fonts.minimal}/share/fonts/truetype</dir><cachedir prefix="xdg">fontconfig</cachedir></fontconfig>
  '';
in
writeShellScriptBin "private-prompter" ''
  set -euo pipefail
  [[ $HOME == /tmp/blood-bus.* && $XDG_RUNTIME_DIR == "$HOME" && -S $HOME/bus ]]
  [[ $DBUS_SESSION_BUS_ADDRESS == "unix:path=$HOME/bus,guid="* && $DBUS_SESSION_BUS_ADDRESS != *";"* ]]
  [[ -z ''${DISPLAY-} && -z ''${WAYLAND_DISPLAY-} ]]
  export PATH="${xdotool}/bin:$PATH"
  export FONTCONFIG_FILE=${fonts} GDK_BACKEND=x11 GTK_A11Y=none NO_AT_BRIDGE=1 GSETTINGS_BACKEND=memory
  export PROMPTER=${gcr_3}/libexec/gcr-prompter
  exec ${xvfb-run}/bin/xvfb-run -d -w 0 -s "-screen 0 1000x800x24" bash "$@"
''
