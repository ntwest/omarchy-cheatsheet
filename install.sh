#!/usr/bin/env bash
# Link this checkout into Omarchy; preserve an existing installation as a backup.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
target=$config/omarchy/plugins/ntw.cheatsheet
helper=$config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py
if [[ ${1:-} == --help ]]; then
  echo 'Usage: ./install.sh [--check]'
  echo 'Requires funcoder.app-shortcuts and an existing ntw.cheatsheet shell registration.'
  exit 0
fi
[[ $# == 0 || ( $# == 1 && $1 == --check ) ]] || { echo 'Invalid arguments' >&2; exit 2; }
[[ -f $helper ]] || { echo "Missing dependency: $helper" >&2; exit 1; }
for file in manifest.json Panel.qml CheatSheet.qml KeyCombo.qml KeyLegend.qml HeldKeys.qml HeldKeys.lua TabMemory.js ShortcutTransforms.js DisplayLabels.js ColumnPages.js WindowChrome.js HelperResponse.js RuntimePaths.js ViewportPaging.js Search.js SearchWords.json ShortcutRow.qml service/qmldir service/ShortcutService.qml service/HelperRequest.qml; do
  [[ -f $repo/$file ]] || { echo "Missing panel file: $file" >&2; exit 1; }
done
node - "$config/omarchy/shell.json" <<'JS'
const fs = require('node:fs');
const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (!config.plugins?.some(p => p === 'ntw.cheatsheet' || p.id === 'ntw.cheatsheet')) {
  throw new Error('Register ntw.cheatsheet in shell.json plugins before installing');
}
JS
if [[ ${1:-} == --check ]]; then
  [[ -L $target && $(readlink -f -- "$target") == "$repo" ]] || {
    echo "Panel is not linked to $repo" >&2; exit 1;
  }
  echo "Verified: $target -> $repo"
  exit 0
fi
mkdir -p -- "$(dirname -- "$target")"
if [[ -L $target && $(readlink -f -- "$target") == "$repo" ]]; then
  echo "Already linked: $target"
  exit 0
fi
if [[ -e $target || -L $target ]]; then
  backup=$(mktemp -d "${target}.backup.XXXXXXXX")
  mv -- "$target" "$backup/plugin"
  echo "Previous installation: $backup/plugin"
fi
ln -s -- "$repo" "$target"
echo "Installed: $target -> $repo"
echo 'Restart the Omarchy shell when ready to clear its QML cache: omarchy restart shell'
