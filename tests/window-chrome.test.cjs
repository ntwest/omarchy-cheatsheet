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
  nextScreenName,
  layoutAppTabs,
  layoutTabBar,
  balancedFlowWidth,
} = require('../lib/WindowChrome.js');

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
  assert.equal(resolveWidth(1440, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 240);
  assert.equal(resolveWidth(1920, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 250);
  assert.equal(resolveWidth(2560, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 333);
  assert.equal(resolveWidth(5120, { fraction: 0.13, override: 0, min: 210, defaultMin: 240, max: 640, defaultMax: 420 }), 420);
  assert.equal(resolveWidth(1920, { fraction: 0.10, override: 0, min: 210, max: 640, defaultMax: 420 }), 210);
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
  assert.match(panel, /function cycleMonitor\(/);
  assert.match(panel, /function toggleFollowFocusedMonitor\(/);
  assert.match(panel, /cheatsheet-prefs\.json/);
  assert.match(panel, /widthOverride:\s*root\.widthOverride\s*>\s*0\s*\?\s*root\.widthOverride\s*:\s*null/);
  assert.match(panel, /heightOverride:\s*root\.heightOverride\s*>\s*0\s*\?\s*root\.heightOverride\s*:\s*null/);
  // Never combine HyprlandFocusGrab with WlrKeyboardFocus.Exclusive: Hyprland
  // immediately clears the grab on Exclusive layer surfaces, closing search.
  assert.doesNotMatch(panel, /HyprlandFocusGrab\s*\{/);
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

test('parsePrefs and serializePrefs keep separate L/R, T/B, keepSelectedTab, hideXf86Keys, transparent, keyHoverTooltips, edge, monitor, and followFocusedMonitor preferences safely', () => {
  assert.deepEqual(parsePrefs(''), { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false, transparent: false, keyHoverTooltips: false, edge: '', monitor: '', followFocusedMonitor: false });
  assert.deepEqual(parsePrefs('not json'), { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false, transparent: false, keyHoverTooltips: false, edge: '', monitor: '', followFocusedMonitor: false });
  assert.deepEqual(parsePrefs('{"railWidth":330}'), { railWidth: 330, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false, transparent: false, keyHoverTooltips: false, edge: '', monitor: '', followFocusedMonitor: false });
  assert.deepEqual(parsePrefs('{"horizontalHeight":350,"keepSelectedTab":false,"hideXf86Keys":true,"transparent":true,"keyHoverTooltips":true,"edge":"left","monitor":"DP-2","followFocusedMonitor":true}'),
    { railWidth: 0, horizontalHeight: 350, keepSelectedTab: false, hideXf86Keys: true, transparent: true, keyHoverTooltips: true, edge: 'left', monitor: 'DP-2', followFocusedMonitor: true });
  assert.deepEqual(parsePrefs('{"railWidth":true,"horizontalHeight":false,"keepSelectedTab":"no","hideXf86Keys":"yes","transparent":"yes","keyHoverTooltips":"yes","edge":"center","monitor":42,"followFocusedMonitor":"yes"}'),
    { railWidth: 0, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false, transparent: false, keyHoverTooltips: false, edge: '', monitor: '', followFocusedMonitor: false });
  const saved = serializePrefs(330, 350, false, true, true, 'top', true, 'HDMI-A-1', true);
  assert.deepEqual(parsePrefs(saved), { railWidth: 330, horizontalHeight: 350, keepSelectedTab: false, hideXf86Keys: true, transparent: true, keyHoverTooltips: true, edge: 'top', monitor: 'HDMI-A-1', followFocusedMonitor: true });
  const partial = serializePrefs(330, 0);
  assert.deepEqual(JSON.parse(partial), { railWidth: 330, horizontalHeight: null });
  assert.deepEqual(parsePrefs(partial), { railWidth: 330, horizontalHeight: 0, keepSelectedTab: true, hideXf86Keys: false, transparent: false, keyHoverTooltips: false, edge: '', monitor: '', followFocusedMonitor: false });
});

test('nextScreenName cycles connected monitors cleanly and handles edge cases', () => {
  assert.equal(nextScreenName([], ''), '');
  assert.equal(nextScreenName(['DP-1'], 'DP-1'), 'DP-1');
  assert.equal(nextScreenName(['DP-1', 'HDMI-A-1'], ''), 'DP-1');
  assert.equal(nextScreenName(['DP-1', 'HDMI-A-1'], 'DP-1'), 'HDMI-A-1');
  assert.equal(nextScreenName(['DP-1', 'HDMI-A-1'], 'HDMI-A-1'), 'DP-1');
  assert.equal(nextScreenName(['DP-1', 'HDMI-A-1', 'DP-2'], 'HDMI-A-1'), 'DP-2');
  assert.equal(nextScreenName(['DP-1', 'HDMI-A-1'], 'MISSING'), 'DP-1');
});

test('CheatSheet.qml shows resize hints for both vertical and horizontal edges', () => {
  const sheet = fs.readFileSync(path.join(__dirname, '..', 'ui', 'CheatSheet.qml'), 'utf8');
  assert.match(sheet, /horizontal \? "Taller Cheatsheet" : "Wider Cheatsheet"/);
  assert.match(sheet, /horizontal \? "Shorter Cheatsheet" : "Narrower Cheatsheet"/);
});

test('layoutAppTabs lets wider main app tabs expand while keeping short siblings on one row', () => {
  // Antigravity (96px), Herdr (52px), Foot (44px) on a 250px vertical rail:
  // all three fit on one row and expand cleanly to fill 250px without truncating Antigravity.
  const rail = layoutAppTabs([96, 52, 44], 250, 4, 3, true);
  assert.equal(rail.rows, 1);
  assert.equal(rail.firstRowRight, 250);
  assert.ok(rail.placements[0].width >= 96, 'main tab gets at least its full natural width');
  assert.ok(rail.placements[0].width > rail.placements[1].width, 'main tab stays wider than shorter siblings');
  assert.equal(rail.placements[1].x, rail.placements[0].width + 4);
  assert.equal(rail.placements[2].x + rail.placements[2].width, 250);

  // Horizontal mode keeps natural widths compact so app context fits beside them.
  const bar = layoutAppTabs([96, 52, 44], 1200, 4, 3, false);
  assert.equal(bar.rows, 1);
  assert.deepEqual(bar.placements.map(p => p.width), [96, 52, 44]);
  assert.equal(bar.firstRowRight, 96 + 4 + 52 + 4 + 44);

  // Wraps to a second row only when natural widths + gaps exceed available width.
  const narrow = layoutAppTabs([130, 60, 50], 185, 4, 3, true);
  assert.equal(narrow.rows, 2);
  assert.equal(narrow.placements[0].row, 0);
  assert.equal(narrow.placements[0].width, 130);
  assert.equal(narrow.placements[1].row, 1);
  assert.equal(narrow.placements[2].row, 1);
  assert.equal(narrow.placements[2].x + narrow.placements[2].width, 185);
});

test('layoutTabBar flows app and global tabs onto one row when wide enough and stacks when narrow', () => {
  const apps = [110, 54, 46];
  const globals = [68, 62, 48, 62];
  // Horizontal (1200px): all 7 tabs fit on row 0 with compact widths and a divider.
  const landscape = layoutTabBar(apps, globals, 1200, 4, { groupGap: 12, maxAppPerRow: 3, expandToFit: false });
  assert.equal(landscape.singleRow, true);
  assert.equal(landscape.rows, 1);
  assert.equal(landscape.placements.length, 7);
  assert.ok(landscape.placements.every(p => p.row === 0), 'all tabs sit on row 0');
  assert.equal(landscape.placements[3].x, landscape.placements[2].x + landscape.placements[2].width + 12);
  assert.ok(landscape.dividerX > landscape.placements[2].x + landscape.placements[2].width);
  assert.ok(landscape.dividerX < landscape.placements[3].x);
  assert.equal(landscape.firstRowRight, landscape.placements[6].x + landscape.placements[6].width);

  // Wide vertical rail (540px): all 7 tabs fit on row 0 and expand to fill the rail.
  const wideRail = layoutTabBar(apps, globals, 540, 4, { groupGap: 12, maxAppPerRow: 3, expandToFit: true });
  assert.equal(wideRail.singleRow, true);
  assert.equal(wideRail.rows, 1);
  assert.equal(wideRail.firstRowRight, 540);
  assert.equal(wideRail.placements[6].x + wideRail.placements[6].width, 540);

  // Narrow vertical rail (250px): stacks global tabs below app tabs.
  const narrowRail = layoutTabBar(apps, globals, 250, 4, { groupGap: 12, maxAppPerRow: 3, expandToFit: true });
  assert.equal(narrowRail.singleRow, false);
  assert.equal(narrowRail.appRows, 1);
  assert.equal(narrowRail.dividerX, -1);
  assert.ok(narrowRail.placements.slice(0, 3).every(p => p.row === 0));
  assert.ok(narrowRail.placements.slice(3).every(p => p.row >= 1));
});

test('balancedFlowWidth keeps single-line flows compact and folds multi-line flows evenly', () => {
  // Fits on one line: returns exact natural width.
  assert.equal(balancedFlowWidth([100, 100, 100], 500, 10), 320);
  // 10 items of 100px with 10px gap (1090px total) in a 900px container:
  // greedy flow wraps 8 + 2; balanced flow folds evenly to 5 + 5 (540px).
  const widths = Array.from({ length: 10 }, () => 100);
  assert.equal(balancedFlowWidth(widths, 900, 10), 540);
});
