// Packs the page, the customers and the lettering into one file: node crystal/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const here = (p) => new URL(p, import.meta.url), text = (p) => readFileSync(here(p), 'utf8').replaceAll('\r\n', '\n');
const font = (n) => readFileSync(here(`fonts/${n}.woff2`)).toString('base64');

export function page() {
  const d = JSON.parse(text('data.json')), n = (x) => Math.round(x).toLocaleString('en-CA'), at = d.calls.indexOf(500);
  const put = {
    TITLE: font('title'), TEXT: font('text400'), BOLD: font('text700'), CODE: (text('list.js') + text('page/page.js')).replaceAll('export ', ''), DATA: JSON.stringify(d),
    CUSTOMERS: n(d.customers), LATE: n(d.late), PRACTICE: n(d.practice), BALL: n(d.race.ball[at]), LIST: n(d.race.list[at]), NOW: n(d.race.now[at]), BILL: n(d.race.bill[at]), RANDOM: n((500 * d.late) / d.customers),
  };
  return text('page/source.html').replace(/@@([A-Z]+)@@/g, (_, k) => { if (!(k in put)) throw new Error(k); return put[k]; });
}

if (process.argv[1]?.endsWith('build.mjs')) writeFileSync(here('index.html'), page());
