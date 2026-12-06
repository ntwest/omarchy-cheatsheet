const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const net = require('node:net');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const test = require('node:test');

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
  try {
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
    child = spawn('qs', ['-p', tmp, '--no-color'], { env: {
      ...process.env, XDG_CONFIG_HOME: config, HERDR_SOCKET_PATH: socketPath,
      CHEATSHEET_HELPER: helper,
      PATH: path.join(tmp, 'bin') + ':' + process.env.PATH,
      CHEATSHEET_TEST_PLAN: path.join(tmp, 'plan.json'), CHEATSHEET_TEST_CALLS: path.join(tmp, 'calls.jsonl'),
      CHEATSHEET_TEST_FIXTURE: path.join(__dirname, 'runtime/fixture.cjs'),
      CHEATSHEET_TEST_HELPER: helper, CHEATSHEET_TEST_NOT_EXECUTABLE: path.join(tmp, 'not-executable'),
      CHEATSHEET_TEST_PLUGIN_ROOT: path.join(tmp, 'Plugin'),
    }, stdio: ['ignore', 'pipe', 'pipe'] });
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
    console.log(`Runtime QML checks passed: ${result[1]}`);
  } finally {
    if (child && child.exitCode === null) child.kill();
    for (const socket of sockets) socket.destroy();
    await new Promise(resolve => server.close(resolve));
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
