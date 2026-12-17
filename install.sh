#!/usr/bin/env bash
# Link this checkout into Omarchy; preserve an existing installation as a backup.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
config=${XDG_CONFIG_HOME:-$HOME/.config}
target=$config/omarchy/plugins/ntw.cheatsheet
if [[ ${1:-} == --help ]]; then
	echo 'Usage: ./install.sh [--check | --install-herdr-launcher | --remove-herdr-launcher]'
	echo 'Links this self-contained plugin into Omarchy; requires an existing ntw.cheatsheet shell registration.'
	exit 0
fi
if [[ $# == 1 && ($1 == --install-herdr-launcher || $1 == --remove-herdr-launcher) ]]; then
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
		[[ -x $launcher ]] || {
			echo "Missing executable: $launcher" >&2
			exit 1
		}
		mkdir -p -- "$(dirname -- "$link")"
		ln -sT -- "$launcher" "$link"
		echo "Installed $link. Use it in the terminal command that launches Herdr."
	fi
	exit 0
fi
[[ $# == 0 || ($# == 1 && $1 == --check) ]] || {
	echo 'Invalid arguments' >&2
	exit 2
}
[[ -d $repo/library ]] || {
	echo "Missing shortcut library: $repo/library" >&2
	exit 1
}
for file in manifest.json Panel.qml ui/CheatSheet.qml ui/ConfigureMenu.qml ui/KeyCombo.qml ui/KeyLegend.qml ui/HeldKeys.qml ui/HeldKeys.lua ui/SearchWords.json ui/ShortcutRow.qml lib/HyprctlLua.js lib/TabMemory.js lib/ShortcutTransforms.js lib/DisplayLabels.js lib/ColumnPages.js lib/WindowChrome.js lib/HelperResponse.js lib/ManualLinks.js lib/RuntimePaths.js lib/ViewportPaging.js lib/Search.js helper/shortcuts.py helper/agent_lookup.py helper/shortcut_extractor.py helper/lock_watcher.py scripts/cheatsheet-setup.py scripts/cheatsheet-herdr scripts/check-shortcuts.py skills/customizing-cheatsheet/SKILL.md service/qmldir service/ShortcutService.qml service/HelperRequest.qml; do
	[[ -f $repo/$file ]] || {
		echo "Missing panel file: $file" >&2
		exit 1
	}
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
		echo "Panel is not linked to $repo" >&2
		exit 1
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
