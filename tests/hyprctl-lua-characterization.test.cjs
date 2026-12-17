const assert = require('node:assert/strict');
const test = require('node:test');
const { labelsForCodes } = require('../lib/HyprctlLua.js');

test('labels include base and shifted punctuation plus the function keys', () => {
  assert.deepEqual(labelsForCodes([10, 62, 24, 67, 76, 95, 96, 97], 'unknown'), {
    '1': true, '!': true, '⇧': true, 'R⇧': true, Q: true,
    F1: true, F10: true, F11: true, F12: true,
  });
});
