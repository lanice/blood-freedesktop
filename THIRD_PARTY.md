# Dependencies and design sources

## Licenses and redistribution

[blood-freedesktop](LICENSE) is MIT licensed. This source tree does not bundle the following dependencies. If you distribute an application, check what the build includes:

- [dbus.blood v0.1.0](https://github.com/rvben/dbus.blood/tree/3cdae9c1bce764a030183026bdbfbc0dddd2ff38), copyright 2026 Ruben J. Jongejan. Keep its [MIT notice](LICENSE.dbus.blood) alongside [ours](LICENSE) when distributing binaries containing the D-Bus engine.
- [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30), copyright 2026 Anomaly (MIT). For the runtime, standard library or toolchain you ship, retain applicable notices from the release archive's `LICENSE`, `THIRD-PARTY-NOTICES.md` and `UNICODE-LICENSE.txt`.
- Only the secrets client links OpenSSL 3 (`libcrypto`). If bundling OpenSSL, include its [Apache-2.0 license](https://github.com/openssl/openssl/blob/openssl-3.5.8/LICENSE.txt) and applicable notices, and mark any changes.

## Protocols and design

- Blood locks the I/O-free `dbus` package and the `dbus.io` driver. The latter is exercised independently in tests. Its `Bus.open` waits for Hello without a caller deadline and uses blocking connect and flush. `Bus.call` waits for up to 25 seconds. Connection events own their messages, while `take_output` transfers the queued chunks. We use the engine with interruptible Unix sockets, without descriptor negotiation, and pin destinations to unique names because a reply to a well-known name alone is insufficient sender verification.
- [blood-credentials](https://github.com/msalexms/blood-credentials/tree/c23ed03e43aeb736ba7515cb70ea30e1bffa551b) (MIT) reviewed only. Fixed service/username attributes, its own cryptographic implementation and fallback to plain sessions do not meet this API's requirements. No source copied.
- [D-Bus specification](https://dbus.freedesktop.org/doc/dbus-specification.html) for name ownership, activation, match rules and message ordering. [FileChooser](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.FileChooser.html) and [Request](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Request.html) for subscription before OpenFile and handle lifetime. [Secret Service](https://specifications.freedesktop.org/secret-service/latest/) for attributes, default alias, encrypted session and prompt semantics. [Desktop Notifications](https://specifications.freedesktop.org/notification-spec/latest/) for capabilities, body markup, hints and urgency.
- Tests use dbus-daemon and Python dbus-fast as independent implementations.

OpenSSL EVP performs the key agreement, validation, HKDF, AES-CBC and padding required by the [Secret Service transfer specification](https://specifications.freedesktop.org/secret-service/latest/ch07s03.html). The algorithm is dictated by that protocol. No plaintext fallback is offered. The legacy group and unauthenticated transfer cipher require a trusted local session bus and keyring.

## Prompt cancellation

The [prompt lifetime rules](https://specifications.freedesktop.org/secret-service/latest/prompts.html) make prompts specific to a connection. [Object paths](https://specifications.freedesktop.org/secret-service/latest/object-paths.html) distinguish collections, items and sessions. We validate each role and match the exact prompt on the original unique owner.

With [GNOME Keyring 50.0](https://download.gnome.org/sources/gnome-keyring/50/gnome-keyring-50.0.tar.xz), cancelling an active unlock via Dismiss aborted the disposable daemon in `perform_next_unlock` (daemon/dbus/gkd-secret-unlock.c). [libsecret 0.21.7](https://download.gnome.org/sources/libsecret/0.21/libsecret-0.21.7.tar.xz) also sends Dismiss from its cancellation callback. When the pinned owner also owns `org.gnome.keyring`, our unlock path ends the dedicated connection instead. The provider may keep its own window until user dismissal. Other prompt cancellations send Dismiss on a best-effort basis. The private GCR test requires a still-running daemon and a successful fresh unlock. These sources were reviewed for interoperability. No GNOME source was copied.
