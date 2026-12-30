# Owner checklist for v0.1.0

Target: `github.com/lanice/blood-freedesktop`, public source release under [MIT](LICENSE), Copyright (c) 2026 Leander Neiss. A passing candidate is not approval to publish. Keep the work local and untagged until the owner approves publication.

1. Check the intended public tree and history, [dependency terms](THIRD_PARTY.md#licenses-and-redistribution) and [upstream MIT notice](LICENSE.dbus.blood). Review redistribution obligations separately before attaching any binaries.
2. Check the versions in the three package manifests and both native archive derivations. Review the [changelog](CHANGELOG.md), examples, grants, toolchain and dependency locks. Do not release a machine-local dependency or a moving branch. Commit intended changes and start from a clean checkout.
3. Verify that exact commit on x86_64 Linux with Nix flakes enabled:

   ```sh
   set -eu
   test -z "$(git status --porcelain)"
   revision=$(git rev-parse --verify HEAD)
   nix build --no-update-lock-file --no-link .#default .#secrets
   nix flake check --no-update-lock-file -L
   nix develop --no-update-lock-file -c scripts/consumer
   for mode in release asan ubsan; do
     nix develop --no-update-lock-file -c env BLOOD_NO_VERDICT_CACHE=1 blood test --"$mode"
   done
   test "$(git rev-parse HEAD)" = "$revision"
   test -z "$(git status --porcelain)"
   ```

   The flake runs `scripts/check` offline after fetching pinned packages. It checks formatting and lint, runs `blood check`, `blood lint`, `blood test` and builds all example and fixture entry points in release mode. `nix develop -c scripts/check` runs the same suite from the working tree. The sanitizer modes cover Blood unit tests, not every external process or prebuilt native archive.

   - Independent peers on a private daemon exercise upstream `dbus.io`, cancellation during setup, stalled calls and writes, repeated connections, service replacement, response ordering, bad results and prompt races.
   - Real providers: a GTK portal under Xvfb selects a directory and handles Escape. A disposable GNOME Keyring exercises binary values, replacement, removal and a GCR unlock dialog after cancellation. Use only `scripts/private` via the test runners, never a personal session, display or keyring.
   - `scripts/consumer` needs Git access to the pinned upstream dependency for its initial fetch. It archives committed examples and tests, uses fresh package caches and a local Git repository, then removes the source during offline checks. It verifies portal-only, secrets-only and joint consumers, linker dependencies, unchanged locks and rejection of missing grants.
   - Build both [README examples](README.md#build-a-standalone-application) from the clean candidate using the local URL instructions, once under `nix develop .#portal` and once under `nix develop .#secrets`. Check the file-filter snippet and manual archive commands. Do not run the examples against a personal session.

4. Record the commit and test results. Have downstream maintainers verify that exact revision in installed X11 and Wayland applications, including old/new item compatibility, focus, cancellation and shutdown. Use only disposable sessions and synthetic data. Other compositors and Secret Service providers need separate qualification before claiming support.
5. **Owner only, after approval:** date the changelog, update the candidate wording in the README and release notes, and rerun checks on the final public commit. Create an annotated `v0.1.0` tag on that commit and publish to `github.com/lanice/blood-freedesktop`. Verify the published tag resolves to the tested commit, then repeat the external builds with its HTTPS URL and full revision. Notify consumers of the exact revision and native linker requirements. Never move a published tag.
