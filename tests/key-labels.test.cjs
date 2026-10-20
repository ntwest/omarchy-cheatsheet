const assert = require('node:assert/strict');
const test = require('node:test');
const { compactKeys: compact } = require('../ShortcutTransforms.js');

test('Insert, Delete and all installed Page Up/Down spellings are compact', () => {
  assert.equal(compact('Insert / Delete'), 'Ins / Del');
  for (const value of ['Page Up', 'PAGE_UP', 'PageUp', 'PgUp', 'Prior'])
    assert.equal(compact(value), 'Pg↑');
  for (const value of ['Page Down', 'PAGE_DOWN', 'PageDown', 'PgDown', 'Next'])
    assert.equal(compact(value), 'Pg↓');
});

test('punctuation key names become their literal symbols', () => {
  for (const [name, symbol] of Object.entries({
    COMMA: ',', PERIOD: '.', BRACKETLEFT: '[', BRACKETRIGHT: ']',
    PARENLEFT: '(', PARENRIGHT: ')', BRACELEFT: '{', BRACERIGHT: '}',
    SEMICOLON: ';', COLON: ':', SLASH: '/', BACKSLASH: '\\',
    MINUS: '-', EQUAL: '=', PLUS: '+',
  })) assert.equal(compact(name), symbol);
  assert.equal(compact('Super + COMMA'), '❖\u202f,');
});
