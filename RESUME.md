# v0.1.0 candidate

- Started from an absent sibling and SirenSynth e8a0f66 (unrelated untracked naming notes preserved). Baseline Blood platform tests 7/7, platform-check and installed X11/Wayland passed in isolation.
- Blood 0.0.26. Upstream dbus.blood 3cdae9c1 checked, 58 tests passed. Pinned Git packages passed the dbus-fast private peer in scripts/check and nix flake check -L.
- Clean Git resolution failed with “'dbus.portal' sits under 'dbus': names under 'dbus.' must share one repository URL”. Use freedesktop.portal and freedesktop.secrets with freedesktop.session as requested. The sibling now lives at ../blood-freedesktop with the original history.
- Nonblocking transport over dbus.Connection passed scripts/check including stalled authentication, cancellation, timeout and owner loss. External Git consumer passed at 7e166f9 after switching socket.c to a static archive (Blood refused Nix system headers in a fetched c_source). URI tests passed. Name change verified by scripts/consumer at 5eab20a. Portal peer passed (including early reply and Close). Next real backend, consumer, encrypted secrets and cross-read checks. No publication or license decision.
