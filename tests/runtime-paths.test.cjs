const assert = require('node:assert/strict');
const test = require('node:test');
const Paths = require('../lib/RuntimePaths.js');
const helper = (env, pluginUrl) => Paths.helper(env.HOME, env.XDG_CONFIG_HOME, pluginUrl, env.CHEATSHEET_HELPER);

test('runtime resolves helper relative to plugin directory even when XDG_CONFIG_HOME differs', () => {
  assert.equal(
    helper(
      { HOME: '/home/test', XDG_CONFIG_HOME: '/tmp/other-xdg' },
      'file:///home/test/.config/omarchy/plugins/ntw.cheatsheet/shortcuts.py'
    ),
    '/home/test/.config/omarchy/plugins/ntw.cheatsheet/shortcuts.py'
  );
  assert.equal(
    helper(
      { HOME: '/home/test', XDG_CONFIG_HOME: '/tmp/other-xdg' },
      'file:///tmp/my%20plugin/shortcuts.py'
    ),
    '/tmp/my plugin/shortcuts.py'
  );
});

test('CHEATSHEET_HELPER override takes precedence over pluginUrl and XDG_CONFIG_HOME', () => {
  assert.equal(
    helper(
      { HOME: '/home/test', XDG_CONFIG_HOME: '/tmp/custom', CHEATSHEET_HELPER: '/tmp/test/shortcuts.py' },
      'file:///home/test/.config/omarchy/plugins/ntw.cheatsheet/shortcuts.py'
    ),
    '/tmp/test/shortcuts.py'
  );
});

test('runtime falls back to custom XDG_CONFIG_HOME when pluginUrl is absent', () => {
  assert.equal(helper({ HOME: '/home/test', XDG_CONFIG_HOME: '/tmp/custom config' }),
    '/tmp/custom config/omarchy/plugins/ntw.cheatsheet/helper/shortcuts.py');
});

test('runtime defaults to the home config directory when pluginUrl is absent', () => {
  assert.equal(helper({ HOME: '/home/test' }),
    '/home/test/.config/omarchy/plugins/ntw.cheatsheet/helper/shortcuts.py');
});
