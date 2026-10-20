---
title: Standalone panel installation and extraction
kind: runbook
status: active
last_verified: 2026-10-20
---

# Standalone panel installation and extraction

This checkout contains the ntw.cheatsheet panel and its tests. Six panel commits
were extracted from machine-configuration-omarchy-main, followed by its current
uncommitted panel changes. The helper remains a separate dependency.

## Work in this checkout

Run the renderer tests and installer checks without changing the desktop:

```bash
node --test tests/*.test.cjs
bash tests/install.test.bash
```

The workspace mounts `.git` read-only. Git metadata therefore lives in
`.git-local`; use `./git-local status`, `./git-local log`, and other Git commands
through that wrapper here. There is no remote. `extraction.bundle` carries the
standalone history and can create a normal checkout elsewhere:

```bash
git clone extraction.bundle /path/to/new/omarchy-cheatsheet
```

The inherited [panel reference](README.md) describes rendering and controls.
Its historical helper branch and patch paths describe the original machine.
On this machine the helper HEAD was f0ffa05 at inspection, with additional
uncommitted changes. Do not reset or replace it.

## Install the panel

The runtime requires Omarchy shell, Quickshell, QtQuick, Hyprland, Python for the
helper, and the separate funcoder.app-shortcuts plugin with layer support.
The QML imports qs.Commons and qs.Ui from the Omarchy shell host. Node.js is
needed for tests and the installer's shell registration check. Herdr events are
optional; focus changes still refresh the panel without herdr.

The installer requires an existing ntw.cheatsheet entry in shell.json's plugins
array. It preserves shell configuration and keybindings. For a fresh machine,
add that entry and bind the shell toggle/call commands described in README.md.

```bash
./install.sh
./install.sh --check
```

The installer links this checkout to the plugin directory under
`${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins`. It moves an existing panel
into a uniquely named backup directory first. Keep this checkout at a stable
path. The checked-in shortcuts directory is reference data; installation does
not overwrite the helper's separate shortcut library.

Restart the shell when ready to clear Qt's QML cache:

```bash
omarchy restart shell
```

Then toggle the panel with Super+Shift+K and check the tabs and paging. Automated
Node tests exercise extracted JavaScript functions and source contracts; they
do not instantiate QML or verify the visible surface.

To undo installation, remove only the ntw.cheatsheet symlink and move the
printed backup's plugin directory back into its place. Restart the shell again.

## Complete machine configuration integration

This session cannot write the source repository or live plugin directory.
The installed panel remains an independent copy. Live linkage and the following
source migration are pending, not verified as applied.

Before changing the source, compare its cheatsheet directory with this checkout
again. Another session may have edited it since extraction. Preserve new changes
before replacing that directory with a compatibility symlink to
`../omarchy-cheatsheet`. That relative target assumes both repositories remain
siblings. Keep the machine's Hyprland bindings and shell registration unchanged.

Update the machine README's cheat sheet entry to point at this standalone
repository. Keep helper patches in the machine repository; they belong to the
separate dependency. The compatibility symlink keeps older local cheatsheet
paths working, but fresh machine checkouts must also acquire this repository.

Run this repository's installer and its linkage check after applying that
migration. A full shell restart and visible panel check remain required.

The prepared patch replaces the source's cheatsheet directory with that
compatibility symlink and updates its README. It includes deletion records for
all copied source files, including untracked tests, so plain `git apply` can
check their exact contents. Do not use `git apply --index`: those tests are not
tracked in the source index. Review and check the patch immediately before use:

```bash
git -C /mnt/work/projects/machine-configuration-omarchy-main apply --check /mnt/work/projects/omarchy-cheatsheet/integration/machine-configuration.patch
git -C /mnt/work/projects/machine-configuration-omarchy-main apply /mnt/work/projects/omarchy-cheatsheet/integration/machine-configuration.patch
./install.sh
./install.sh --check
```

The extracted Panel.qml preserves the installed background opacity of 1.0.
The source copy used 0.97; this was the only runtime difference found between
the source and installed copies.
