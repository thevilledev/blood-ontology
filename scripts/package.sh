#!/usr/bin/env bash
# Run at the repository root after building bonto.
set -euo pipefail
test "$(uname -sm)" = "Linux x86_64"
revision=$(git rev-parse HEAD)
name="bonto-${revision:0:12}-linux-x86_64"
epoch=$(git show -s --format=%ct HEAD)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
root="$stage/$name"
mkdir -p "$root" target
git ls-files -z demo docs | tar --null -T - -cf - | tar -xf - -C "$root"
cp LICENSE README.md CHANGELOG.md package.lock "$root/"
install -Dm644 deploy/bonto.service "$root/deploy/bonto.service"
install -Dm755 scripts/serve_readonly.py "$root/scripts/serve_readonly.py"
install -m755 bonto "$root/bonto"
cp "$HOME/.blood/toolchains/v0.0.28/LICENSE" "$root/BLOOD-LICENSE"
cp "$HOME/.blood/toolchains/v0.0.28/THIRD-PARTY-NOTICES.md" "$root/"
printf 'bonto %s\nBlood 0.0.28\nStore bonto-store-1 / bonto-store-2 (kv SST v4)\n' "$revision" > "$root/VERSION"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$epoch" \
    --mode='u+rwX,go+rX,go-w' -C "$stage" -cf - "$name" | gzip -n > "target/$name.tar.gz"
(
    cd target
    sha256sum "$name.tar.gz" > "$name.tar.gz.sha256"
)
