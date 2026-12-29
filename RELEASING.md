# Owner checklist for v0.1.0

This repository builds without SirenSynth. A passing candidate is not approval to publish.

1. Choose the project's license and copyright notice. Review [dependency terms](THIRD_PARTY.md), including redistribution obligations for any binaries. Confirm the repository destination and visibility. Until approved, keep the work local and untagged.
2. Check the versions in the three package manifests and both native archive derivations. Review the [changelog](CHANGELOG.md), examples, grants, toolchain and dependency locks. Do not release a machine-local dependency or a moving branch. Commit intended changes and start from a clean checkout.
3. Verify that exact commit on x86_64 Linux with Nix flakes enabled:

   ```sh
   set -eu
   test -z "$(git status --porcelain)"
   revision=$(git rev-parse --verify HEAD)
   nix build --no-link .#default .#secrets
   nix flake check -L
   nix develop -c scripts/consumer
   for mode in release asan ubsan; do
     nix develop -c env BLOOD_NO_VERDICT_CACHE=1 blood test --"$mode"
   done
   test "$(git rev-parse HEAD)" = "$revision"
   test -z "$(git status --porcelain)"
   ```

   The flake runs `scripts/check` offline after fetching pinned packages. It checks formatting and lint, runs `blood check`, `blood lint`, `blood test` and builds all example and fixture entry points in release mode. `nix develop -c scripts/check` runs the same suite from the working tree. The sanitizer modes cover Blood unit tests, not every external process or prebuilt native archive.

   - Independent peers on a private daemon exercise upstream `dbus.io`, cancellation during setup, stalled calls and writes, repeated connections, service replacement, response ordering, bad results and prompt races.
   - Real providers: a GTK portal under Xvfb selects a directory and handles Escape. A disposable GNOME Keyring exercises binary values, replacement, removal and a GCR unlock dialog after cancellation. Use only `scripts/private` via the test runners, never a personal session, display or keyring.
   - `scripts/consumer` needs Git access to the public upstream dependency. It archives committed examples and tests, uses fresh package caches and a local Git repository, then removes the source during offline checks. It verifies portal-only, secrets-only and joint consumers, linker dependencies, unchanged locks and rejection of missing grants. Also build the [README examples](README.md#build-a-standalone-application) in their minimal shells.

4. Record the commit and test results. Have the application maintainer verify the matching SirenSynth snapshot, including installed X11 and Wayland and old/new item compatibility. Other compositors and Secret Service providers need separate manual qualification before claiming support. Check focus, cancellation and shutdown using only disposable sessions and synthetic data.
5. **Owner only, after approval:** finalize the release date and license, rerun the checks on the final commit, create an annotated `v0.1.0` tag on that commit, and publish to the approved location. Verify the published tag resolves to the tested commit, then repeat the external builds with its HTTPS URL and full revision. Notify consumers of the exact revision and native linker requirements. Never move a published tag.
