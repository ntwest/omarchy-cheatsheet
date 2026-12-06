# omarchy-cheatsheet task runner. `just` lists the recipes; `just ci` is the full gate.

set shell := ["bash", "-euo", "pipefail", "-c"]
set dotenv-filename := ".env.just"
set positional-arguments

# List recipes
default:
    @just --list --unsorted

# Run the full CI gate
ci: lint typecheck test agent-practice-docs agent-practice-sprawl

# Run the full local gate
check: ci

# Run the logic, offscreen QML, and installer checks
test:
    ./verify.sh

# Run all checks, including the desktop integration suite
test-desktop:
    ./verify.sh --desktop

# Run selected Node tests with the supplied options
test-node +ARGS:
    ./verify.sh --node "$@"

# Run offscreen Qt tests with the supplied runner options
test-qml *ARGS:
    ./verify.sh --qml "$@"

# Run the Hyprland key timing tests
test-lua:
    lua tests/held-keys.test.lua

# Format Python and shell sources in place
format:
    uvx ruff format shortcuts.py agent_lookup.py shortcut_extractor.py scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/cheatsheet-herdr tests/
    shfmt -w install.sh verify.sh

# Check Python and shell formatting
format-check:
    uvx ruff format --check shortcuts.py agent_lookup.py shortcut_extractor.py scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/cheatsheet-herdr tests/
    shfmt -d install.sh verify.sh

# Lint Python, shell, JavaScript, and QML sources
lint: format-check
    uvx ruff check shortcuts.py agent_lookup.py shortcut_extractor.py scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/cheatsheet-herdr tests/
    shellcheck install.sh verify.sh
    just eslint --no-warn-ignored *.js tests/*.cjs
    just qmllint Panel.qml CheatSheet.qml KeyCombo.qml KeyLegend.qml HeldKeys.qml ShortcutRow.qml service/ShortcutService.qml service/HelperRequest.qml

# Type-check Python sources with basedpyright
typecheck:
    uvx basedpyright

# Lint JavaScript with the supplied ESLint options
eslint *ARGS:
    npx --yes eslint@10.15.0 "$@"

# Lint the supplied QML files with Qt's linter
qmllint +ARGS:
    "${QMLLINT:-/usr/lib/qt6/bin/qmllint}" "$@"

# Run ShellCheck with the supplied options and files
shellcheck +ARGS:
    shellcheck "$@"

# Check or format shell files with the supplied shfmt options
shfmt +ARGS:
    shfmt "$@"

# Install the panel or verify the installed link with --check
install *ARGS:
    ./install.sh "$@"

# Check repository documentation
agent-practice-docs:
    agent-practice-docs check --strict --repo .

# Check growth against the saved baseline
agent-practice-sprawl *ARGS:
    agent-practice-sprawl check --no-update "$@"

# Remove this project's unlocked, marked scratch runs.
clean:
    @scripts/clean-build-scratch cheatsheet
