const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const { parseGaps, parseBorder } = require('../WindowChrome.js');

test('gaps follow every side hyprctl reports', () => {
  assert.deepEqual(parseGaps('{"css":"10 20 30 40"}'), {
    top: 10, right: 20, bottom: 30, left: 40
  });
  assert.deepEqual(parseGaps('{"int":10}'), {
    top: 10, right: 10, bottom: 10, left: 10
  });
});

test('the gaps toggle clears every side', () => {
  assert.deepEqual(parseGaps('{"css":"0 0 0 0","set":true}'), {
    top: 0, right: 0, bottom: 0, left: 0
  });
});

test('a missing hyprctl answer keeps the previous chrome', () => {
  assert.equal(parseGaps(''), null);
  assert.equal(parseGaps('not json'), null);
  assert.equal(parseGaps('{"css":""}'), null);
  assert.equal(parseBorder(''), null);
  assert.equal(parseBorder('{"set":false}'), null);
});

test('the border line uses Hyprland border_size, including zero', () => {
  assert.equal(parseBorder('{"option":"general:border_size","int":2,"set":true}'), 2);
  assert.equal(parseBorder('{"option":"general:border_size","int":0,"set":true}'), 0);
});

test('the card does not force the border line to stay visible', () => {
  const panel = fs.readFileSync(path.join(__dirname, '..', 'Panel.qml'), 'utf8');
  assert.match(panel, /WindowChrome\.parseBorder/);
  assert.match(panel, /Border\.withWidth\([\s\S]*root\.windowBorder\)/);
  assert.doesNotMatch(panel, /Math\.max\(1,\s*Commons\.Style\.space\(2\)\)/);
});
