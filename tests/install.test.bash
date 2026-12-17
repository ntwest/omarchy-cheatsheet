#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export XDG_CONFIG_HOME=$tmp/config
export XDG_DATA_HOME=$tmp/data XDG_STATE_HOME=$tmp/state
export HOME=$tmp/home
plugins=$XDG_CONFIG_HOME/omarchy/plugins
target=$plugins/ntw.cheatsheet
mkdir -p "$target" "$HOME"
echo original >"$target/sentinel"
echo '{"plugins":[]}' >"$XDG_CONFIG_HOME/omarchy/shell.json"
if "$repo/install.sh" >"$tmp/log" 2>&1; then
	echo 'Missing registration must fail' >&2
	exit 1
fi
[[ -f $target/sentinel ]]
echo '{"plugins":[{"id":"ntw.cheatsheet"}]}' >"$XDG_CONFIG_HOME/omarchy/shell.json"
"$repo/install.sh"
"$repo/install.sh" --check
"$repo/install.sh"
[[ -d $target && ! -L $target && ! -e $target/.git && ! -e $target/tests ]]
installed_link=$(find "$target" -type l -print -quit)
[[ -z $installed_link ]]
backups=("$plugins"/ntw.cheatsheet.backup.*/plugin/sentinel)
[[ ${#backups[@]} == 1 ]]
original=$(cat -- "${backups[0]}")
[[ $original == original ]]

source_copy=$tmp/source
mv -- "$target" "$source_copy"
ln -s -- "$repo" "$target"
if "$source_copy/install.sh" --check; then
	echo 'Legacy plugin link must fail --check' >&2
	exit 1
fi
ln -s -- "$repo/Panel.qml" "$source_copy/ui/unexpected.qml"
if "$source_copy/install.sh"; then
	echo 'A symlink in the staged payload must fail installation' >&2
	exit 1
fi
[[ -L $target ]]
legacy_target=$(readlink -- "$target")
[[ $legacy_target == "$repo" ]]
rm -- "$source_copy/ui/unexpected.qml"
"$source_copy/install.sh"
"$source_copy/install.sh" --check
[[ -d $target && ! -L $target ]]
legacy_backups=()
for backup in "$plugins"/ntw.cheatsheet.backup.*/plugin; do
	if [[ -L $backup ]]; then
		legacy_backups+=("$backup")
	fi
done
[[ ${#legacy_backups[@]} == 1 ]]
legacy_target=$(readlink -- "${legacy_backups[0]}")
[[ $legacy_target == "$repo" ]]
echo '// test source edit' >>"$source_copy/Panel.qml"
if "$source_copy/install.sh" --check; then
	echo 'Changed source must cause --check to report a stale copy' >&2
	exit 1
fi
cmp "$target/Panel.qml" "$repo/Panel.qml"
"$source_copy/install.sh"
"$source_copy/install.sh" --check
cmp "$target/Panel.qml" "$source_copy/Panel.qml"

(
	link=$HOME/.local/bin/cheatsheet-herdr
	mkdir -p "$(dirname "$link")" "$tmp/legacy/scripts"
	legacy=$tmp/legacy/scripts/cheatsheet-herdr
	sed '/^# >>> ntw.cheatsheet.herdr$/d' "$repo/scripts/cheatsheet-herdr" >"$legacy"
	chmod +x "$legacy"
	ln -s -- "$legacy" "$link"
	"$source_copy/install.sh" --install-herdr-launcher
	"$source_copy/install.sh" --install-herdr-launcher
	[[ -x $link && ! -L $link ]]
	cmp "$link" "$source_copy/scripts/cheatsheet-herdr"
	if cmp -s "$link" "$legacy"; then
		echo 'Legacy launcher source should remain unchanged' >&2
		exit 1
	fi
	echo '# test source edit' >>"$source_copy/scripts/cheatsheet-herdr"
	cmp "$link" "$repo/scripts/cheatsheet-herdr"
	"$source_copy/install.sh" --install-herdr-launcher
	cmp "$link" "$source_copy/scripts/cheatsheet-herdr"
	"$repo/install.sh" --remove-herdr-launcher
	"$repo/install.sh" --remove-herdr-launcher
	[[ ! -e $link && ! -L $link ]]
	ln -s -- "$tmp/nonexistent" "$link"
	if "$repo/install.sh" --install-herdr-launcher; then
		echo 'An unrelated dangling link must be preserved' >&2
		exit 1
	fi
	unrelated_target=$(readlink -- "$link")
	[[ $unrelated_target == "$tmp/nonexistent" ]]
	rm -- "$link"
	echo original >"$link"
	for option in --install-herdr-launcher --remove-herdr-launcher; do
		if "$repo/install.sh" "$option"; then
			echo "Unexpected success overwriting $link" >&2
			exit 1
		fi
	done
	launcher_content=$(cat -- "$link")
	[[ $launcher_content == original ]]
)
moved_source=$tmp/moved-source
mv -- "$source_copy" "$moved_source"
"$target/install.sh" --check
python3 -B "$target/scripts/cheatsheet-setup.py" --help >/dev/null
python3 -B "$target/helper/shortcuts.py" --help >/dev/null
git clone --quiet "$repo" "$tmp/clean-clone"
if command -v omarchy-plugin-validate >/dev/null; then
	omarchy-plugin-validate "$tmp/clean-clone"
fi
clone_link=$(find "$tmp/clean-clone" -name .git -prune -o -type l -print -quit)
[[ -z $clone_link ]]
[[ -x $tmp/clean-clone/helper/shortcuts.py ]]
[[ -f $tmp/clean-clone/helper/agent_lookup.py ]]
[[ -f $tmp/clean-clone/helper/shortcut_extractor.py ]]
[[ -f $tmp/clean-clone/helper/lock_watcher.py ]]
[[ -d $tmp/clean-clone/library ]]
echo 'Installer checks passed'
