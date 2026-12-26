import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { byScore, csv, reached, score, sort } from './list.js';
import { page } from './build.mjs';

const text = (p) => readFileSync(new URL(p, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const data = JSON.parse(text('data.json')), P = [1, 4, 1, 2, 1, 3, 1, 5];

test('points are added up by answer', () => { assert.equal(score([0, 0, 0, 0, 0], P), 0); assert.equal(score([2, 1, 2, 1, 1], P), 4 + 1 + 3 + 1 + 5); assert.equal(score([1, 2, 1, 0, 0], P), 1 + 2 + 1); });

test('ties are shared out evenly', () => { const g = [{ people: 10, late: 6 }, { people: 100, late: 20 }]; assert.equal(reached(g, 5), 3); assert.equal(reached(g, 60), 6 + 10); assert.equal(reached(g, 500), 26); });

test('the customers add up', () => {
  const sum = (rows, k) => rows.reduce((a, r) => a + r[k], 0);
  assert.equal(sum(data.test, 5), data.customers); assert.equal(sum(data.test, 6), data.late); assert.equal(sum(data.train, 5), data.practice);
});

test('the page and the Python program agree on the race', () => {
  const list = byScore(data.test, data.points), now = byScore(data.test, [1, 2, 0, 0, 0, 0, 0, 0]);
  data.calls.forEach((c, i) => { assert.ok(Math.abs(reached(list, c) - data.race.list[i]) < 0.06); assert.ok(Math.abs(reached(now, c) - data.race.now[i]) < 0.06); });
});

test('every card gets the score the checklist gives it', () => { for (const [now, before, paid, bill, limit, s] of data.people) assert.equal(score(sort(now, before, paid, bill, limit), data.points), s); });

test('what the page says is true', () => {
  const at = data.calls.indexOf(500), r = data.race; assert.ok(r.ball[at] - r.list[at] < 10); assert.ok(r.bill[at] < (500 * data.late) / data.customers);
  assert.ok(data.calls.every((c, i) => r.ball[i] >= r.list[i])); assert.ok(r.ball[data.calls.indexOf(1000)] - r.list[data.calls.indexOf(1000)] > 25);
});

test('the download reads well', () => { const lines = csv(data.points, byScore(data.train, data.points)).split('\r\n'); assert.equal(lines[2], '"Is a payment late right now?","two months or more",4'); assert.equal(lines.length, 9 + 2 + byScore(data.train, data.points).length); });

test('the committed page is current', () => assert.equal(text('index.html'), page()));
