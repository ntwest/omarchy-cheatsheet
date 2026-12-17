const assert = require('node:assert/strict');
const test = require('node:test');
const { layerName } = require('../lib/ShortcutTransforms.js');
const name = cls => entry => layerName(entry, cls);
const foot = {app: {key: 'app:foot', name: 'Foot'}};
test('Herdr profile label follows launcher identity, not the child application', () => {
  assert.equal(name('herdr-foot')(foot), 'Foot-herdr');
  assert.equal(name('foot')(foot), 'Foot');
  assert.equal(name('herdr-foot')({app: {key: 'tui:herdr', name: 'Herdr'}}), 'Herdr');
  assert.equal(name('herdr-foot')(null), 'No window');
});
test('Kitty Herdr launcher gets its own label without renaming plain Kitty', () => {
  const kitty = {app: {key: 'app:kitty', name: 'Kitty'}};
  assert.equal(name('herdr-kitty')(kitty), 'Kitty-herdr');
  assert.equal(name('kitty')(kitty), 'Kitty');
  assert.equal(name('herdr-foot')(kitty), 'Kitty');
});
