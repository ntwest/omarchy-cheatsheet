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
  assert.equal(parts.find(p => p.label === "|").separator, true);
  assert.equal(tokenize(compact('Ctrl + /')).at(-1).separator, false);
});

test('sequential keys remain separate and prefix release uses an unboxed comma', () => {
  assert.deepEqual(tokenize('g b').filter(p => !p.gap).map(p => p.label), ['g', 'b']);
  assert.ok(tokenize('Space then c').some(p => p.label === ',' && p.separator));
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

test('choice keys use unboxed vertical lines and a gap after modifiers', () => {
  const parts = tokenize(compact('Ctrl + Alt + (T/R/W)')).filter(p => !p.gap);
  assert.deepEqual(parts.map(p => p.label), ['⌃', '⌥', 'T', '|', 'R', '|', 'W']);
  assert.deepEqual(parts.filter(p => p.separator).map(p => p.label), ['|', '|']);
  assert.equal(tokenize('{')[0].separator, false);
  assert.equal(tokenize('}')[0].separator, false);
});

test('grouped page keys each stay in a single keycap', () => {
  const parts = tokenize(compact('Ctrl + Alt + (PageUp/PageDown)')).filter(p => !p.gap);
  assert.deepEqual(parts.filter(p => !p.separator).map(p => p.label), ['⌃', '⌥', 'Pg↑', 'Pg↓']);
});

test('literal parentheses remain keycaps', () => {
  assert.equal(tokenize('(')[0].separator, false);
  assert.equal(tokenize(')')[0].separator, false);
});

test('legacy alternatives also use tight vertical lines and a modifier gap', () => {
  const parts = tokenize(compact('Ctrl + Alt + [ / ]'));
  assert.deepEqual(parts.filter(p => !p.gap).map(p => p.label), ['⌃', '⌥', '[', '|', ']']);
  assert.ok(parts.some(p => p.gap && p.label === ' '));
  const line = parts.findIndex(p => p.label === '|');
  assert.equal(parts[line - 1].gap, false);
  assert.equal(parts[line + 1].gap, false);
  assert.equal(tokenize(compact('Ctrl + /')).at(-1).separator, false);
});

test('prefix release comma remains distinct from a literal comma key', () => {
  const parts = tokenize(compact('Ctrl + Space then ,')).filter(p => !p.gap);
  assert.deepEqual(parts.map(p => [p.label, p.separator]), [
    ['⌃', false], ['Space', false], [',', true], [',', false],
  ]);
  assert.equal(tokenize(compact('Alt + ,')).at(-1).separator, false);
});

test('prefix release comma attaches to its chord and keeps a gap before the next key', () => {
  const parts = tokenize('Space then Q');
  const comma = parts.findIndex(p => p.label === ',' && p.separator);
  assert.equal(parts[comma - 1].gap, false);
  assert.equal(parts[comma + 1].gap, true);
});
