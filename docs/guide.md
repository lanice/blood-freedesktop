# Using the desktop clients

## Requirements

- **Build:** x86_64 Linux, Blood 0.0.30, Git and Clang (tested with 21.1.8 on NixOS). The packages pin the `dbus` engine from dbus.blood 0.1.0. Only secrets needs OpenSSL 3 (tested with 3.5.8).
- **Runtime:** a local session bus and the relevant service. Tested with dbus-daemon 1.16.2, xdg-desktop-portal 1.22.1 with the GTK backend 1.15.3 and GNOME Keyring 50.0. Notifications are tested against a simulated server and were checked by hand with dunst 1.13.2. Directory selection requires FileChooser v3 or later. Secret transfers require an encrypted session and a trusted bus and provider; there is no plaintext fallback. Other providers and backends are unverified.

## Install with Nix

Blood fetches package sources, not native libraries. Use the same version for both. If you use the keyring, run this from your application directory:

```sh
nix develop github:lanice/blood-freedesktop/v0.1.6#secrets  # keyring, alone or with other clients
```

For the file chooser and notifications without the keyring, use `#portal` instead of `#secrets`. Continue with [Add the packages](#add-the-packages).

## Without Nix

Check out the native sources:

```sh
git clone --branch v0.1.6 https://github.com/lanice/blood-freedesktop.git
cd blood-freedesktop
```

Install the build requirements above, `ar` and Linux C development headers. For secrets also install OpenSSL 3 development headers and libraries (e.g. `libssl-dev` on Debian). From the checkout root, build into a fresh directory and keep `LIBRARY_PATH` set for `blood build`:

```sh
set -eu
native=$(mktemp -d)
clang -std=c17 -O2 -fPIC -c session/socket.c -o "$native/socket.o"
ar rcs "$native/libblood_session.a" "$native/socket.o"
export LIBRARY_PATH="$native${LIBRARY_PATH:+:$LIBRARY_PATH}"
```

Only for secrets, in the same shell:

```sh
clang -std=c17 -O2 -fPIC -c secrets/crypto.c -o "$native/crypto.o"
ar rcs "$native/libblood_secrets.a" "$native/crypto.o"
```

The package manifests request `-lblood_session` and, for secrets, `-lblood_secrets -lcrypto`. The runtime loader must also find `libcrypto.so.3` for secrets. The portal and notify packages add no native libraries of their own and do not need OpenSSL.

## Add the packages

In your application directory, add the shared session package once:

```sh
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.session --path session --caps Clock,Env --allow-ffi
```

Run the command for each client you need:

```sh
# Keyring
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.secrets --path secrets --caps Clock,Env --allow-ffi

# File chooser
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.portal --path portal --caps Clock,Env,Random --allow-ffi

# Notifications
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.notify --path notify --caps Clock,Env --allow-ffi
```

Run `blood pkg lock` and `blood check`. Commit `package.blood` and `package.lock` together.

- Grant `.Clock` and `.Env` to the application and each package. Add `.Random` to the application and portal if using the chooser. `.Stdio` is for the example diagnostics only.
- Allow FFI on **each** direct dependency, including portal and notify because they use the session binding. No `.Net` or separate grant for `dbus` is needed. `dbus.io` is only used in tests here.

## Choose a file or directory

The [complete chooser](../examples/choose/main.blood) selects a folder. For a file omit `directory: true`. Inside `provide { std.sys.Host, freedesktop.session.Socket }`:

```blood
let session = freedesktop.session.Options.current()
let options = freedesktop.portal.Options { title: "Open an image",
    filters: [.{ name: "PNG", patterns: [.Mime("image/png"), .Glob("*.png")] }] }
match freedesktop.portal.open(session, options, { => false }) {
    .Ok(path) => { std.sys.Stdio.eprintln(path); 0 }
    .Err(.Dismissed) | .Err(.Ended) => 2
    .Err(_) => 1
}
```

`parent` defaults to `""`. Supply a portal identifier such as `x11:1a2b` or `wayland:` followed by an exported handle you keep alive. Filters guide the picker; validate the file before reading it. A successful result owns one absolute UTF-8 path. `local_path` decodes local `file:` URIs once, preserves `+` and whitespace, and rejects remote authorities other than `localhost`, encoded separators, NULs, queries and fragments. It does not check existence or permissions.

Only `Unavailable` guarantees no `OpenFile` was issued. A toolkit fallback is safe there if the job is still wanted. Do not open another dialog on `Dismissed`, `Ended`, `Cancelled`, `Timeout`, `Lost`, `Invalid`, `UnsupportedUri` or `Failed`.

## Send a notification

Inside `provide { std.sys.Host, freedesktop.session.Socket }`:

```blood
let session = freedesktop.session.Options { timeout_ms: 5000, ..freedesktop.session.Options.current() }
let failure = freedesktop.notify.Notification { summary: "Couldn't open a window", body: "No display was found.",
    app_name: "Example", icon: "dialog-error", urgency: .Critical, desktop_entry: "org.example.App" }
match freedesktop.notify.send(session, failure, { => false }) {
    .Ok(_) => 0
    .Err(.Unavailable) => 2
    .Err(_) => 1
}
```

Only `summary` is required. `icon` is an icon theme name or a `file:` URI, and `desktop_entry` is the desktop file name without `.desktop`. `urgency` is `.Low`, `.Normal` (the default) or `.Critical`. All text together may take up to 65,536 bytes, without NULs.

Write `body` as plain text. `send` asks the server for its capabilities and escapes `&`, `<` and `>` only if it advertises `body-markup`. `Ok` means the server accepted the notification, not that it was visible: do-not-disturb settings still apply. The server chooses how long it stays.

`Unavailable` means there is no session bus or no notification service, and that no `Notify` was issued. After `Cancelled`, `Timeout`, `Lost`, `Invalid` or `Failed` the notification may already be on screen. There are no actions, replacement or closing.

## Store, read and remove an item

The [complete keyring example](../examples/secret/main.blood) refuses to run outside the disposable test setup. It writes and deletes synthetic data. It provides `std.sys.Host`, `freedesktop.session.Socket` and `freedesktop.secrets.Crypto`. Inside its `round_trip` function:

```blood
let query = freedesktop.secrets.Query {
    attributes: [.{ name: "application", value: "example" }, .{ name: "account", value: "fixture" }]
}
let item = freedesktop.secrets.Item { label: "Disposable example" }
let value: Vec<u8> = [0, 42, 255]
defer value.truncate_zeroize(0)
freedesktop.secrets.store(session, query, item, value, { => false })?
let saved = freedesktop.secrets.lookup(session, query, { => false })?
let same = saved == value
saved.truncate_zeroize(0)
freedesktop.secrets.remove(session, query, { => false })?
if !same { fail .Failed }
```

- `Query` needs 1–128 attributes with unique, nonempty names. Labels and attributes are visible metadata. Never put a secret in them. Use specific keys: a query can match more than one item across collections.
- `search` counts `unlocked` and `locked` matches without reading values or prompting. `lookup` prefers the first unlocked match. `store` borrows up to 65,536 bytes and requests replacement in the default collection, creating that collection if needed. `Item.content_type` defaults to `application/octet-stream`. Clear all owned buffers after use; avoid clones, tracing and logging.
- `remove` affects **all matches**, then searches again. `unlock: false` skips locked matches during removal and reports `Locked` if any remain. It also prevents unlocking during lookup or store and prevents creating a missing collection. A provider may still request confirmation. Set `Query.parent` when you have a provider-compatible parent window ID.
- Calls fail with `freedesktop.secrets.Error`. Distinguish `Absent` (no initial match for lookup/removal), `Locked`, `Cancelled` (also prompt dismissal), `Unavailable`, `Timeout`, `Lost`, `Encryption`, `Invalid`, `TooLarge` and `Failed`. An unsupported encrypted session fails rather than falling back to plaintext. Trust the local bus and provider; [protocol limits and design choices](../THIRD_PARTY.md) apply.

## Cancellation, shutdown and troubleshooting

1. Capture `freedesktop.session.Options.current()` before starting a worker. It uses `DBUS_SESSION_BUS_ADDRESS`, or the runtime directory's `bus` socket if unset. Only local Unix sockets are supported; no autolaunch, system bus or descriptor passing. Check the session address and service availability if you get `Unavailable`.
2. Run the call off the UI thread. Each call owns a fresh connection, pins the service owner and shares one deadline across its waits (`timeout_ms` defaults to 120000). The callback in the examples never cancels. Replace it with a cheap read of a thread-safe flag. Socket waits poll at most 20 ms at a time, not a real-time scheduling guarantee. The client limits incoming data to 1 MiB and queues at most 16 signals during calls.
3. To stop, set the flag and keep it set until the call returns. Discard late results, clear any returned bytes, then join the worker or reset the flag for a new job. Cleanup is best effort. Cancellation, service loss and timeouts cannot undo a write or deletion. Check state before deciding to retry; never switch providers automatically.
4. GNOME Keyring can leave an unlock dialog visible after the caller cancels. Dismiss that dialog before retrying. The client closes its dedicated connection instead of sending `Dismiss` for GNOME unlocks; see [why](../THIRD_PARTY.md#prompt-cancellation).
