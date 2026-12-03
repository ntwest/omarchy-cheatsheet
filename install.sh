#!/usr/bin/env bash
# Link this checkout into Omarchy; preserve an existing installation as a backup.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
target=$config/omarchy/plugins/ntw.cheatsheet
helper=$config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py
if [[ ${1:-} == --help ]]; then
  echo 'Usage: ./install.sh [--check | --enable-herdr-helper | --install-herdr-launcher | --remove-herdr-launcher]'
  echo 'Requires funcoder.app-shortcuts and an existing ntw.cheatsheet shell registration.'
  exit 0
fi
if [[ $# == 1 && $1 == --enable-herdr-helper ]]; then
  patch=$repo/integration/funcoder-herdr.patch
  [[ -f $helper && -f $patch ]] || { echo 'Missing shortcut helper or Herdr patch' >&2; exit 1; }
  helper_dir=$(dirname -- "$helper")
  if git -C "$helper_dir" apply --reverse --check "$patch" 2>/dev/null; then
    echo 'Herdr support is already installed in the shortcut helper.'
  else
    git -C "$helper_dir" apply --check "$patch" || {
      echo 'Herdr patch does not match this helper version. See docs/herdr-pane.md.' >&2
      exit 1
    }
    git -C "$helper_dir" apply "$patch"
    echo 'Enabled Herdr support in the shortcut helper.'
  fi
  exit 0
fi
if [[ $# == 1 && ( $1 == --install-herdr-launcher || $1 == --remove-herdr-launcher ) ]]; then
  launcher=$repo/scripts/cheatsheet-herdr
  link=$HOME/.local/bin/cheatsheet-herdr
  if [[ -L $link && $(readlink -f -- "$link") == "$(realpath -- "$launcher")" ]]; then
    if [[ $1 == --remove-herdr-launcher ]]; then
      rm -- "$link"
      echo "Removed $link"
    else
      echo "Already installed: $link"
    fi
  elif [[ -e $link || -L $link ]]; then
    echo "Another file already uses $link" >&2
    exit 1
  elif [[ $1 == --install-herdr-launcher ]]; then
    [[ -x $launcher ]] || { echo "Missing executable: $launcher" >&2; exit 1; }
    mkdir -p -- "$(dirname -- "$link")"
    ln -sT -- "$launcher" "$link"
    echo "Installed $link. Use it in the terminal command that launches Herdr."
  fi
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
