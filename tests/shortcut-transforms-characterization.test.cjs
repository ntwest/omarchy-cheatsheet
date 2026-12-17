const assert = require('node:assert/strict');
const test = require('node:test');
const { combineRelatedShortcuts } = require('../lib/ShortcutTransforms.js');

test('push-to-talk preserves an existing Hold prefix and keeps a stop on a different key', () => {
  const stop = { keys: 'CTRL + Space', action: 'Stop dictation (push-to-talk)' };
  const start = { keys: 'Hold ALT + Alt_R', action: 'Start dictation (push-to-talk)' };
  assert.deepEqual(combineRelatedShortcuts([stop, start], false), [
    stop,
    { keys: 'Hold ALT + Alt_R', action: 'Dictation (push-to-talk)' },
  ]);
});
