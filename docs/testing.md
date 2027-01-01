# Testing blood-freedesktop

Run from the repository root on x86_64 Linux:

```sh
nix flake check -L
nix develop -c scripts/consumer
```

The [test runner](../scripts/check) uses a private bus, Xvfb and a disposable
keyring. Don't run the fixture drivers against a personal desktop or keyring.

- Independent D-Bus peers simulate stalled operations, cancellation, service replacement and prompt races.
- A simulated notification server checks the exact text with and without markup, refusals, malformed replies, cancellation, timeouts and owner loss. Nothing reaches your desktop.
- A GTK portal selects a directory and handles dismissal. GNOME Keyring stores, replaces and removes synthetic values. The tests also cover [unlock prompts after cancellation](../THIRD_PARTY.md#prompt-cancellation).
- The [consumer test](../scripts/consumer) installs the current commit into fresh projects for the chooser, the keyring, notifications and all clients together. It needs network access for the initial fetch, then builds offline and checks the linker dependencies, lockfiles and capability grants.

To run the Blood unit tests with sanitizers:

```sh
nix develop -c blood test --asan
nix develop -c blood test --ubsan
```

These modes instrument Blood code, not the external services or prebuilt native archives.
