#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
case ${1:-} in
  '') desktop=false ;;
  --desktop) desktop=true ;;
  --help) echo 'Usage: ./verify.sh [--desktop]'; echo 'Desktop checks need Quickshell, Omarchy, gshulga.side-panel, and a desktop session.'; exit 0 ;;
  *) echo 'Usage: ./verify.sh [--desktop]' >&2; exit 2 ;;
esac
[[ $# -le 1 ]] || { echo 'Too many arguments' >&2; exit 2; }
cd -- "$repo"
node --test tests/*.test.cjs
QT_QPA_PLATFORM=offscreen "${QMLTESTRUNNER:-/usr/lib/qt6/bin/qmltestrunner}" -input tests/qml
bash tests/install.test.bash
if "$desktop"; then
  node --test tests/runtime.cjs
  node --test tests/shell-smoke.cjs
else
  echo 'Desktop checks omitted; run ./verify.sh --desktop to include them.'
fi
git diff --check
