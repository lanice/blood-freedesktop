# Changelog

## 0.1.0 — unreleased

- `freedesktop.portal`: choose one local file or directory with a title, parent and MIME or glob filters. Subscribe before opening, handle alternate request paths, and distinguish safe preflight failure from dismissal or ambiguous completion.
- `freedesktop.secrets`: search by attributes, unlock, store or replace in the default collection, retrieve owned bytes and verify removal. Transfers use OpenSSL 3 and reject plaintext sessions.
- `freedesktop.session`: local Linux session bus settings and bounded per-operation connections using the pinned upstream `dbus` engine. Both clients support caller cancellation and owner changes terminate in-flight operations.
- Separate examples, minimal Nix consumer shells, independent service fixtures and isolated GTK portal and GNOME Keyring checks. See the [GNOME unlock cancellation limitation](THIRD_PARTY.md#prompt-cancellation).

This is the first candidate. The early development name `blood-dbus` was retired before publication. The upstream `dbus` and `dbus.io` packages have not been renamed or republished.
