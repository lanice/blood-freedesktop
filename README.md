# blood-freedesktop

Open the desktop file chooser, use the system keyring or send a notification from
[Blood](https://github.com/anomalyco/blood) on Linux. The clients talk to the local D-Bus session
bus without linking GTK, libsecret or libnotify.

| Package | What it does |
| --- | --- |
| `freedesktop.portal` | Choose a local file or directory, with optional MIME and filename filters. |
| `freedesktop.secrets` | Search, store, read and remove binary values through Secret Service. |
| `freedesktop.notify` | Send one desktop notification with an icon and urgency. |
| `freedesktop.session` | Give each operation a private connection, a deadline and cancellation. |

## Install

From a Blood 0.0.30 project on x86_64 Linux:

```sh
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.session --path session --caps Clock,Env --allow-ffi
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.portal --path portal --caps Clock,Env,Random --allow-ffi
blood pkg lock
```

This installs the file chooser. For the **keyring**, keep `freedesktop.session` and
add the following command before `blood pkg lock`, alongside or instead of `freedesktop.portal`:

```sh
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.secrets --path secrets --caps Clock,Env --allow-ffi
```

For **notifications**, do the same with:

```sh
blood pkg add github:lanice/blood-freedesktop@v0.1.6 \
  --name freedesktop.notify --path notify --caps Clock,Env --allow-ffi
```

Every client needs a native session library. The keyring also needs a crypto library.
See the [native setup guide](docs/guide.md#requirements) for build instructions.

## Choose a folder

This [command-line example](examples/choose/) prints the selected path. Omit `directory: true` to choose a file.

```blood
namespace choose

pub fn main() -> u8 {
    provide { std.sys.Host, freedesktop.session.Socket } {
        let session = freedesktop.session.Options.current()
        let options = freedesktop.portal.Options { title: "Open a folder", directory: true }
        match freedesktop.portal.open(session, options, { => false }) {
            .Ok(path) => { std.sys.Stdio.eprintln(path); 0 }
            .Err(.Dismissed) | .Err(.Ended) => 2
            .Err(_) => 1
        }
    }
}
```

In a GUI, run the call on a worker. Replace `{ => false }` with a check of your
cancellation flag. Only `Unavailable` guarantees that no dialog was requested.

## Check for a saved account

`search` counts matching items without reading their values or prompting for an unlock.
This helper runs inside the same `provide` block as the chooser. Query attributes
are visible metadata, so never put a secret in them.

```blood
pub fn has_account(session: freedesktop.session.Options) -> bool
    needs { freedesktop.session.Socket, std.sys.Clock }
    fails { freedesktop.secrets.Error } {
    let query = freedesktop.secrets.Query {
        attributes: [.{ name: "application", value: "example" },
                     .{ name: "account", value: "work" }]
    }
    let found = freedesktop.secrets.search(session, query, { => false })?
    found.unlocked + found.locked > 0
}
```

## Send a notification

Use `Unavailable` to fall back when no notification service is running.
This also runs inside the `provide` block.

```blood
let session = freedesktop.session.Options { timeout_ms: 5000, ..freedesktop.session.Options.current() }
let failure = freedesktop.notify.Notification {
    summary: "Couldn't open a window", body: "No display was found.", icon: "dialog-error", urgency: .Critical }
match freedesktop.notify.send(session, failure, { => false }) {
    .Ok(_) => 0
    .Err(.Unavailable) => 2
    .Err(_) => 1
}
```

## Requirements and limits

- A local session bus and the relevant desktop service. Directory selection requires FileChooser v3 or later.
- Only the keyring needs OpenSSL 3. Secret transfers require an encrypted session, with no plaintext fallback.
- GNOME Keyring can leave an unlock prompt open after cancellation. [Dismiss it before retrying](THIRD_PARTY.md#prompt-cancellation).

## Documentation

[Package setup](docs/guide.md#add-the-packages) · [File filters](docs/guide.md#choose-a-file-or-directory) · [Keyring example](examples/secret/main.blood) · [Notifications](docs/guide.md#send-a-notification) · [Cancellation](docs/guide.md#cancellation-shutdown-and-troubleshooting) · [Tests](docs/testing.md)

[Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY.md)
