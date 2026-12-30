# blood-freedesktop

Open a Linux desktop file chooser or use the system keyring from [Blood](https://github.com/anomalyco/blood), without linking GTK or libsecret.

| Package | What it does | Example |
| --- | --- | --- |
| `freedesktop.portal` | Choose a local file or directory through XDG Desktop Portal. | [Choose a folder](examples/choose/main.blood) |
| `freedesktop.secrets` | Store, look up and delete binary values through Secret Service. | [Keyring round trip](examples/secret/main.blood) |
| `freedesktop.session` | Manage D-Bus connections, timeouts and cancellation. | [Worker setup](docs/guide.md#cancellation-shutdown-and-troubleshooting) |

## Install the file chooser

From your project on x86_64 Linux, use the Nix shell for Blood 0.0.26 and the native library:

```sh
nix develop github:lanice/blood-freedesktop/v0.1.0#portal
repo=https://github.com/lanice/blood-freedesktop.git
blood pkg add "$repo" --tag v0.1.0 --name freedesktop.session \
  --path session --caps Clock,Env --allow-ffi
blood pkg add "$repo" --tag v0.1.0 --name freedesktop.portal \
  --path portal --caps Clock,Env,Random --allow-ffi
blood pkg lock
```

For the [keyring or both clients](docs/guide.md#install-with-nix), use the `#secrets` shell. Only the keyring needs OpenSSL 3.

Both clients are synchronous. Run calls off the UI thread.

[Building without Nix](docs/guide.md#without-nix) · [File chooser](docs/guide.md#choose-a-file-or-directory) · [Keyring](docs/guide.md#store-read-and-remove-an-item) · [Tests](docs/testing.md)

[Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY.md)
