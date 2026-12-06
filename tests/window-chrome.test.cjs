const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {
  parseGaps,
  parseBorder,
  parsePayload,
  effectiveMaxWidth,
  effectiveMaxHeight,
  resolveWidth,
  resolveHeight,
  stepWidth,
  stepHeight,
  parseStep,
  parsePrefs,
  serializePrefs,
} = require('../WindowChrome.js');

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

test('default width follows widthFraction clamped to readable defaults', () => {
  assert.equal(resolveWidth(1920, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 }), 210);
  assert.equal(resolveWidth(2560, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 }), 256);
  assert.equal(resolveWidth(5120, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 }), 420);
});

test('explicit width override allows widening up to maxWidth and screen cap', () => {
  assert.equal(resolveWidth(1920, { fraction: 0.10, override: 330, min: 210, max: 640, defaultMax: 420 }), 330);
  assert.equal(resolveWidth(1920, { fraction: 0.10, override: 900, min: 210, max: 640, defaultMax: 420 }), 640);
  assert.equal(resolveWidth(1920, { fraction: 0.10, override: 120, min: 210, max: 640, defaultMax: 420 }), 210);
  // Narrow screen caps max width to 45% of screen width.
  assert.equal(effectiveMaxWidth(1200, 210, 640), 540);
  assert.equal(resolveWidth(1200, { fraction: 0.10, override: 640, min: 210, max: 640, defaultMax: 420 }), 540);
  // Booleans are rejected rather than coerced to 1.
  assert.equal(resolveWidth(2560, { fraction: 0.10, override: true, min: 210, max: 640, defaultMax: 420 }), 256);
});

test('stepWidth widens and narrows smoothly without overshooting bounds', () => {
  let width = resolveWidth(1920, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 });
  assert.equal(width, 210);
  width = stepWidth(width, 40, 210, 640, 1920);
  assert.equal(width, 250);
  width = stepWidth(width, -40, 210, 640, 1920);
  assert.equal(width, 210);
  // Narrowing at the floor stays at minWidth so the next widen moves immediately.
  width = stepWidth(width, -40, 210, 640, 1920);
  assert.equal(width, 210);
  width = stepWidth(width, 40, 210, 640, 1920);
  assert.equal(width, 250);
  // Widening past the ceiling clamps to maxWidth.
  width = stepWidth(620, 40, 210, 640, 1920);
  assert.equal(width, 640);
});

test('parsePayload and parseStep handle missing or invalid payloads safely', () => {
  assert.deepEqual(parsePayload(''), {});
  assert.deepEqual(parsePayload('not json'), {});
  assert.deepEqual(parsePayload('[1,2]'), {});
  assert.deepEqual(parsePayload('{"step":60}'), { step: 60 });
  assert.equal(parseStep({}, 40), 40);
  assert.equal(parseStep({ step: 64.4 }, 40), 64);
  assert.equal(parseStep({ step: -10 }, 40), 40);
  assert.equal(parseStep({ step: 'bad' }, 40), 40);
  assert.equal(parseStep({ step: true }, 40), 40);
});

test('Panel.qml exposes widen, narrow, adjustSize, adjustWidth, persists prefs, and reports width/height in status', () => {
  const panel = fs.readFileSync(path.join(__dirname, '..', 'Panel.qml'), 'utf8');
  assert.match(panel, /function widen\(/);
  assert.match(panel, /function narrow\(/);
  assert.match(panel, /function adjustSize\(/);
  assert.match(panel, /function adjustWidth\(/);
  assert.match(panel, /cheatsheet-prefs\.json/);
  assert.match(panel, /widthOverride:\s*root\.widthOverride\s*>\s*0\s*\?\s*root\.widthOverride\s*:\s*null/);
  assert.match(panel, /heightOverride:\s*root\.heightOverride\s*>\s*0\s*\?\s*root\.heightOverride\s*:\s*null/);
});

test('horizontal height follows heightFraction by default and steps within bounds', () => {
  assert.equal(resolveHeight(1080, { fraction: 0.25, override: 0, min: 180, max: 640, defaultMin: 220 }), 270);
  assert.equal(resolveHeight(720, { fraction: 0.25, override: 0, min: 180, max: 640, defaultMin: 220 }), 220);
  assert.equal(resolveHeight(1080, { fraction: 0.25, override: 190, min: 180, max: 640, defaultMin: 220 }), 190);
  assert.equal(resolveHeight(1080, { fraction: 0.25, override: 100, min: 180, max: 640, defaultMin: 220 }), 180);
  // Booleans are rejected rather than coerced to 1.
  assert.equal(resolveHeight(1080, { fraction: 0.25, override: true, min: 180, max: 640, defaultMin: 220 }), 270);
  // 1080 * 0.50 = 540 cap.
  assert.equal(effectiveMaxHeight(1080, 180, 640), 540);
  assert.equal(resolveHeight(1080, { fraction: 0.25, override: 640, min: 180, max: 640, defaultMin: 220 }), 540);
  // 1440 * 0.50 = 720, so hard maxHeight 640 applies.
  assert.equal(effectiveMaxHeight(1440, 180, 640), 640);
  let height = resolveHeight(1080, { fraction: 0.25, override: 0, min: 180, max: 640, defaultMin: 220 });
  height = stepHeight(height, 40, 180, 640, 1080);
  assert.equal(height, 310);
  height = stepHeight(height, -200, 180, 640, 1080);
  assert.equal(height, 180);
  height = stepHeight(height, 40, 180, 640, 1080);
  assert.equal(height, 220);
  height = stepHeight(520, 40, 180, 640, 1080);
  assert.equal(height, 540);
});

test('parsePrefs and serializePrefs keep separate L/R, T/B, keepSelectedTab, and hideXf86Keys preferences safely', () => {
  assert.deepEqual(parsePrefs(''), { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false });
  assert.deepEqual(parsePrefs('not json'), { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false });
  assert.deepEqual(parsePrefs('{"railWidth":330}'), { railWidth: 330, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false });
  assert.deepEqual(parsePrefs('{"horizontalHeight":350,"keepSelectedTab":false,"hideXf86Keys":true}'),
    { railWidth: 0, horizontalHeight: 350, keepSelectedTab: false, hideXf86Keys: true });
  assert.deepEqual(parsePrefs('{"railWidth":true,"horizontalHeight":false,"keepSelectedTab":"no","hideXf86Keys":"yes"}'),
    { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false });
  const saved = serializePrefs(330, 350, false, true);
  assert.deepEqual(parsePrefs(saved), { railWidth: 330, horizontalHeight: 350, keepSelectedTab: false, hideXf86Keys: true });
  const partial = serializePrefs(330, 0);
  assert.deepEqual(JSON.parse(partial), { railWidth: 330, horizontalHeight: null });
  assert.deepEqual(parsePrefs(partial), { railWidth: 330, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false });
});

test('CheatSheet.qml shows resize hints for both vertical and horizontal edges', () => {
  const sheet = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
  assert.match(sheet, /horizontal \? "Taller Cheatsheet" : "Widen Cheatsheet"/);
  assert.match(sheet, /horizontal \? "Shorter Cheatsheet" : "Narrow Cheatsheet"/);
});
