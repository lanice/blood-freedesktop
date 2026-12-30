# blood-freedesktop

Two synchronous [Blood](https://github.com/anomalyco/blood) clients for Linux desktop applications:

- [`freedesktop.portal`](#choose-a-file-or-directory) opens the desktop file chooser and returns one local file or directory.
- [`freedesktop.secrets`](#store-read-and-remove-an-item) searches, stores, retrieves and removes binary values through Secret Service.

Both use `freedesktop.session` for cancellable calls on the local D-Bus session bus. Run them off the UI thread. Neither client requires GTK, libsecret or command-line D-Bus tools.

**Release status:** v0.1.0 is a candidate, not yet published. The GitHub commands below are for **after** the tag is available. See the [changelog](CHANGELOG.md) and [release checks](RELEASING.md).

## Requirements

- **Build:** x86_64 Linux, Blood 0.0.26, Git and Clang (tested with 21.1.8 on NixOS). The packages pin the `dbus` engine from dbus.blood 0.1.0. Only secrets needs OpenSSL 3 (tested with 3.5.8).
- **Runtime:** a local session bus and the relevant service. Tested with dbus-daemon 1.16.2, xdg-desktop-portal 1.22.1 with the GTK backend 1.15.3 and GNOME Keyring 50.0. Directory selection requires FileChooser v3 or later. Secret transfers require an encrypted session and a trusted bus and provider; there is no plaintext fallback. Other providers and backends are unverified.

## Build a standalone application

Blood fetches sources, not native libraries. Build the native archives and fetch the Blood packages from **the same commit**. After publication, start with:

```sh
git clone --branch v0.1.0 https://github.com/lanice/blood-freedesktop.git
cd blood-freedesktop
```

For a **local candidate**, skip the clone and start in a clean, trusted checkout. In [Add the packages](#add-the-packages), replace the `repo=...` line with `repo="file://$PWD"` and `export BLOOD_PKG_ALLOW_LOCAL=1` on separate lines. Never ship the local dependency.

### With Nix

Choose one shell at the checkout root. The [flake](flake.nix) supplies Blood, Clang, Git, the archives and the OpenSSL search path where needed. Skip the manual build and continue with [Add the packages](#add-the-packages) inside the shell.

```sh
nix develop .#portal       # chooser only
# OR: nix develop .#secrets  # keyring or both clients
```

### Without Nix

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

The package manifests request `-lblood_session` and, for secrets, `-lblood_secrets -lcrypto`. The runtime loader must also find `libcrypto.so.3` for secrets. Portal alone does not need OpenSSL.

### Add the packages

In the same shell at the checkout root, set `client=portal` or `client=secrets`. This creates a temporary application and **builds only**. The first fetch needs Git access to both repositories.

```sh
set -eu
client=portal
repo=https://github.com/lanice/blood-freedesktop.git
rev=$(git rev-parse --verify HEAD)
lib=$PWD
cd "$(mktemp -d)"
case "$client" in
  portal)
    cp "$lib/examples/choose/main.blood" .
    printf '%s\n' 'Package { name: "choose", toolchain: "0.0.26", caps: [.Clock, .Env, .Random, .Stdio] }' >package.blood
    entry=choose.main ;;
  secrets)
    cp "$lib/examples/secret/main.blood" .
    printf '%s\n' 'Package { name: "example", toolchain: "0.0.26", caps: [.Clock, .Env, .Stdio] }' >package.blood
    entry=example.main ;;
  *) exit 2 ;;
esac
blood pkg add "$repo" --rev "$rev" --name freedesktop.session --path session --caps Clock,Env --allow-ffi
if [ "$client" = portal ]; then
  blood pkg add "$repo" --rev "$rev" --name freedesktop.portal --path portal --caps Clock,Env,Random --allow-ffi
else
  blood pkg add "$repo" --rev "$rev" --name freedesktop.secrets --path secrets --caps Clock,Env --allow-ffi
fi
blood pkg lock
blood check
blood build "$entry" --release -o demo
```

For an existing application, run the session `blood pkg add` once and the command for each client you need. Use the same HTTPS URL and full commit ID for all three. Run `blood pkg lock` and commit `package.blood` and `package.lock`.

- Grant `.Clock` and `.Env` to the application and each package. Add `.Random` to the application and portal if using the chooser. `.Stdio` is for the example diagnostics only.
- Allow FFI on **each** direct dependency, including portal because it uses the session binding. No `.Net` or separate grant for `dbus` is needed. `dbus.io` is only used in tests here.

## Choose a file or directory

The [complete chooser](examples/choose/main.blood) selects a folder. For a file omit `directory: true`. Inside `provide { std.sys.Host, freedesktop.session.Socket }`:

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

## Store, read and remove an item

The [complete keyring example](examples/secret/main.blood) refuses to run outside the disposable test setup. It writes and deletes synthetic data. It provides `std.sys.Host`, `freedesktop.session.Socket` and `freedesktop.secrets.Crypto`. Inside its `round_trip` function:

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
- Calls fail with `freedesktop.secrets.Error`. Distinguish `Absent` (no initial match for lookup/removal), `Locked`, `Cancelled` (also prompt dismissal), `Unavailable`, `Timeout`, `Lost`, `Encryption`, `Invalid`, `TooLarge` and `Failed`. An unsupported encrypted session fails rather than falling back to plaintext. Trust the local bus and provider; [protocol limits and design choices](THIRD_PARTY.md) apply.

## Cancellation, shutdown and troubleshooting

1. Capture `freedesktop.session.Options.current()` before starting a worker. It uses `DBUS_SESSION_BUS_ADDRESS`, or the runtime directory's `bus` socket if unset. Only local Unix sockets are supported; no autolaunch, system bus or descriptor passing. Check the session address and service availability if you get `Unavailable`.
2. Run the call off the UI thread. Each call owns a fresh connection, pins the service owner and shares one deadline across its waits (`timeout_ms` defaults to 120000). The callback in the examples never cancels. Replace it with a cheap read of a thread-safe flag. Socket waits poll at most 20 ms at a time, not a real-time scheduling guarantee. The client limits incoming data to 1 MiB and queues at most 16 signals during calls.
3. To stop, set the flag and keep it set until the call returns. Discard late results, clear any returned bytes, then join the worker or reset the flag for a new job. Cleanup is best effort. Cancellation, service loss and timeouts cannot undo a write or deletion. Check state before deciding to retry; never switch providers automatically.
4. GNOME Keyring can leave an unlock dialog visible after the caller cancels. Dismiss that dialog before retrying. The client closes its dedicated connection instead of sending `Dismiss` for GNOME unlocks; see [why](THIRD_PARTY.md#prompt-cancellation).

## Verify without a desktop account

From the repository root, `nix flake check -L` runs style checks, Blood checks, lint, unit tests, release builds and isolated interoperability tests. `nix develop -c scripts/consumer` separately creates three fresh Git consumers of **committed HEAD**, checks grants, rebuilds offline and runs the clients. See [release checks](RELEASING.md) for details. Do not run the fixture drivers directly against a graphical login.

## License

[MIT](LICENSE) · Copyright (c) 2026 Leander Neiss. See [third-party notices](THIRD_PARTY.md#licenses-and-redistribution) when distributing an application.
