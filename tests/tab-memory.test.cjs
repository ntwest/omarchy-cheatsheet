const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definitions = [...qml.matchAll(/^  function \w+\([^)]*\) \{[\s\S]*?^  \}/gm)].map(match => match[0]).join('\n');
const layer = key => ({ app: { key, name: key }, status: 'ready', sections: [{ title: 'Keys', shortcuts: [] }] });
const chain = ['tui:codex', 'tui:herdr', 'app:foot'];
const windowA = { title: 'first terminal' };
const windowB = { title: 'second terminal' };

function panel(memory) {
  const memoryPath = path.join(__dirname, '..', 'TabMemory.js');
  const TabMemory = memory || vm.createContext({});
  if (!memory && fs.existsSync(memoryPath)) vm.runInContext(fs.readFileSync(memoryPath, 'utf8').replace(/^\.pragma library\s*/, ''), TabMemory);
  const state = vm.createContext({
    TabMemory,
    active: true,
    tab: 0, layers: [], hyprSections: [], helper: 'helper.py',
    displayedWindow: null, displayedPaneId: '',
    contextGeneration: 0, requestGeneration: 0, requestWindow: windowA,
    pendingCurrent: '', loading: false, refreshQueued: false,
    ToplevelManager: { activeToplevel: windowA, toplevels: { values: [windowA, windowB] } },
    pollTimer: { start() {}, stop() {} },
    focusDebounce: { restart() {} },
    list: { contentY: 100 }, horizontalList: { contentY: 100 },
    currentProc: { running: false }, paneProc: { running: false },
  });
  state.root = state;
  Object.defineProperty(state, 'tabs', { get: () => [...state.layers.map(row => row.app.key), 'Desktop'] });
  vm.runInContext(definitions, state);
  const handler = qml.match(/id: currentProc[\s\S]*?onStreamFinished: root\.(\w+)\(text\)/)[1];
  state.deliver = raw => state[handler](raw);
  const eventHandler = qml.match(/id: herdrEvents[\s\S]*?onRead: function \(line\) \{([\s\S]*?)\n      \}\n    \}/)[1];
  vm.runInContext(`function receiveEvent(line) { ${eventHandler} }`, state);
  state.rebuild = () => {};
  state.apply = (window, paneId = '', keys = chain) => {
    state.ToplevelManager.activeToplevel = window;
    state.applyCurrent(JSON.stringify({ layers: keys.map(layer), hyprland: [], window: { class: 'foot', title: window?.title || '' } }), window, paneId);
  };
  return state;
}

test('two windows showing the same apps remember independent tab choices', () => {
  const state = panel();
  state.apply(windowA);
  state.setTab(1);
  state.apply(windowB);
  assert.equal(state.tab, 0, 'a new window starts on the default tab');
  state.setTab(3);
  state.apply(windowA);
  assert.equal(state.tab, 1);
  state.apply(windowB);
  assert.equal(state.tab, 3);
});

test('herdr panes in the same terminal remember independent choices', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.apply(windowA, 'pane-B');
  assert.equal(state.tab, 0);
  state.setTab(3);
  state.apply(windowA, 'pane-A');
  assert.equal(state.tab, 1);
  state.apply(windowA, 'pane-B');
  assert.equal(state.tab, 3);
});

test('tab identity survives layer reordering, disappearing, and returning', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.apply(windowA, 'pane-A', ['tui:herdr', 'app:foot']);
  assert.equal(state.tab, 0, 'Herdr moved to the first tab');
  state.apply(windowA, 'pane-A', ['app:foot']);
  assert.equal(state.tab, 0, 'missing choice falls back normally');
  state.apply(windowA, 'pane-A');
  assert.equal(state.tab, 1, 'temporary fallback did not overwrite the choice');
});

test('Desktop stays selected when the number of app layers changes', () => {
  const state = panel();
  state.apply(windowA);
  state.setTab(3);
  state.apply(windowA, '', ['app:foot']);
  assert.equal(state.tab, 1);
});

test('window title changes do not reset an explicit choice', () => {
  const state = panel();
  const window = { title: 'old title' };
  state.ToplevelManager.toplevels.values.push(window);
  state.apply(window);
  state.setTab(2);
  window.title = 'new title';
  state.apply(window);
  assert.equal(state.tab, 2);
});

test('an unknown herdr pane cannot inherit or overwrite another pane choice', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.apply(null);
  state.setTab(3);
  state.apply(windowA, 'pane-A');
  assert.equal(state.tab, 1);
});

test('refresh captures the selected window before starting the helper', () => {
  const state = panel();
  state.ToplevelManager.activeToplevel = windowB;
  state.contextGeneration = 7;
  state.refresh();
  assert.equal(state.requestWindow, windowB);
  assert.equal(state.requestGeneration, 7);
});

test('a pane query in progress queues refresh instead of overlapping it', () => {
  const state = panel();
  state.paneProc.running = true;
  state.refresh();
  assert.equal(state.currentProc.running, false);
  assert.equal(state.refreshQueued, true);
});

test('helper output after a focus change cannot replace the displayed selection', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.ToplevelManager.activeToplevel = windowB;
  state.contextGeneration++;
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  assert.equal(state.tab, 1);
  assert.equal(state.displayedWindow, windowA);
  assert.equal(state.refreshQueued, true);
});

test('herdr helper output waits for the focused pane identity before changing tabs', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  assert.equal(state.paneProc.running, true);
  assert.equal(state.tab, 1);
});

function receivePane(state, paneId) {
  const handler = qml.match(/id: paneProc[\s\S]*?onStreamFinished: root\.(\w+)\(text\)/)[1];
  state[handler](JSON.stringify({ result: { snapshot: { focused_pane_id: paneId } } }));
}

test('the full helper and snapshot pipeline restores each focused pane', () => {
  const state = panel();
  const raw = JSON.stringify({ layers: chain.map(layer) });
  function refreshPane(id) {
    state.contextGeneration++;
    state.refresh();
    state.currentProc.running = false;
    state.deliver(raw);
    receivePane(state, id);
    state.paneProc.running = false;
    state.finishRefresh();
  }
  refreshPane('pane-A');
  state.setTab(1);
  refreshPane('pane-B');
  assert.equal(state.tab, 0);
  state.setTab(3);
  refreshPane('pane-A');
  assert.equal(state.tab, 1);
  refreshPane('pane-B');
  assert.equal(state.tab, 3);
});

test('late pane output cannot apply after a pane or window focus event', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  state.contextGeneration++;
  receivePane(state, 'pane-B');
  assert.equal(state.displayedPaneId, 'pane-A');
  assert.equal(state.tab, 1);
  assert.equal(state.refreshQueued, true);
});

test('failed pane lookup shows shortcuts without remembering an ambiguous pane', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  receivePane(state, null);
  assert.equal(state.displayedWindow, null);
  state.setTab(3);
  state.apply(windowA, 'pane-A');
  assert.equal(state.tab, 1);
});

test('ordinary windows use their identity without a herdr query', () => {
  const state = panel();
  state.deliver(JSON.stringify({ layers: [layer('app:brave')] }));
  assert.equal(state.paneProc.running, false);
  assert.equal(state.displayedWindow, windowA);
  assert.equal(state.displayedPaneId, '');
});

test('closed panel discards a late helper result without scheduling another request', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.active = false;
  state.deliver(JSON.stringify({ layers: [layer('app:brave')] }));
  assert.equal(state.tab, 1);
  assert.equal(state.refreshQueued, false);
});

test('docked and embedded renderers can share the same session memory', () => {
  const docked = panel();
  const embedded = panel(docked.TabMemory);
  docked.apply(windowA, 'pane-A');
  docked.setTab(1);
  embedded.apply(windowA, 'pane-A');
  assert.equal(embedded.tab, 1);
  embedded.setTab(3);
  docked.apply(windowA, 'pane-A');
  assert.equal(docked.tab, 3);
});

test('background agent activity cannot continually invalidate the active pane lookup', () => {
  const state = panel();
  state.refresh();
  state.receiveEvent(JSON.stringify({ event: 'pane.agent_detected', data: { pane_id: 'background-pane' } }));
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  assert.equal(state.paneProc.running, true);
});

test('herdr focus events invalidate an in-flight request even within one window', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.refresh();
  state.receiveEvent(JSON.stringify({ event: 'pane.focused', data: { pane_id: 'pane-B' } }));
  state.deliver(JSON.stringify({ layers: chain.map(layer) }));
  assert.equal(state.displayedPaneId, 'pane-A');
  assert.equal(state.tab, 1);
  assert.equal(state.refreshQueued, true);
});

test('tab clicks while pane focus refreshes do not overwrite the previous pane', () => {
  const state = panel();
  state.apply(windowA, 'pane-A');
  state.setTab(1);
  state.contextGeneration++;
  state.setTab(3);
  state.apply(windowA, 'pane-A');
  assert.equal(state.tab, 1);
});

test('tab clicks after window focus changes do not overwrite the previous window', () => {
  const state = panel();
  state.apply(windowA);
  state.setTab(1);
  state.ToplevelManager.activeToplevel = windowB;
  state.setTab(3);
  state.apply(windowA);
  assert.equal(state.tab, 1);
});
