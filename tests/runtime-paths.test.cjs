const assert = require('node:assert/strict');
const test = require('node:test');
const Paths = require('../RuntimePaths.js');
const helper = env => Paths.helper(env.HOME, env.XDG_CONFIG_HOME);

test('runtime uses the same custom configuration root as the installer', () => {
  assert.equal(helper({ HOME: '/home/test', XDG_CONFIG_HOME: '/tmp/custom config' }),
    '/tmp/custom config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py');
});

test('runtime defaults to the home config directory', () => {
  assert.equal(helper({ HOME: '/home/test' }),
    '/home/test/.config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py');
});
