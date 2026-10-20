#!/usr/bin/env bash
# Prepare the integration diff without modifying the source checkout.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source=/mnt/work/projects/machine-configuration-omarchy-main
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cp -a -- "$source/cheatsheet" "$scratch/cheatsheet"
cp -- "$source/README.md" "$scratch/README.md"
git -C "$scratch" init -q
git -C "$scratch" add .
git -C "$scratch" -c user.name=Extraction -c user.email=extraction@localhost commit -qm 'Snapshot integration inputs'
rm -r -- "$scratch/cheatsheet"
ln -s ../omarchy-cheatsheet "$scratch/cheatsheet"
node - "$scratch/README.md" <<'JS'
const fs = require('node:fs');
const file = process.argv[2];
const old = fs.readFileSync(file, 'utf8');
const updated = old.replace(
  '- [`cheatsheet/`](cheatsheet/README.md) and [`patches/`](patches/funcoder-app-shortcuts/README.md):\n  the cheat sheet rail and the patches it needs on `funcoder.app-shortcuts`.',
  '- [`omarchy-cheatsheet`](../omarchy-cheatsheet/README.md): the standalone keyboard shortcut panel.\n  Keep its checkout beside this repository; `cheatsheet` is a compatibility symlink.\n  Run `../omarchy-cheatsheet/install.sh` to link the panel into Omarchy.\n  [`patches/`](patches/funcoder-app-shortcuts/README.md) retains patches for the separate helper.'
);
if (old === updated) throw new Error('Machine README changed; update integration replacement');
fs.writeFileSync(file, updated);
JS
git -C "$scratch" add -A
git -C "$scratch" diff --cached --check
git -C "$scratch" diff --cached --binary --full-index > "$repo/integration/machine-configuration.patch"
echo 'Prepared integration/machine-configuration.patch'
