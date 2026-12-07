// Key order inside chords and grouped choices follows rules, not source order.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {
  groupDesktopBindings, buildSections, compactKeys, canonicalModifiers,
  oppositePairReversed, combineRelatedShortcuts,
} = require('../lib/ShortcutTransforms.js');
const { displaySections } = require('../lib/DisplayLabels.js');

const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
const row = (action, keys) => ({ action, keys });
const modes = [false, true].flatMap(allChords => [false, true].map(ungrouped => ({ allChords, ungrouped })));
const rank = { '❖': 0, '⌃': 1, '⌥': 2, '⇧': 3 };

// Every shortcut source the panel can show: the desktop fixture and each app file.
function sources() {
  const list = [{ name: 'desktop fixture', sections: groupDesktopBindings(fixture), appKey: '' }];
  for (const dir of [path.join(__dirname, '..', 'library')]) {
    for (const file of fs.readdirSync(dir).filter(name => name.endsWith('.json'))) {
      const data = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
      list.push({ name: file, sections: data.sections || [], appKey: data.key || '' });
    }
  }
  return list;
}

// "❖ ⌥ (⇧ ⇥/⇥)" gives the full chords "❖⌥⇧⇥" and "❖⌥⇥". Sequences are skipped.
function displayedChords(keys) {
  const chords = [];
  for (const alternative of compactKeys(keys).split(/[ \t]+\/[ \t]+/)) {
    if (/\bthen\b|\bprefix\b|,\s+\S/i.test(alternative))
      continue;
    const flat = alternative.replace(/[ \s]/g, '');
    const group = flat.match(/^([^()]*)\(([^()]*)\)$/);
    if (group)
      for (const choice of group[2].split('/')) chords.push(group[1] + choice);
    else
      chords.push(flat);
  }
  return chords;
}

function groupedParts(keys) {
  const match = keys.match(/^(.*?)\(([^()]*)\)$/);
  return match ? match[2].split('/') : [];
}

test('every displayed chord lists its modifiers as ❖ ⌃ ⌥ ⇧', () => {
  for (const source of sources()) for (const mode of modes) {
    for (const section of buildSections(source.sections, { ...mode, hideXf86Keys: true, appKey: source.appKey })) {
      for (const shortcut of section.shortcuts) for (const chord of displayedChords(shortcut.keys)) {
        const mods = chord.match(/^[❖⌃⌥⇧]*/)[0].split('');
        const sorted = [...mods].sort((a, b) => rank[a] - rank[b]);
        assert.deepEqual(mods, sorted, `${source.name} ${JSON.stringify(mode)}: ${shortcut.action} ${chord}`);
      }
    }
  }
});

test('every grouped pair of opposite keys reads back, previous, or decrease first', () => {
  for (const source of sources()) for (const mode of modes) {
    for (const section of buildSections(source.sections, { ...mode, hideXf86Keys: true, appKey: source.appKey })) {
      for (const shortcut of section.shortcuts) {
        const parts = groupedParts(shortcut.keys);
        assert.equal(oppositePairReversed(parts), false, `${source.name}: ${shortcut.action} ${shortcut.keys}`);
      }
    }
  }
});

// Bindings for one action keep their relative order: the first listed is the
// default, and Most Common Chord relies on that. Everything else is shuffled.
test('key order does not depend on the order the source lists bindings in', () => {
  const flat = fixture.flatMap(section => section.shortcuts);
  const keepActionOrder = shuffled => {
    const queues = {};
    for (const shortcut of flat) (queues[shortcut.action] = queues[shortcut.action] || []).push(shortcut);
    return shuffled.map(shortcut => queues[shortcut.action].shift());
  };
  const render = shortcuts => {
    const keysByAction = {};
    for (const section of buildSections(groupDesktopBindings([{ shortcuts }]), { hideXf86Keys: true }))
      for (const shortcut of section.shortcuts) keysByAction[shortcut.action] = shortcut.keys;
    return keysByAction;
  };
  const expected = render(flat);
  for (let seed = 1; seed <= 5; seed++) {
    // A small deterministic shuffle, so a failure can be replayed.
    let state = seed;
    const random = () => (state = (state * 16807) % 2147483647) / 2147483647;
    const shuffled = keepActionOrder(flat.map(shortcut => [random(), shortcut]).sort((a, b) => a[0] - b[0]).map(pair => pair[1]));
    assert.deepEqual(render(shuffled), expected, `seed ${seed}`);
  }
});

test('modifiers are put in order, but each step of a sequence stays as written', () => {
  assert.equal(canonicalModifiers('Shift + Ctrl + Super + X'), 'Super + Ctrl + Shift + X');
  assert.equal(canonicalModifiers('Alt + Ctrl + Delete'), 'Ctrl + Alt + Delete');
  assert.equal(canonicalModifiers('Shift + Ctrl + Space then Alt + Ctrl + X'), 'Shift + Ctrl + Space then Alt + Ctrl + X');
  assert.equal(canonicalModifiers('F5'), 'F5');
});

test('a pair listed forward first is reversed, and its label follows the keys', () => {
  const input = [row('Zoom out', 'SUPER + CTRL + EQUAL'), row('Zoom in', 'SUPER + CTRL + MINUS')];
  assert.deepEqual(combineRelatedShortcuts(input, false), [row('Zoom in / out', 'SUPER + CTRL + (MINUS/EQUAL)')]);
  const dismiss = [row('Dismiss last notification', 'SUPER + COMMA'), row('Dismiss all notifications', 'SUPER + SHIFT + COMMA')];
  assert.equal(combineRelatedShortcuts(dismiss, false)[0].action, 'Dismiss last / all notifications');
  const tabs = [row('Next tab', 'Ctrl + Alt + Shift + Tab'), row('Previous tab', 'Ctrl + Alt + Tab')];
  assert.deepEqual(combineRelatedShortcuts(tabs, false), [row('Next / previous tab', 'Ctrl + Alt + (Shift + Tab/Tab)')]);
  assert.equal(oppositePairReversed(['EQUAL', 'MINUS']), true);
  assert.equal(oppositePairReversed(['Page_Down', 'Page_Up']), true);
  assert.equal(oppositePairReversed(['TAB', 'SHIFT + TAB']), true);
  assert.equal(oppositePairReversed(['C', 'X']), false);
  assert.equal(oppositePairReversed(['ALT + Home', 'Home']), false);
});

test('moves to a workspace are window controls in their own subgroup', () => {
  const [window] = displaySections(buildSections(groupDesktopBindings(fixture), { hideXf86Keys: true })
    .filter(section => section.title === 'Window controls'));
  const lines = window.shortcuts.map(shortcut => shortcut.subheader ? '# ' + shortcut.title
    : shortcut.action + ' ' + compactKeys(shortcut.keys).replace(/\s/g, ''));
  assert.deepEqual(lines.slice(-3), ['# Move to Workspace', 'Follow: 1–9, 0 (10) ❖⇧(1–9/0)', 'Stay: 1–9, 0 (10) ❖⌥⇧(1–9/0)']);
  const workspaces = buildSections(groupDesktopBindings(fixture), {}).find(section => section.title === 'Desktop workspaces');
  assert.equal(workspaces.shortcuts.some(shortcut => /^Move window/.test(shortcut.action)), false);
});

test('width and height are subgroups with their pixel steps', () => {
  const [size] = displaySections(buildSections(groupDesktopBindings(fixture), { hideXf86Keys: true })
    .filter(section => section.title === 'Window size'));
  const lines = size.shortcuts.map(shortcut => shortcut.subheader ? '# ' + shortcut.title
    : shortcut.action + ' ' + compactKeys(shortcut.keys).replace(/ /g, ''));
  const width = lines.indexOf('# Adjust Width');
  const height = lines.indexOf('# Adjust Height');
  assert.ok(width >= 0 && height > width, lines.join('\n'));
  assert.deepEqual(lines.slice(width, width + 5), ['# Adjust Width', '± 100 px ❖(-/=)', '± 25 px ❖⌥(-/=)', '± 300 px ❖⌃(-/=)', 'Save / restore ❖(⌥Home/Home)']);
  assert.deepEqual(lines.slice(height, height + 4), ['# Adjust Height', '± 100 px ❖⇧(-/=)', '± 25 px ❖⌥⇧(-/=)', '± 300 px ❖⌃⇧(-/=)']);
});
