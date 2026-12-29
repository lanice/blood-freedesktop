{
  writeShellScriptBin,
  adwaita-icon-theme,
  xdg-desktop-portal,
  xdg-desktop-portal-gtk,
  glib,
  dejavu_fonts,
  lib,
  xdotool,
  shared-mime-info,
  gsettings-desktop-schemas,
  gtk3,
  xvfb-run,
  writeText,
}:
let
  schemas = lib.concatMapStringsSep ":" (p: "${p}/share/gsettings-schemas/${p.name}") [
    gtk3
    gsettings-desktop-schemas
  ];
  fonts = writeText "fonts.conf" ''
    <fontconfig><dir>${dejavu_fonts.minimal}/share/fonts/truetype</dir><cachedir prefix="xdg">fontconfig</cachedir></fontconfig>
  '';
in
writeShellScriptBin "real-portal" ''
  set -euo pipefail
  [[ $HOME == /tmp/blood-bus.* && $DBUS_SESSION_BUS_ADDRESS == "unix:path=$HOME/bus,guid="* ]]
  [[ $DBUS_SESSION_BUS_ADDRESS != *";"* && $XDG_RUNTIME_DIR == "$HOME" && -S $HOME/bus && -z ''${DISPLAY-} ]]
  export XDG_DATA_DIRS="${schemas}:${adwaita-icon-theme}/share:${shared-mime-info}/share:${xdg-desktop-portal-gtk}/share"
  export XDG_CURRENT_DESKTOP=BloodTest FONTCONFIG_FILE=${fonts}
  export GSETTINGS_BACKEND=memory GTK_A11Y=none NO_AT_BRIDGE=1 GDK_BACKEND=x11
  export PATH="${
    lib.makeBinPath [
      glib.bin
      xdotool
    ]
  }:$PATH"
  mkdir -p "$XDG_CONFIG_HOME/xdg-desktop-portal"
  printf '[preferred]\ndefault=gtk\n' > "$XDG_CONFIG_HOME/xdg-desktop-portal/portals.conf"
  ${xvfb-run}/bin/xvfb-run -d -w 0 -s "-screen 0 1400x900x24" bash -euc '
    cd "$HOME"
    trap "jobs -p | xargs -r kill 2>/dev/null || true" EXIT
    ${xdg-desktop-portal-gtk}/libexec/xdg-desktop-portal-gtk &
    gdbus wait --session --timeout 6 org.freedesktop.impl.portal.desktop.gtk
    ${xdg-desktop-portal}/libexec/xdg-desktop-portal &
    gdbus wait --session --timeout 10 org.freedesktop.portal.Desktop
    mkdir "A folder + percent%"
    "$1" 2>choice &
    app=$!
    window=$(timeout 8 xdotool search --sync --onlyvisible --name "Choose one folder")
    sleep .4
    xdotool windowfocus "$window" mousemove --window "$window" 49 59 click 1
    sleep .5
    xdotool mousemove --window "$window" 230 85 click 1
    sleep .3
    xdotool key alt+s
    sleep .3
    wait "$app"
    grep -Fxq "$HOME/A folder + percent%" choice
    "$1" &
    app=$!
    window=$(timeout 8 xdotool search --sync --onlyvisible --name "Choose one folder")
    sleep .4
    xdotool windowfocus "$window" key Escape
    result=0
    wait "$app" || result=$?
    test "$result" = 2
    echo "Real GTK portal folder selection and Escape passed"
  ' bash "$1"
''
