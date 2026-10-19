const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

function extract(file, name, parameter) {
  const qml = fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
  const definition = qml.match(new RegExp(`  function ${name}\\(${parameter}\\) \\{[\\s\\S]*?\\n  \\}`));
  assert.ok(definition);
  return new Function(`${definition[0]}; return ${name};`)();
}
const compact = extract('CheatSheet.qml', 'compactKeys', 'value');
const tokenize = extract('KeyCombo.qml', 'keyTokens', 'value');

test('Insert, Delete and all installed Page Up/Down spellings are compact', () => {
  assert.equal(compact('Insert / Delete'), 'Ins / Del');
  for (const value of ['Page Up', 'PAGE_UP', 'PageUp', 'PgUp', 'Prior'])
    assert.equal(compact(value), 'Pg↑');
  for (const value of ['Page Down', 'PAGE_DOWN', 'PageDown', 'PgDown', 'Next'])
    assert.equal(compact(value), 'Pg↓');
});

test('a modifier and its key get separate caps; Pg arrow stays one key', () => {
  const parts = tokenize(compact('Ctrl + Page Up')).filter(p => !p.gap);
  assert.deepEqual(parts.map(p => p.label), ['⌃', 'Pg↑']);
  assert.ok(parts.every(p => !p.separator));
});

test('alternative separator stays outside caps without losing literal slash keys', () => {
  const parts = tokenize('/ / ?');
  assert.equal(parts[0].separator, false);
  assert.equal(parts[2].separator, true);
  assert.equal(tokenize(compact('Ctrl + /')).at(-1).separator, false);
});

test('sequential keys remain separate and then is a separator', () => {
  assert.deepEqual(tokenize('g b').filter(p => !p.gap).map(p => p.label), ['g', 'b']);
  assert.equal(tokenize('Space then c').find(p => p.label === 'then').separator, true);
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

test('literal plus remains a keycap in a chord and alternative list', () => {
  const parts = tokenize(compact('Ctrl + plus / minus'));
  const plus = parts.find(p => p.label === '+');
  assert.ok(plus);
  assert.equal(plus.separator, false);
});
