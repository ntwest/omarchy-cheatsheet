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

# Format Python, shell, and TOML sources in place
format:
    uvx ruff format helper/ scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/setup_bindings.py scripts/setup_herdr.py scripts/runtime_bindings.py scripts/cheatsheet-herdr tests/
    shfmt -w install.sh verify.sh
    just format-toml-config

# Format tracked TOML files in place
format-toml-config:
    #!/bin/sh
    set -euf
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*.toml')
    [ "$#" -gt 0 ] || { echo "no TOML files; skipping"; exit 0; }
    command -v taplo >/dev/null || { echo "install taplo" >&2; exit 1; }
    taplo fmt "$@"

# Check Python, shell, justfile, and TOML formatting
format-check: format-check-config
    uvx ruff format --check helper/ scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/setup_bindings.py scripts/setup_herdr.py scripts/runtime_bindings.py scripts/cheatsheet-herdr tests/
    shfmt -d install.sh verify.sh

# Check justfile and TOML formatting
format-check-config: format-check-just-config format-check-toml-config

format-check-just-config:
    #!/bin/sh
    set -euf
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*justfile' '*Justfile' '*.just')
    [ "$#" -gt 0 ] || { echo "no justfiles; skipping"; exit 0; }
    for f in "$@"; do just --unstable --fmt --check --justfile "$f"; done

format-check-toml-config:
    #!/bin/sh
    set -euf
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*.toml')
    [ "$#" -gt 0 ] || { echo "no TOML files; skipping"; exit 0; }
    command -v taplo >/dev/null || { echo "install taplo" >&2; exit 1; }
    taplo fmt --check "$@"

# Lint Python, shell, JavaScript, QML, Lua syntax, and config/docs
lint: format-check syntax-lua lint-config
    uvx ruff check helper/ scripts/check-shortcuts.py scripts/cheatsheet-setup.py scripts/setup_bindings.py scripts/setup_herdr.py scripts/runtime_bindings.py scripts/cheatsheet-herdr tests/
    shellcheck install.sh verify.sh
    just eslint --no-warn-ignored lib/*.js tests/*.cjs
    just qmllint Panel.qml ui/CheatSheet.qml ui/ConfigureMenu.qml ui/KeyCombo.qml ui/KeyLegend.qml ui/HeldKeys.qml ui/RuntimeBindings.qml ui/ShortcutRow.qml service/ShortcutService.qml service/HelperRequest.qml

# Parse every tracked Lua file with the target version's compiler
syntax-lua:
    #!/bin/sh
    set -euf
    luac=${LUAC:-luac}
    command -v "$luac" >/dev/null || { echo "install $luac for the target Lua version, or set LUAC" >&2; exit 1; }
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*.lua')
    [ "$#" -gt 0 ] || { echo "syntax-lua: no tracked .lua files" >&2; exit 1; }
    "$luac" -p "$@"

# Lint TOML and Markdown config/docs
lint-config: lint-toml-config lint-md-config

lint-toml-config:
    #!/bin/sh
    set -euf
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*.toml')
    [ "$#" -gt 0 ] || { echo "no TOML files; skipping"; exit 0; }
    command -v taplo >/dev/null || { echo "install taplo" >&2; exit 1; }
    taplo lint "$@"

lint-md-config:
    #!/bin/sh
    set -euf
    IFS='
    '
    set -- $(git -c core.quotepath=off ls-files -- '*.md')
    [ "$#" -gt 0 ] || { echo "no Markdown files; skipping"; exit 0; }
    command -v markdownlint-cli2 >/dev/null || { echo "install markdownlint-cli2" >&2; exit 1; }
    markdownlint-cli2 "$@"

# Type-check Python sources with basedpyright
typecheck:
    uvx basedpyright

# Lint JavaScript with the supplied ESLint options
eslint *ARGS:
    npx --yes eslint@10.15.0 "$@"

# Lint the supplied QML files with Qt's linter
qmllint +ARGS:
    #!/bin/sh
    set -eu
    q=${QMLLINT:-}
    if [ -z "$q" ]; then
        for c in qmllint6 qmllint-qt6 qmllint /usr/lib/qt6/bin/qmllint /usr/lib64/qt6/bin/qmllint; do
            if command -v "$c" >/dev/null 2>&1; then q=$c; break; fi
        done
    fi
    command -v "$q" >/dev/null 2>&1 || { echo "install Qt 6.8 or later qmllint, or set QMLLINT" >&2; exit 1; }
    exec "$q" "$@"

# Mutation testing on Python modules (kept out of check/ci; see mutation-testing)
mutate-py *ARGS:
    uvx --with pytest mutmut run "$@"

# Show surviving Python mutants from the last mutate-py run
mutate-py-results *ARGS:
    uvx --with pytest mutmut results "$@"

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
