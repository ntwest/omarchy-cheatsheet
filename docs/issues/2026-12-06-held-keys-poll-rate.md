---
Status: resolved
Owner: ntw
Created: 2026-12-06
Last verified: 2026-12-06
Kind: issue
Level: I2
---

# Held-key highlighting runs hyprctl 20 times a second

## Agent Index

- **Kind:** issue
- **Status:** resolved
- **Level:** I2
- **Last verified:** 2026-12-06
- **Resolution:** Fixed — switched to Hyprland custom event push (`hl.dispatch(hl.dsp.event(...))` + `Quickshell.Hyprland.rawEvent`) with a 5 s lease/lock heartbeat.
- **Severity:** Low — wasted work, and it made a Hyprland crash likely
- **Affected version:** master at 1f01173
- **Read when:** changing `HeldKeys.qml` or `HeldKeys.lua`, or looking at
  cheat-sheet CPU use or hyprctl traffic.
- **Search terms:** held keys, pollTimer, 50 ms, hyprctl batch, repl, key
  highlighting, poll rate
- **Relates to:** [HeldKeys.qml](../../ui/HeldKeys.qml)

## Summary

While the cheat sheet is open with key highlighting on, `HeldKeys.qml` starts a
new `hyprctl` process every 50 ms, which is 20 a second, to ask `HeldKeys.lua`
which keys are held. Each poll is a process start, a socket round trip and a Lua
call. Polling may not be needed at all, and if it is, it may not need to be this
fast.

This came up in the 2026-12-06 upgrade crash. Each poll was misread as a "reload
everything" request, and polling this often made it near certain that one would
land in the moment the keyboard layout files were missing. Commit `1f01173`
stops the misreading, but the poll rate is unchanged.

## Questions to answer

1. **Can Hyprland push held-key changes instead?** The Lua side already sees
   every key event through `hl.on("input.keyboard.key", ...)`. If it can send
   an event the shell can listen for, such as on Hyprland's event socket, the
   panel would update only when a key changes.
2. **If polling stays, how fast does it need to be?** Highlighting waits 150 ms
   (`holdDelayMs`) before showing a held key anyway. A 100–150 ms poll may look
   the same.
3. **Can one long-lived connection replace a new process per poll?** For
   example, the shell could talk to the hyprctl socket directly instead of
   running the `hyprctl` binary each time.

## Resolution

Switched held-key updates from 50 ms `hyprctl` polling to push events:

- `HeldKeys.lua` pushes `ntw.cheatsheet:held:<codes>` via
  `hl.dispatch(hl.dsp.event(...))` only when the held set changes (after the
  150 ms hold delay or on release), with a 15 s lease.
- `HeldKeys.qml` listens to `Quickshell.Hyprland` (`Hyprland.rawEvent`) for
  `custom>>ntw.cheatsheet:held:...` events, and uses a 5 s heartbeat (1 s while
  locked) solely to renew the Lua lease and check lock-screen state.
- `HyprctlLua.js` checks `hl._ntwCheatSheetHeld.pushEvents` so running Hyprland
  sessions hot-reload the updated `HeldKeys.lua` on next open.
