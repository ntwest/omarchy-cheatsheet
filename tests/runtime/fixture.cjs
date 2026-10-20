#!/usr/bin/env node
const fs = require('node:fs');
const stage = process.argv[2];
const plan = JSON.parse(fs.readFileSync(process.env.CHEATSHEET_TEST_PLAN, 'utf8'));
const response = plan[stage] || {};
fs.appendFileSync(process.env.CHEATSHEET_TEST_CALLS, JSON.stringify({ stage }) + '\n');
setTimeout(() => {
  if (response.stderr) process.stderr.write(response.stderr);
  if (response.output) process.stdout.write(response.output);
  process.exitCode = response.exitCode || 0;
}, response.delayMs || 0);
