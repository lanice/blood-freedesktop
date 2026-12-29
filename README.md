# blood-freedesktop

Two synchronous Blood clients for Linux desktop applications. `freedesktop.portal` selects one local file or directory. `freedesktop.secrets` stores, finds and removes items in the user's Secret Service. Use either or both with `freedesktop.session` for connection settings. No toolkit, command-line D-Bus utilities or application framework are required by either client.

**Unpublished v0.1.0 candidate.** No project license has been selected. See [third-party notices](THIRD_PARTY.md) and the [owner's release checklist](RELEASING.md) before distributing anything.

## Build a standalone application

Tested on x86_64 Linux (NixOS), Blood 0.0.26, Clang 21, dbus.blood 0.1.0, dbus-daemon 1.16.2, the GTK portal backend and GNOME Keyring 50.0. Only the secrets client needs OpenSSL 3 (tested with 3.5.8). The flake pins the toolchain and builds the native archives. Fetching the pinned upstream Git dependency requires network access the first time.

Start at the root of a **clean, trusted local clone**. Choose one shell:

```sh
nix develop .#portal    # chooser only
# OR: nix develop .#secrets    # keyring, or both clients
```

Inside that shell, still at the repository root, create a separate throwaway project. Set `client=secrets` for the keyring example. These commands build but do not open a chooser or contact a keyring.

```sh
set -eu
client=portal
lib=$PWD
rev=$(git rev-parse --verify HEAD)
work=$(mktemp -d)
mkdir "$work/app"
cd "$work/app"
export BLOOD_PKG_ALLOW_LOCAL=1 BLOOD_PKG_CACHE="$work/cache"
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
blood pkg add "file://$lib" --rev "$rev" --name freedesktop.session --path session --caps Clock,Env --allow-ffi
if [ "$client" = portal ]; then
  blood pkg add "file://$lib" --rev "$rev" --name freedesktop.portal --path portal --caps Clock,Env,Random --allow-ffi
else
  blood pkg add "file://$lib" --rev "$rev" --name freedesktop.secrets --path secrets --caps Clock,Env --allow-ffi
fi
blood pkg lock
blood check
blood build "$entry" --release -o demo
```

For an existing project, run the session command once and add the desired client commands. For both, use the secrets shell and include `.Random` in the application. `.Stdio` is for example diagnostics. Grant FFI on **each** direct edge, including portal because it uses the session binding. No `.Net` or extra grant for `dbus` is needed. Use one URL and revision for the entire `freedesktop` namespace. Do not ship a `file://` dependency. After publication replace it with the approved HTTPS Git URL and pin the full commit in the manifest and lock file.

Blood fetches package sources, not the native libraries. Outside these shells put `libblood_session.a` ([build](nix/session.nix)) on the linker path, and for secrets also `libblood_secrets.a` ([build](nix/secrets.nix)) and `libcrypto.so.3`. Use the same revision for native and Blood sources. On NixOS set the runtime search path for OpenSSL as in [flake.nix](flake.nix). A portal-only executable does not need libcrypto, GTK or libsecret.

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

`parent` defaults to `""`. Supply a portal identifier such as `x11:1a2b` or `wayland:` followed by an exported handle you keep alive. Directories need FileChooser v3 or later. Filters guide the picker; validate the file before reading it. A successful result owns one absolute UTF-8 path. `local_path` decodes local `file:` URIs once, preserves `+` and whitespace, and rejects remote authorities other than `localhost`, encoded separators, NULs, queries and fragments. It does not check existence or permissions.

Only `Unavailable` guarantees no `OpenFile` was issued. A toolkit fallback is safe there if the job is still wanted. Do not open another dialog on `Dismissed`, `Ended`, `Cancelled`, `Timeout`, `Lost`, `Invalid`, `UnsupportedUri` or `Failed`.

## Store, read and remove an item

The [complete keyring example](examples/secret/main.blood) requires a disposable test session. It provides `std.sys.Host`, `freedesktop.session.Socket` and `freedesktop.secrets.Crypto`. Inside its `round_trip` function:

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
4. GNOME Keyring can leave an unlock dialog visible after the caller cancels. Dismiss that dialog before retrying. The client closes its dedicated connection instead of sending `Dismiss` for GNOME unlocks; see [why](THIRD_PARTY.md#prompt-cancellation). Other providers and desktop backends may behave differently and have not been qualified.

## Verify without a desktop account

From the repository root, `nix flake check -L` runs style checks, Blood checks, lint, unit tests, release builds and isolated interoperability tests. `nix develop -c scripts/consumer` separately creates three fresh Git consumers of **committed HEAD**, checks grants, rebuilds offline and runs the clients. See [release checks](RELEASING.md) for details. Do not run the fixture drivers directly against a graphical login.
