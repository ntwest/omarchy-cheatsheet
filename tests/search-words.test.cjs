// The search-words table covers every stock Omarchy binding.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const Search = require('../lib/Search.js');
const { compactKeys } = require('../lib/ShortcutTransforms.js');

const root = path.join(__dirname, '..');
const words = JSON.parse(fs.readFileSync(path.join(root, 'ui', 'SearchWords.json'), 'utf8'));
const stock = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'omarchy-default-bindings.json'), 'utf8')).bindings;
const row = (action, appKey) => ({ tab: 'T', section: 'S', subgroup: '', label: action, action, keys: 'X', appKey: appKey || '' });

test('every stock Omarchy binding has a search-words entry', () => {
  const missing = stock.filter(binding => !Object.prototype.hasOwnProperty.call(words, binding.action + (binding.prefix ? '*' : '')));
  assert.deepEqual(missing.map(binding => binding.action), []);
  for (const [action, list] of Object.entries(words))
    assert.ok(Array.isArray(list) && list.every(word => typeof word === 'string' && word === word.toLowerCase()), action);
});

test('an entry ending in * covers every action that starts with it', () => {
  const found = Search.search('desktop', [row('Switch to workspace 3')], { 'Switch to workspace *': ['go to desktop'] }, compactKeys);
  assert.equal(found.length, 1);
});

test('local words add to the shipped words', () => {
  const merged = Search.mergeWords({ A: ['one'] }, { A: ['two'], B: ['three'] });
  assert.deepEqual(merged, { A: ['one', 'two'], B: ['three'] });
  assert.deepEqual(Search.mergeWords({ A: ['one'] }, null), { A: ['one'] });
});

test('report app actions with no search words', t => {
  const dir = path.join(root, 'library');
  const missing = [];
  for (const file of fs.readdirSync(dir).filter(name => name.endsWith('.json'))) {
    const data = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
    for (const section of data.sections || []) for (const shortcut of section.shortcuts || [])
      if (!words[data.key + '|' + shortcut.action]) missing.push(data.key + '|' + shortcut.action);
  }
  t.diagnostic(`${missing.length} app actions have no search words`);
});

test('"width" finds the whole Adjust Width subgroup through the shipped words', () => {
  const { groupDesktopBindings, buildSections } = require('../lib/ShortcutTransforms.js');
  const { displayAction, displaySections, subgroupFor } = require('../lib/DisplayLabels.js');
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
  const rows = Search.rows(groupDesktopBindings(fixture), 'Desktop', '', displayAction, subgroupFor);
  const built = displaySections(buildSections(Search.search('width', rows, words, compactKeys), { hideXf86Keys: true }));
  const size = built.find(section => section.title === 'Window size');
  assert.ok(size, built.map(section => section.title).join(', '));
  const labels = size.shortcuts.filter(shortcut => shortcut.subgroup === 'Adjust Width' && !shortcut.subheader).map(shortcut => shortcut.action);
  assert.deepEqual(labels.slice().sort(), ['± 100 px', '± 25 px', '± 300 px', 'Save / restore'].sort());
  assert.equal(size.shortcuts.filter(shortcut => shortcut.subheader && shortcut.title === 'Adjust Width').length, 1);
});
