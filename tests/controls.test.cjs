const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const panel = fs.readFileSync(path.join(__dirname, '..', 'Panel.qml'), 'utf8');
const definition = panel.match(/  function cycleEdge\(\) \{[\s\S]*?\n  \}/);
assert.ok(definition);
const makeCycle = new Function('root', `${definition[0]}; return cycleEdge;`);

test('docking cycles right, top, bottom, then right without reopening the panel', () => {
  const root = { edge: 'right', opened: true };
  const cycle = makeCycle(root);
  cycle(); assert.equal(root.edge, 'top');
  cycle(); assert.equal(root.edge, 'bottom');
  cycle(); assert.equal(root.edge, 'right');
  assert.equal(root.opened, true);
});
