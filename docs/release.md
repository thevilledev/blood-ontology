# Linux candidate

Use the **bonto-linux-x86_64** artifact from a successful CI run on the intended
revision. Extract the artifact zip into a fresh directory on Ubuntu 24.04 x86-64.
Check the archive and compare the revision in VERSION with the build commit.

```sh
sha256sum -c *.sha256
tar -xzf bonto-*.tar.gz
cd bonto-*-linux-x86_64
cat VERSION
./bonto run demo/pipeline.toml
```

Expect 15 checks to pass. For a single operator on a trusted local machine, start
with a [supervised read-only store](http.md#supervised-read-only-store-on-linux).
Check [memory requirements](capacity.md) and rehearse [rollback](store.md#offline-backup-restore-and-rollback)
before switching stores. For stores built with Blood 0.0.23, follow the
[export and reload procedure](store.md#upgrading-from-blood-0023). Keep the previous binary
and matching offline backup until the new installation passes your workload checks.

For a managed local service see the [systemd installation and rollback guide](service.md).

## Building

Use a clean checkout with the pinned W3C submodule and Blood 0.0.28. The compiler
is pre-alpha. Qualify toolchain changes with the full conformance suite and recovery
rehearsal. CI verifies the installer and compiler archive before installation.

```sh
blood pkg fetch
blood check
blood lint
blood test
blood build bonto.main -o bonto
scripts/package.sh
```

The script writes the revisioned archive and checksum under target/. CI compares
two packaging runs with the same binary and runs the extracted archive on a fresh
runner. Independent compiler builds may produce different binaries.
