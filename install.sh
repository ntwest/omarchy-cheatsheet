#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
config=${XDG_CONFIG_HOME:-$HOME/.config}
plugins=$config/omarchy/plugins
target=$plugins/ntw.cheatsheet

case ${1:-} in
--help)
	echo 'Usage: ./install.sh [--check | --install-herdr-launcher | --remove-herdr-launcher]'
	echo 'Copies the plugin into Omarchy. Register ntw.cheatsheet in shell.json first.'
	exit 0
	;;
--install-herdr-launcher | --remove-herdr-launcher)
	if [[ $# == 1 ]]; then
		mode=--apply
		if [[ $1 == --remove-herdr-launcher ]]; then
			mode=--restore
		fi
		exec python3 -B "$repo/scripts/cheatsheet-setup.py" herdr --launcher-only "$mode"
	fi
	;;
esac
[[ $# == 0 || ($# == 1 && $1 == --check) ]] || {
	echo 'Invalid arguments' >&2
	exit 2
}

payload=(
	manifest.json Panel.qml LICENSE THIRD_PARTY_NOTICES.md preview.png install.sh setup
	helper lib library service skills ui
	scripts/cheatsheet-setup.py scripts/setup_bindings.py scripts/setup_herdr.py scripts/runtime_bindings.py
	scripts/cheatsheet-herdr scripts/check-shortcuts.py
)
executables=(install.sh setup helper/shortcuts.py helper/shortcut_extractor.py scripts/cheatsheet-herdr scripts/cheatsheet-setup.py scripts/check-shortcuts.py)
library_files=("$repo"/library/*.json)
[[ -f ${library_files[0]} ]] || {
	echo "Missing shortcut library: $repo/library" >&2
	exit 1
}
for file in manifest.json Panel.qml ui/CheatSheet.qml ui/ConfigureMenu.qml ui/KeyCombo.qml ui/KeyLegend.qml ui/HeldKeys.qml ui/HeldKeys.lua ui/RuntimeBindings.qml ui/SearchWords.json ui/ShortcutRow.qml lib/HyprctlLua.js lib/TabMemory.js lib/ShortcutTransforms.js lib/DisplayLabels.js lib/ColumnPages.js lib/WindowChrome.js lib/HelperResponse.js lib/ManualLinks.js lib/RuntimePaths.js lib/ViewportPaging.js lib/Search.js helper/shortcuts.py helper/agent_lookup.py helper/shortcut_extractor.py helper/lock_watcher.py scripts/cheatsheet-setup.py scripts/setup_bindings.py scripts/setup_herdr.py scripts/runtime_bindings.py scripts/cheatsheet-herdr scripts/check-shortcuts.py skills/customizing-cheatsheet/SKILL.md service/qmldir service/ShortcutService.qml service/HelperRequest.qml; do
	[[ -f $repo/$file ]] || {
		echo "Missing panel file: $file" >&2
		exit 1
	}
done
node - "$config/omarchy/shell.json" <<'JS'
const fs = require('node:fs');
const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (!config.plugins?.some(p => p === 'ntw.cheatsheet' || p?.id === 'ntw.cheatsheet')) {
  throw new Error('Register ntw.cheatsheet in shell.json plugins before installing');
}
JS

verify_copy() {
	local directory=$1 invalid file
	[[ -d $directory && ! -L $directory && ! -e $directory/.git ]] || return 1
	invalid=$(find "$directory" ! -type d ! -type f -print -quit) || return 1
	[[ -z $invalid ]] || return 1
	for file in "${payload[@]}"; do
		diff -qr --no-dereference -x __pycache__ -- "$repo/$file" "$directory/$file" || return 1
	done
	for file in "${executables[@]}"; do
		[[ -x $directory/$file ]] || return 1
	done
}

if [[ ${1:-} == --check ]]; then
	verify_copy "$target" || {
		echo "Missing, outdated, or linked installation at $target. Run ./install.sh to copy the plugin." >&2
		exit 1
	}
	echo "Verified installed copy: $target"
	exit 0
fi

mkdir -p -- "$plugins"
exec {lock}<"$plugins"
flock -x "$lock"
if verify_copy "$target" >/dev/null 2>&1; then
	echo "Already installed: $target"
	exit 0
fi

stage=$(mktemp -d "$plugins/.ntw.cheatsheet.stage.XXXXXXXX")
backup=
previous=
cleanup() {
	if [[ -n $previous && ! -e $target && ! -L $target && (-e $previous || -L $previous) ]]; then
		mv -T -- "$previous" "$target" || echo "Previous installation is recoverable at $previous" >&2
	fi
	rm -rf -- "$stage"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

candidate=$stage/plugin
mkdir -- "$candidate"
tar -C "$repo" --exclude=__pycache__ -cf - -- "${payload[@]}" | tar -C "$candidate" -xf -
verify_copy "$candidate" || {
	echo "Could not stage a complete plugin copy from $repo" >&2
	exit 1
}
if [[ -e $target || -L $target ]]; then
	backup=$(mktemp -d "${target}.backup.XXXXXXXX")
	previous=$backup/plugin
	mv -T -- "$target" "$previous"
	echo "Previous installation: $previous"
fi
mv -T -- "$candidate" "$target"
echo "Installed: $target"
echo 'Restart the Omarchy shell when ready to clear its QML cache: omarchy restart shell'
