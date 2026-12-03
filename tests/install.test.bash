#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export XDG_CONFIG_HOME=$tmp/config
plugins=$XDG_CONFIG_HOME/omarchy/plugins
mkdir -p "$plugins"
if "$repo/install.sh" >"$tmp/log" 2>&1; then
  echo 'Missing helper must fail' >&2; exit 1
fi
mkdir -p "$plugins/funcoder.app-shortcuts" "$plugins/ntw.cheatsheet"
touch "$plugins/funcoder.app-shortcuts/shortcuts.py"
echo original > "$plugins/ntw.cheatsheet/sentinel"
echo '{"plugins":[]}' > "$XDG_CONFIG_HOME/omarchy/shell.json"
if "$repo/install.sh" >"$tmp/log" 2>&1; then
  echo 'Missing registration must fail' >&2; exit 1
fi
[[ -f $plugins/ntw.cheatsheet/sentinel ]]
echo '{"plugins":[{"id":"ntw.cheatsheet"}]}' > "$XDG_CONFIG_HOME/omarchy/shell.json"
"$repo/install.sh"
"$repo/install.sh" --check
"$repo/install.sh"
[[ $(readlink -f "$plugins/ntw.cheatsheet") == "$repo" ]]
backups=("$plugins"/ntw.cheatsheet.backup.*/plugin/sentinel)
[[ ${#backups[@]} == 1 && $(cat "${backups[0]}") == original ]]
(
  export HOME=$tmp/launcher-home
  link=$HOME/.local/bin/cheatsheet-herdr
  "$repo/install.sh" --install-herdr-launcher
  "$repo/install.sh" --install-herdr-launcher
  [[ -x $link && $(readlink -f "$link") == "$repo/scripts/cheatsheet-herdr" ]]
  "$repo/install.sh" --remove-herdr-launcher
  "$repo/install.sh" --remove-herdr-launcher
  [[ ! -L $link ]]
  echo original > "$link"
  for option in --install-herdr-launcher --remove-herdr-launcher; do
    if "$repo/install.sh" "$option"; then
      echo "Unexpected success overwriting $link" >&2
      exit 1
    fi
  done
  [[ $(cat "$link") == original ]]
)
echo 'Installer checks passed'
