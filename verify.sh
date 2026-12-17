#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
focused=
case ${1:-} in
'') desktop=false ;;
--desktop) desktop=true ;;
--node)
	focused=node
	shift
	[[ $# -gt 0 ]] || {
		echo '--node requires a test path or option' >&2
		exit 2
	}
	;;
--qml)
	focused=qml
	shift
	;;
--help)
	echo 'Usage: ./verify.sh [--desktop | --node NODE_TEST_ARG ... | --qml QML_TEST_ARG ...]'
	echo 'Desktop checks need Quickshell, Omarchy, and a desktop session.'
	exit 0
	;;
*)
	echo 'Usage: ./verify.sh [--desktop | --node NODE_TEST_ARG ... | --qml QML_TEST_ARG ...]' >&2
	exit 2
	;;
esac
[[ -n $focused || $# -le 1 ]] || {
	echo 'Too many arguments' >&2
	exit 2
}
if [[ -v BUILD_SCRATCH_ROOT ]]; then
	if [[ ! -d $BUILD_SCRATCH_ROOT ]]; then
		printf 'BUILD_SCRATCH_ROOT is not an existing directory: %q\n' "$BUILD_SCRATCH_ROOT" >&2
		exit 1
	fi
	if [[ ! -w $BUILD_SCRATCH_ROOT || ! -x $BUILD_SCRATCH_ROOT ]]; then
		printf 'BUILD_SCRATCH_ROOT is not writable or searchable: %q\n' "$BUILD_SCRATCH_ROOT" >&2
		exit 1
	fi
	if ! command -v flock >/dev/null; then
		echo 'Scratch verification requires flock.' >&2
		exit 1
	fi
	if ! scratch_root=$(cd -- "$BUILD_SCRATCH_ROOT" && pwd -P) ||
		! scratch_run=$(mktemp -d -- "$scratch_root/cheatsheet.XXXXXXXX"); then
		printf 'Cannot create a private run directory under BUILD_SCRATCH_ROOT: %q\n' "$BUILD_SCRATCH_ROOT" >&2
		exit 1
	fi
	# Keep the directory inode locked until the verification shell exits.
	if ! exec {scratch_lock}<"$scratch_run" || ! flock --exclusive --nonblock "$scratch_lock"; then
		printf 'Cannot lock the scratch run directory: %q\n' "$scratch_run" >&2
		exit 1
	fi
	export TMPDIR="$scratch_run"
	: >"$scratch_run/.build-scratch-run"
	printf 'Verification scratch directory: %s\n' "$TMPDIR"
fi
cd -- "$repo"
case $focused in
node)
	node --test "$@"
	exit
	;;
qml)
	QT_QPA_PLATFORM=offscreen "${QMLTESTRUNNER:-/usr/lib/qt6/bin/qmltestrunner}" -input tests/qml "$@"
	exit
	;;
esac
node --test tests/*.test.cjs
python3 -B tests/cheatsheet-herdr.test.py
python3 -B -m unittest discover -s tests -p 'test_*.py'
python3 -B scripts/check-shortcuts.py library
if command -v lua >/dev/null; then
	lua tests/held-keys.test.lua
fi
if command -v omarchy-plugin-validate >/dev/null; then
	omarchy-plugin-validate "$repo"
fi
privacy_status=0
privacy_paths=(*.qml helper/ ui/ lib/ service/ library/ scripts/ docs/)
if [[ -e provenance ]]; then
	privacy_paths+=(provenance/)
fi
grep -rnE --exclude-dir=__pycache__ '/home/ntw|/mnt/work/projects|omarchy-main|machine-configuration-omarchy-main' -- "${privacy_paths[@]}" || privacy_status=$?
if [[ $privacy_status -eq 0 ]]; then
	echo 'Privacy check failed: personal path or host reference found in runtime, bundled, or docs files' >&2
	exit 1
elif [[ $privacy_status -ne 1 ]]; then
	echo 'Privacy check errored' >&2
	exit "$privacy_status"
fi
QT_QPA_PLATFORM=offscreen "${QMLTESTRUNNER:-/usr/lib/qt6/bin/qmltestrunner}" -input tests/qml
bash tests/install.test.bash
if "$desktop"; then
	node --test tests/runtime.cjs
	node --test tests/shell-smoke.cjs
else
	echo 'Desktop checks omitted; run ./verify.sh --desktop to include them.'
fi
git --no-pager diff --check
