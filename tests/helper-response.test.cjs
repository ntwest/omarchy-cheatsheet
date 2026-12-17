const assert = require('node:assert/strict');
const test = require('node:test');
const { parse, layers } = require('../lib/HelperResponse.js');
test('invalid helper JSON values become a failure object', () => {
  for (const raw of ['', '  ', 'null', 'false', '42', '"value"', '[]', '{']) {
    const result = parse(raw);
    assert.ok(result && !Array.isArray(result), raw);
    assert.equal(result.status, 'failed', raw);
    assert.ok(result.error, raw);
  }
});

test('malformed nested helper data becomes a failure before rendering', () => {
  for (const data of [
    { layers: [null] }, { layers: 'wrong' }, { hyprland: [null] },
    { layers: [{ app: 'wrong', sections: [] }] },
    { layers: [{ sections: [null] }] },
    { layers: [{ sections: [{ shortcuts: [null] }] }] },
    { hyprland: [{ shortcuts: {} }] },
  ]) {
    assert.equal(parse(JSON.stringify(data)).status, 'failed', JSON.stringify(data));
  }
});

test('ordinary helper objects retain their data', () => {
  assert.deepEqual(parse('{"layers":[],"hyprland":[]}'), { layers: [], hyprland: [] });
});

test('layers preserves docsUrl and defaults missing docsUrl to empty string', () => {
  const result = layers({
    layers: [
      { app: { key: 'tui:btop', name: 'btop' }, source: 'bundled', docsUrl: 'https://github.com/aristocratos/btop', sections: [] },
      { app: { key: 'app:demo', name: 'Demo' }, source: 'bundled', sections: [] },
    ],
  });
  assert.equal(result.length, 2);
  assert.equal(result[0].docsUrl, 'https://github.com/aristocratos/btop');
  assert.equal(result[1].docsUrl, '');
});
