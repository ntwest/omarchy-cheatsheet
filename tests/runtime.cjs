const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const net = require('node:net');
const { spawn, spawnSync } = require('node:child_process');
const { once } = require('node:events');
const test = require('node:test');

async function stopCompositor(compositor) {
  if (!compositor || compositor.exitCode !== null)
    return;
  compositor.kill('SIGTERM');
  const exited = await Promise.race([
    once(compositor, 'exit').then(() => true).catch(() => true),
    new Promise(resolve => setTimeout(() => resolve(false), 1000)),
  ]);
  if (!exited && compositor.exitCode === null) {
    compositor.kill('SIGKILL');
    await Promise.race([
      once(compositor, 'exit').catch(() => {}),
      new Promise(resolve => setTimeout(resolve, 1000)),
    ]);
  }
}

async function startHeadlessWayland(tmp) {
  if (process.env.CHEATSHEET_RUNTIME_USE_LIVE === '1')
    return null;
  if (spawnSync('which', ['sway'], { stdio: 'ignore' }).status !== 0)
    return null;
  const runtimeDir = path.join(tmp, 'xdg-runtime');
  fs.mkdirSync(runtimeDir, { mode: 0o700, recursive: true });
  const swayConf = path.join(tmp, 'sway.conf');
  fs.writeFileSync(swayConf, 'output HEADLESS-1 resolution 1920x1080\n');
  const env = {
    ...process.env,
    XDG_RUNTIME_DIR: runtimeDir,
    WLR_BACKENDS: 'headless',
    WLR_LIBINPUT_NO_DEVICES: '1',
    SWAYSOCK: path.join(runtimeDir, 'sway.sock'),
  };
  delete env.WAYLAND_DISPLAY;
  delete env.DISPLAY;
  delete env.HYPRLAND_INSTANCE_SIGNATURE;
  const compositor = spawn('sway', ['-c', swayConf], { env, stdio: 'ignore' });
  const deadline = Date.now() + 5000;
  while (Date.now() < deadline && compositor.exitCode === null) {
    const entries = fs.readdirSync(runtimeDir);
    const sock = entries.find(name => /^wayland-\d+$/.test(name));
    if (sock)
      return { compositor, runtimeDir, waylandDisplay: sock };
    await new Promise(resolve => setTimeout(resolve, 25));
  }
  await stopCompositor(compositor);
  return null;
}

test('real QML service and view contracts', async () => {
  const repo = path.resolve(__dirname, '..');
  const shell = process.env.OMARCHY_SHELL_ROOT || '/usr/share/omarchy/shell';
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cheatsheet-runtime-'));
  const sockets = new Set();
  const server = net.createServer(socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
  });
  let child;
  let headless = null;
  try {
    headless = await startHeadlessWayland(tmp);
    const socketPath = path.join(tmp, 'events.sock');
    server.listen(socketPath);
    await once(server, 'listening');
    const config = path.join(tmp, 'custom config');
    const helper = path.join(config, 'omarchy/plugins/ntw.cheatsheet/shortcuts.py');
    fs.mkdirSync(path.dirname(helper), { recursive: true });
    fs.mkdirSync(path.join(tmp, 'bin'));
    // Shell wrappers preserve arguments and execute a controlled real child process.
    fs.writeFileSync(helper, '#!/bin/sh\nexec node "$CHEATSHEET_TEST_FIXTURE" "$@"\n', { mode: 0o755 });
    fs.writeFileSync(path.join(tmp, 'bin/herdr'), '#!/bin/sh\nexec node "$CHEATSHEET_TEST_FIXTURE" pane\n', { mode: 0o755 });
    fs.writeFileSync(path.join(tmp, 'not-executable'), 'not an executable\n', { mode: 0o644 });
    fs.writeFileSync(path.join(tmp, 'plan.json'), '{}');
    fs.writeFileSync(path.join(tmp, 'calls.jsonl'), '');
    fs.symlinkSync(repo, path.join(tmp, 'Plugin'));
    for (const name of ['Commons', 'Ui', 'Services']) fs.symlinkSync(path.join(shell, name), path.join(tmp, name));
    fs.copyFileSync(path.join(__dirname, 'runtime/shell.qml'), path.join(tmp, 'shell.qml'));
    const qsEnv = {
      ...process.env, XDG_CONFIG_HOME: config,
      XDG_STATE_HOME: path.join(tmp, 'state'),
      XDG_DATA_HOME: path.join(tmp, 'data'),
      HERDR_SOCKET_PATH: socketPath,
      CHEATSHEET_HELPER: helper,
      PATH: path.join(tmp, 'bin') + ':' + process.env.PATH,
      CHEATSHEET_TEST_PLAN: path.join(tmp, 'plan.json'), CHEATSHEET_TEST_CALLS: path.join(tmp, 'calls.jsonl'),
      CHEATSHEET_TEST_FIXTURE: path.join(__dirname, 'runtime/fixture.cjs'),
      CHEATSHEET_TEST_HELPER: helper, CHEATSHEET_TEST_NOT_EXECUTABLE: path.join(tmp, 'not-executable'),
      CHEATSHEET_TEST_PLUGIN_ROOT: path.join(tmp, 'Plugin'),
    };
    if (headless) {
      qsEnv.XDG_RUNTIME_DIR = headless.runtimeDir;
      qsEnv.WAYLAND_DISPLAY = headless.waylandDisplay;
      delete qsEnv.DISPLAY;
    }
    child = spawn('qs', ['-p', tmp, '--no-color'], { env: qsEnv, stdio: ['ignore', 'pipe', 'pipe'] });
    let output = '';
    child.stdout.on('data', data => { output += data; });
    child.stderr.on('data', data => { output += data; });
    const deadline = setTimeout(() => child.kill(), 60000);
    let code;
    try { [code] = await once(child, 'exit'); } finally { clearTimeout(deadline); }
    assert.equal(code, 0, output);
    assert.match(output, /RUNTIME_TESTS_PASSED/, output);
    const problems = output.split('\n').filter(line => /RUNTIME_FAILURE|TypeError|ReferenceError|Unable to assign|Binding loop|Failed to load configuration/.test(line));
    assert.deepEqual(problems, [], output);
    const result = output.match(/RUNTIME_TESTS_PASSED (\d+)/);
    console.log(`Runtime QML checks passed: ${result[1]}${headless ? ' (headless sway)' : ''}`);
  } finally {
    if (child && child.exitCode === null) child.kill();
    if (headless)
      await stopCompositor(headless.compositor);
    for (const socket of sockets) socket.destroy();
    await new Promise(resolve => server.close(resolve));
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
