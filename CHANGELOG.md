# Changelog

## 0.1.6

New `freedesktop.notify` package. `send` shows one desktop notification with a
summary, body, icon, urgency and desktop entry. It escapes the body only for
servers that read it as markup, and reports a missing notification service as
`Unavailable`. No changes to the other packages.

## 0.1.5

Build and test with Blood 0.0.30. No API or behavior changes.

## 0.1.4

Build and test with Blood 0.0.29. No API or behavior changes. The manifests
declare their native libraries with Blood's new per-target `links`.

## 0.1.3

Build and test with Blood 0.0.28. No API or behavior changes.

## 0.1.2

The Nix development shell no longer pulls in the compiler's whole build
environment. No API or behavior changes.

## 0.1.1

Build and test with Blood 0.0.27. No API or behavior changes.

## 0.1.0

Initial version for Blood 0.0.26 on x86_64 Linux (MIT).

- `freedesktop.portal` selects one local file or directory with MIME or glob filters. It distinguishes dismissal from an unavailable chooser so applications can decide when to fall back.
- `freedesktop.secrets` searches by attributes, stores and replaces binary values, retrieves owned bytes and verifies removal. It requires OpenSSL 3 and rejects plaintext sessions.
- `freedesktop.session` gives each operation a private connection to the local session bus, a deadline and caller cancellation. In-flight calls stop if the service owner changes.
- Includes standalone examples, separate Nix shells and isolated interoperability tests with the GTK portal and GNOME Keyring.

**Known limitation:** GNOME Keyring 50.0 can leave an unlock prompt open after cancellation. Dismiss it before retrying.
