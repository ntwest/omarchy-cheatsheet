const assert = require('node:assert/strict');
const test = require('node:test');

const ManualLinks = require('../lib/ManualLinks.js');
const { displaySections } = require('../lib/DisplayLabels.js');
const { groupDesktopBindings, buildSections, flattenSections } = require('../lib/ShortcutTransforms.js');
const { splitColumns } = require('../lib/ColumnPages.js');

test('every manual page uses the verified omarchy.org/manual/ base URL', () => {
  for (const [key, page] of Object.entries(ManualLinks.PAGES)) {
    assert.ok(page.slug.endsWith('/'), `${key} slug ends with /`);
    assert.ok(page.topic.length > 0, `${key} has a non-empty topic`);
    const link = ManualLinks.manualLinkForSection('Focus');
    assert.ok(link.url.startsWith(ManualLinks.BASE_URL));
  }
});

test('Omarchy actions resolve to the most specific manual page', () => {
  const cases = [
    ['Window groups', 'Toggle window grouping', 'https://omarchy.org/manual/navigation/'],
    ['Desktop workspaces', 'Switch to workspace 1', 'https://omarchy.org/manual/navigation/'],
    ['Notifications and reminders', 'Set reminder', 'https://omarchy.org/manual/reminders/'],
    ['Notifications and reminders', 'Dismiss last notification', 'https://omarchy.org/manual/notices/'],
    ['Bar, menus and look', 'Theme menu', 'https://omarchy.org/manual/themes/'],
    ['Bar, menus and look', 'Background switcher', 'https://omarchy.org/manual/backgrounds/'],
    ['Bar, menus and look', 'Toggle top bar', 'https://omarchy.org/manual/the-top-bar/'],
    ['Bar, menus and look', 'Toggle window gaps', 'https://omarchy.org/manual/toggles-idle-screensaver/'],
    ['Clipboard and capture', 'Screenshot', 'https://omarchy.org/manual/screenshots-recording/'],
    ['Clipboard and capture', 'Clipboard manager', 'https://omarchy.org/manual/unified-clipboard-history/'],
    ['Clipboard and capture', 'Extract text (OCR) from screenshot', 'https://omarchy.org/manual/text-extraction-dictation/'],
    ['Dictation', 'Dictation (push-to-talk)', 'https://omarchy.org/manual/text-extraction-dictation/'],
    ['Apps and shortcut help', 'Terminal', 'https://omarchy.org/manual/terminal/'],
    ['Apps and shortcut help', 'Editor', 'https://omarchy.org/manual/neovim/'],
    ['Apps and shortcut help', 'Browser', 'https://omarchy.org/manual/browsers/'],
    ['Apps and shortcut help', 'Agent', 'https://omarchy.org/manual/ai/'],
    ['Monitors and zoom', 'Brightness up', 'https://omarchy.org/manual/monitors/'],
    ['Monitors and system', 'Bluetooth', 'https://omarchy.org/manual/networking/'],
    ['Monitors and system', 'Lock system', 'https://omarchy.org/manual/system-sleep/'],
    ['Monitors and system', 'Toggle touchpad', 'https://omarchy.org/manual/keyboard-mouse-trackpad/'],
    ['Shortcut help', 'Keybindings', 'https://omarchy.org/manual/hotkeys/'],
  ];
  for (const [section, action, expectedUrl] of cases) {
    const link = ManualLinks.manualLinkFor(section, action);
    assert.ok(link, `expected manual link for ${section} / ${action}`);
    assert.equal(link.url, expectedUrl, `${section} / ${action}`);
  }
});

test('non-Omarchy sections and custom actions return null', () => {
  assert.equal(ManualLinks.manualLinkForSection('Global Controls'), null);
  assert.equal(ManualLinks.manualLinkFor('Other desktop actions', 'My custom script'), null);
});

test('displaySections, flattenSections, and splitColumns preserve manualUrl for Omarchy sections only', () => {
  const grouped = groupDesktopBindings([{
    shortcuts: [
      { keys: 'SUPER + G', action: 'Toggle window grouping' },
      { keys: 'SUPER + CTRL + T', action: 'Theme menu' },
    ],
  }]);
  const withLinks = displaySections(buildSections(grouped, {}), ManualLinks);
  const flat = flattenSections(withLinks);
  const cols = splitColumns(withLinks, 10);

  const themeRow = flat.find(r => !r.header && r.action === 'Theme menu');
  assert.equal(themeRow.manualUrl, 'https://omarchy.org/manual/themes/');
  assert.equal(themeRow.manualTopic, 'Themes');

  const groupHeader = flat.find(r => r.header && r.title === 'Groups');
  assert.equal(groupHeader.manualUrl, 'https://omarchy.org/manual/navigation/');

  const colThemeRow = cols.flatMap(c => c.entries).find(e => !e.header && e.action === 'Theme menu');
  assert.equal(colThemeRow.manualUrl, 'https://omarchy.org/manual/themes/');

  // App-specific tabs pass null and receive no manual URLs.
  const withoutLinks = displaySections([{ title: 'Editing', shortcuts: [{ keys: 'Ctrl + S', action: 'Save' }] }], null);
  assert.equal(withoutLinks[0].manualUrl, undefined);
  assert.equal(withoutLinks[0].shortcuts[0].manualUrl, undefined);
});
