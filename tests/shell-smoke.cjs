// Run separately: node --test tests/shell-smoke.cjs
// Needs Quickshell, the installed Omarchy shell, and a desktop session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const net = require('node:net');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const test = require('node:test');

const repo = path.resolve(__dirname, '..');
const shellRoot = process.env.OMARCHY_SHELL_ROOT || '/usr/share/omarchy/shell';

test('two real QML views share one helper pipeline and release it independently', async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cheatsheet-shell-'));
  const sockets = new Set();
  let subscriptions = 0;
  const server = net.createServer(socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
    socket.on('data', data => {
      if (data.toString().includes('events.subscribe')) subscriptions++;
    });
  });
  let child;
  try {
    const socketPath = path.join(tmp, 'events.sock');
    server.listen(socketPath);
    await once(server, 'listening');
    const config = path.join(tmp, 'custom config');
    const helperDir = path.join(config, 'omarchy/plugins/ntw.cheatsheet');
    fs.mkdirSync(helperDir, { recursive: true });
    const fixture = { layers: [{ app: { key: 'app:test', name: 'Test', kind: 'app' }, status: 'ready',
      sections: [{ title: 'Test actions', shortcuts: [{ keys: 'Ctrl + PageDown', action: 'Next page' }] }] }],
      hyprland: [{ shortcuts: [{ keys: 'SUPER + K', action: 'Cheat sheet' }] }] };
    fs.writeFileSync(path.join(tmp, 'response.json'), JSON.stringify(fixture));
    fs.writeFileSync(path.join(helperDir, 'shortcuts.py'), '#!/bin/sh\nprintf "%s\\n" "$*" >> "$CHEATSHEET_TEST_CALLS"\ncat "$CHEATSHEET_TEST_RESPONSE"\n', { mode: 0o755 });
    fs.symlinkSync(repo, path.join(tmp, 'Plugin'));
    fs.symlinkSync(path.join(shellRoot, 'Commons'), path.join(tmp, 'Commons'));
    fs.symlinkSync(path.join(shellRoot, 'Ui'), path.join(tmp, 'Ui'));
    fs.writeFileSync(path.join(tmp, 'shell.qml'), `
import Quickshell
import QtQuick
import qs.Commons
import "Plugin/ui" as Ui
import "Plugin/service" as Service
ShellRoot {
  id: root
  property int phase: 0
  property int attempts: 0
  Ui.CheatSheet { id: first; width: 260; height: 900; foreground: "white"; accent: "cyan" }
  Ui.CheatSheet { id: second; width: 900; height: 220; horizontal: true; foreground: "white"; accent: "cyan" }
  function check(value, message) {
    if (!value) { console.error("SMOKE_FAILED: " + message); Qt.exit(1); }
  }
  Timer {
    // Allow Quickshell to enumerate the compositor's initial active window.
    interval: 300
    running: true
    onTriggered: {
      first.active = true;
      second.active = true;
    }
  }
  Timer {
    interval: 50
    repeat: true
    running: true
    onTriggered: {
      var service = Service.ShortcutService;
      if (++root.attempts > 100) { root.check(false, "timed out in phase " + root.phase); return; }
      if (root.phase === 0 && !service.loading && first.sections.length === 1 && second.sections.length === 1) {
        root.check(service.clients.length === 2, "both views registered");
        root.check(first.rows.length === 2 && second.rows.length === 2, "shared section projection");
        root.check(first.rows[1].keys === "Ctrl + PageDown", "fixture reached the views");
        first.setTab(1);
        root.check(first.tab === 1 && second.tab === 0, "tab selection remains local");
        first.toggleAllChords();
        first.toggleGrouping();
        root.check(first.allChords && !second.allChords, "chord choice remains local");
        root.check(first.ungroupedOptions && !second.ungroupedOptions, "grouping remains local");
        first.active = false;
        root.check(service.active && service.clients.length === 1, "closing one view preserves the service");
        var old = service.snapshot;
        service.contextChanged();
        service.receiveCurrent("null");
        root.check(service.snapshot === old, "late helper response rejected");
        root.phase = 1;
      } else if (root.phase === 1 && service.snapshotIsCurrent() && !service.loading) {
        // Tab memory is per window and shared, so a refresh restores the tab
        // the first view chose for this window.
        root.check(second.tab === 1, "remembered tab is shared between views");
        second.setTab(0);
        root.check(second.sections.length === 1, "remaining view refreshed");
        service.receiveCurrent("null");
        root.check(second.status === "failed" && second.errorText.length > 0, "null helper output shows an error");
        second.setTab(1);
        second.active = false;
        root.check(!service.active && service.clients.length === 0, "last close releases service");
        first.active = true;
        root.phase = 2;
      } else if (root.phase === 2 && service.snapshotIsCurrent() && !service.loading && first.layers.length === 1 && first.layers[0].status === "ready") {
        root.check(!second.active, "closed view stays inactive");
        root.check(first.tab === 1, "reopen restores the remembered desktop tab");
        first.active = false;
        console.log("CHEATSHEET_SMOKE_OK");
        Qt.quit();
      }
    }
  }
}
`);
    child = spawn('qs', ['-p', path.join(tmp, 'shell.qml'), '--no-color'], {
      env: { ...process.env, XDG_CONFIG_HOME: config, HERDR_SOCKET_PATH: socketPath,
        CHEATSHEET_HELPER: path.join(helperDir, 'shortcuts.py'),
        CHEATSHEET_TEST_CALLS: path.join(tmp, 'calls'), CHEATSHEET_TEST_RESPONSE: path.join(tmp, 'response.json') },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let output = '';
    child.stdout.on('data', data => { output += data; });
    child.stderr.on('data', data => { output += data; });
    const timeout = setTimeout(() => child.kill(), 10000);
    let code;
    try { [code] = await once(child, 'exit'); } finally { clearTimeout(timeout); }
    assert.equal(code, 0, output);
    assert.match(output, /CHEATSHEET_SMOKE_OK/, output);
    assert.doesNotMatch(output, /SMOKE_FAILED|TypeError|ReferenceError|Unable to assign|Binding loop|Failed to load configuration/, output);
    assert.deepEqual(fs.readFileSync(path.join(tmp, 'calls'), 'utf8').trim().split('\n'), ['current', 'current', 'current'], output);
    assert.equal(subscriptions, 2, 'one subscription per active interval, shared by both views');
  } finally {
    if (child && child.exitCode === null) child.kill();
    for (const socket of sockets) socket.destroy();
    await new Promise(resolve => server.close(resolve));
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('live desktop shell toggleSearch stays open after focus settles and closes cleanly', async () => {
  const { execFileSync } = require('node:child_process');
  function shellCall(method) {
    return execFileSync('omarchy-shell', ['shell', 'call', 'ntw.cheatsheet', method, '{}'], {
      encoding: 'utf8',
      timeout: 5000,
    }).trim();
  }
  const before = JSON.parse(shellCall('status'));
  try {
    shellCall('toggleSearch');
    await new Promise(resolve => setTimeout(resolve, 350));
    const during = JSON.parse(shellCall('status'));
    assert.equal(during.opened, true, 'toggleSearch opens the cheatsheet');
    assert.equal(during.searching, true, 'search must stay open after compositor focus settles');
    assert.equal(during.keyboardFocus, 'exclusive', 'search holds keyboard focus');

    shellCall('closeSearch');
    await new Promise(resolve => setTimeout(resolve, 100));
    const afterClose = JSON.parse(shellCall('status'));
    assert.equal(afterClose.searching, false, 'closeSearch ends search');
    assert.equal(afterClose.keyboardFocus, 'none', 'closeSearch releases keyboard focus');
  } finally {
    if (!before.opened) {
      try { shellCall('close'); } catch { /* ignore */ }
    }
  }
});
