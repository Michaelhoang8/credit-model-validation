// The checklist: add up points for each answer, call the highest scores first.
export const SIZES = [3, 3, 3, 2, 2];

/** points has one number for every answer except the safest one in each question. */
export function score(answers, points) { let at = 0, s = 0; answers.forEach((g, q) => { if (g) s += points[at + g - 1]; at += SIZES[q] - 1; }); return s; }

/** Groups customers by score. rows are [answer, answer, answer, answer, answer, how many, how many didn't pay]. */
export function byScore(rows, points) {
  const out = new Map(); for (const r of rows) { const s = score(r.slice(0, 5), points), g = out.get(s) ?? [0, 0]; g[0] += r[5]; g[1] += r[6]; out.set(s, g); }
  return [...out].sort((a, b) => b[0] - a[0]).map(([s, [people, late]]) => ({ score: s, people, late }));
}

/** How many you'd reach who weren't going to pay. When a whole group ties, you reach an even share of it. */
export function reached(groups, calls) { let left = calls, found = 0; for (const g of groups) { const take = Math.min(left, g.people); found += (g.late / g.people) * take; left -= take; if (!left) break; } return found; }

export const sort = (now, before, paid, bill, limit) => [now >= 2 ? 2 : now === 1 ? 1 : 0, before >= 3 ? 2 : before ? 1 : 0, paid === 0 ? 2 : paid <= 1000 ? 1 : 0, limit <= 80000 ? 1 : 0, bill > 100000 ? 1 : 0];
export const ANSWERS = [['Is a payment late right now?', ['one month late', 'two months or more']], ['Late in the five months before?', ['once or twice', 'three times or more']], ['How much did they pay last month?', ['$1,000 or less', 'nothing']], ['How high is their limit?', ['$80,000 or less']], ['How big is the bill?', ['over $100,000']]];
export const csv = (points, groups) => { let at = 0; return ['question,answer,points', ...ANSWERS.flatMap(([q, a]) => a.map((t) => `"${q}","${t}",${points[at++]}`)), '', 'total points,practice customers,did not pay,out of 100', ...groups.map((g) => `${g.score},${g.people},${g.late},${Math.round((g.late / g.people) * 100)}`)].join('\r\n'); };
