---
title: Standalone panel installation and extraction
kind: runbook
status: active
last_verified: 2026-12-05
---

# Standalone panel installation and extraction

This checkout contains the ntw.cheatsheet panel and its tests. Six panel commits
were extracted from machine-configuration-omarchy-main, followed by its then-uncommitted
panel changes. Those changes are committed in this repository. Originally the helper remained a separate dependency, though `ntw.cheatsheet` is now self-contained and bundles `shortcuts.py`, `shortcut_extractor.py`, and `library/`.

## Trigger

Use this guide when installing the extracted panel, checking the downstream link, or restoring a previous installation.

## Work in this checkout

Run the Node, Qt component, and installer checks without changing the desktop:

```bash
./verify.sh
```

Desktop checks run real QML objects and controlled child processes in separate
Quickshell instances. They cover helper failures and recovery, tab memory,
stale responses, paging, and docking. Temporary helpers, configuration
directories, and event sockets keep the tests separate from the running desktop
shell.

These checks require Quickshell, QtTest, the installed Omarchy shell at
`/usr/share/omarchy/shell`, and a desktop session. On omarchy-main, start a nested Hyprland session with a Foot window. Use it for the tab-memory smoke test. From this checkout, run:

```bash
sandbox_id=$(gui-sandbox up --lifetime 5min -- foot -- sleep 200)
gui-sandbox exec "$sandbox_id" -- just --working-directory "$PWD" --justfile "$PWD/justfile" test-desktop
gui-sandbox down "$sandbox_id"
```

Set `QMLTESTRUNNER` to override the Qt test runner path. Desktop checks also accept
`OMARCHY_SHELL_ROOT` for a nondefault Omarchy shell path.

This is a normal Git repository. Use `git status` and `git log` here. The
`git-local` wrapper remains as a compatibility command from the initial extraction,
when the sandbox blocked `.git` writes. This checkout now has an `origin` remote. `extraction.bundle`
carries the standalone history and can create another checkout elsewhere:

```bash
git clone extraction.bundle /path/to/new/omarchy-cheatsheet
```

The inherited [panel reference](README.md) describes rendering and controls.
The [extraction record](provenance/source.json) identifies the original source and six commits. At extraction the helper was at f0ffa05 with additional uncommitted changes. Preserve those changes when restoring the panel.

## Preconditions

The runtime requires Omarchy shell, Quickshell, QtQuick, Hyprland, and Python for the
bundled `shortcuts.py` helper and `library/`. A helper that returns one app and desktop bindings is sufficient. Nested tabs require layer support.
The QML imports qs.Commons and qs.Ui from the Omarchy shell host. Node.js is
needed for tests and the installer's shell registration check. Herdr events are
optional; focus changes still refresh the panel without herdr.
The QML tests use QtTest and qmltestrunner from qt6-declarative on Arch.
For pane memory the service runs `herdr api snapshot` with a two-second QML timer.
If the pane query fails, shortcuts still display without saving a pane choice.

The installer requires an existing ntw.cheatsheet entry in shell.json's plugins
array. It preserves shell configuration and keybindings. For a fresh machine,
add that entry and bind the panel toggle described in the [panel reference](README.md#install).

## Steps

```bash
./install.sh
./install.sh --check
```

The installer links this checkout to the plugin directory under
`${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins`. It moves an existing panel
into a uniquely named backup directory first. Keep this checkout at a stable
path. The checked-in `shortcuts/` directory is reference data; the bundled
helper reads `library/` from this checkout and user overrides from `~/.local/share/omarchy-cheatsheet/shortcuts/` (falling back to `~/.local/share/funcoder-app-shortcuts/shortcuts/`).

Restart the shell when ready to clear Qt's QML cache:

```bash
omarchy restart shell
```

## Verification

Open the panel with the configured Cheat sheet binding (default hint Super+Ctrl+Alt+K). Check the tabs and paging.

Automated Node tests import the JavaScript modules directly. Qt tests
instantiate the key, legend, and row components. Runtime tests execute the
service, renderer, panel, and embedded page as real QML objects. No test
extracts function bodies from QML source.

The separate shell smoke test loads both layouts but does not verify a visible docked
surface.

During the October 20 integration, all 32 tests passed. The restarted shell opened the panel,
accepted tab and paging commands, and rendered the shortcuts in a captured desktop
image.

## Rollback

To undo installation, remove only the ntw.cheatsheet symlink. If the installer
made a backup, move the printed backup's plugin directory back into its place.
Restart the shell again.

## Machine configuration integration

Integration was applied on 2026-10-20. The machine repository's cheatsheet path
is a compatibility symlink to this repository. Its README points at this source.
The live ntw.cheatsheet plugin directory also links here. Both repositories must
remain siblings for the relative compatibility symlink to resolve.

The machine's Hyprland bindings and shell registration remain unchanged. At the time of
extraction, helper patches stayed in the machine repository because the helper was a separate
dependency, and its local changes were preserved; the helper and `library/` are now bundled directly in this repository.

The installer backed up the previous plugin at
`/home/ntw/.config/omarchy/plugins/ntw.cheatsheet.backup.XhkbZVDB/plugin`.
The shell was restarted, and the live panel passed opening, tab, paging, and
rendering checks. The panel was closed after verification, matching its initial state.

The patch in `integration/machine-configuration.patch` records the completed
migration. Do not reapply it. Its preparation script is for the pre-migration
source layout. Fresh machine checkouts must also acquire this standalone
repository and run its installer. Check current linkage with:

```bash
readlink -f /mnt/work/projects/machine-configuration-omarchy-main/cheatsheet
./install.sh --check
```

The extracted Panel.qml preserves the installed background opacity of 1.0.
The source copy used 0.97; this was the only runtime difference found between
the source and installed copies.
