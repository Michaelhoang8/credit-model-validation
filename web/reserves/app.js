const $ = (id) => document.getElementById(id);
const data = await (await fetch("data.json")).json();
const FIRST = 1998;
const calm = matchMedia("(prefers-reduced-motion: reduce)");

// Money arrives in thousands of dollars.
const money = (k) => {
  if (!Math.round(k)) return "$0";
  const a = Math.abs(k);
  const [n, unit] = a >= 1e6 ? [a / 1e6, " billion"] : a >= 1e3 ? [a / 1e3, " million"] : [a, ",000"];
  return `$${unit === ",000" ? Math.round(n) : n.toFixed(n < 100 ? 1 : 0).replace(/\.0$/, "")}${unit}`;
};
const pct = (x, d = 0) => `${(x * 100).toFixed(d)}%`;
const LONG = { Grp: "Group", Ins: "Insurance", Mut: "Mutual", Mtl: "Mutual", Cas: "Casualty", Ind: "Indemnity", Natl: "National", Nat: "National", Exch: "Exchange", Asn: "Association", Assoc: "Association", Amer: "America", Aff: "Affiliates", Rein: "Reinsurance", Recip: "Reciprocal", Rcp: "Reciprocal", Prop: "Property", Med: "Medical", Bu: "Bureau", Cos: "Companies", Cnty: "County", Tenn: "Tennessee", Ia: "Iowa", Of: "of", Rrg: "RRG", Usa: "USA", THE: "The" };
const tidy = (s) => s.replace(/[A-Za-z]+/g, (w) => LONG[w] ?? w);

const books = data.insurers.map((b, id) => {
  const guess = {};
  let n = 0;
  for (let i = 0; i < 10; i++) for (let j = 0; j < 10; j++) if (i + j > 9) guess[i * 10 + j] = b.guess[n++];
  return { ...b, id, guess, label: tidy(b.name) };
});
let book = books.find((b) => b.name.startsWith("Protective") && b.line === "othliab") ?? books[0];
let line = book.line;
let year = 0;
let timer;

// The building: one floor per accident year, oldest at street level.
const cells = [];
for (let i = 9; i >= 0; i--) {
  const tag = document.createElement("span");
  tag.className = "floor";
  tag.textContent = FIRST + i;
  $("facade").append(tag);
  for (let j = 0; j < 10; j++) {
    const cell = document.createElement("div");
    cell.className = "window";
    $("facade").append(cell);
    cells[i * 10 + j] = cell;
  }
}

function drawBuilding() {
  const top = Math.max(...book.seen, ...Object.values(book.guess));
  const [div, unit] = top >= 1e6 ? [1e6, "billions"] : [1e3, "millions"];
  const digits = top / div >= 100 ? 0 : 1;
  cells.forEach((cell, at) => {
    const i = Math.floor(at / 10), j = at % 10, late = i + j - 9;
    const open = late <= year, value = open ? book.seen[at] : book.guess[at];
    let state = "known";
    if (late > 0) {
      const off = book.seen[at] - book.guess[at];
      state = !open ? "guess" : Math.abs(off) <= 0.02 * Math.abs(book.guess[at]) ? "known" : off > 0 ? "high" : "low";
    }
    cell.className = `window ${state}${late > 0 && late === year ? " fresh" : ""}`;
    cell.textContent = (value / div).toFixed(digits);
    cell.title = `Accidents in ${FIRST + i}, after ${j + 1} year${j ? "s" : ""}: ${money(value)}${open ? "" : " (our guess)"}`;
  });
  $("name").textContent = book.label;
  $("line").textContent = `${data.lines[book.line]}. Running cost of claims, in $ ${unit}.`;
  $("facade").setAttribute("aria-label", `${book.label}: claims for accidents in 1998 to 2007, known up to the end of ${2007 + year}`);
}

function drawBars() {
  const { held, estimate, range, needed, paid } = book;
  const max = Math.max(held, estimate + range, needed, ...paid) * 1.04;
  const w = (v) => `${Math.max(0, Math.min(100, (v / max) * 100))}%`;
  const done = year === 9;
  const real = done ? needed : paid[year];
  const row = (cls, name, value, body) =>
    `<div class="bar ${cls}"><div class="bar-top"><span>${name}</span><strong>${value}</strong></div><div class="track">${body}</div></div>`;
  $("bars").innerHTML =
    row("held", "The insurer set aside", money(held), `<i style="width:${w(held)}"></i>`) +
    row("ours", "Our guess", money(estimate),
      `<i style="width:${w(estimate)}"></i><u style="left:${w(estimate - range)};width:calc(${w(estimate + range)} - ${w(estimate - range)})"></u>`) +
    row("real", done ? "Really needed" : year ? `Paid out by the end of ${2007 + year}` : "Paid out so far", money(real),
      `<i style="width:${w(paid[year])}"></i>${done && needed > paid[9] ? `<b style="left:${w(paid[9])};width:calc(${w(needed)} - ${w(paid[9])})"></b>` : ""}`);
}

function sentence() {
  const { held, estimate, range, needed, paid } = book;
  const off = (guess) => {
    const d = guess - needed;
    return Math.abs(d) < 0.03 * Math.abs(needed) ? "almost exactly right" : `${money(d)} too ${d > 0 ? "high" : "low"}`;
  };
  if (!year)
    return `Would ${money(held)} be enough? With 80% confidence we'd have said it needed between ${money(Math.max(0, estimate - range))} and ${money(estimate + range)}.`;
  if (year < 9) {
    const share = paid[year] / held;
    return share > 1
      ? `It has already paid more than it set aside, and the bills are still coming.`
      : `${pct(share)} of the money it set aside is gone.`;
  }
  const inside = Math.abs(needed - estimate) <= range;
  const own = off(held);
  return `<b>${needed > held * 1.03 ? `It ran ${money(needed - held)} short.` : needed < held * 0.97 ? `It had ${money(held - needed)} more than it needed.` : "The insurer called it almost perfectly."}</b> Our guess was ${off(estimate)}, ${inside ? "inside" : "outside"} the range we gave.${own === "almost exactly right" ? "" : Math.abs(estimate - needed) < Math.abs(held - needed) ? " Ours was closer." : " The insurer was closer."}`;
}

function draw() {
  $("year").value = year;
  $("year").style.setProperty("--at", `${(year / 9) * 100}%`);
  $("when").textContent = 2007 + year;
  $("year").setAttribute("aria-valuetext", `End of ${2007 + year}`);
  drawBuilding();
  drawBars();
  $("verdict").innerHTML = sentence();
}

function stop() {
  clearInterval(timer);
  timer = undefined;
  $("play").textContent = year === 9 ? "Start again" : "Let the years pass";
}
$("play").onclick = () => {
  if (timer) return stop();
  if (year === 9) { year = 0; draw(); return stop(); }
  if (calm.matches) { year = 9; draw(); return stop(); }
  $("play").textContent = "Pause";
  const step = () => { year++; draw(); if (year === 9) stop(); };
  timer = setInterval(step, 900);
  step();
};
$("year").oninput = (e) => { year = +e.target.value; draw(); stop(); };

function pick(next) {
  book = next;
  if (line !== book.line) { line = book.line; drawLines(); }
  year = 0;
  stop();
  draw();
  drawSkyline();
}

function drawLines() {
  $("lines").innerHTML = "";
  for (const [key, name] of Object.entries(data.lines)) {
    const b = document.createElement("button");
    b.textContent = name;
    b.setAttribute("aria-pressed", key === line);
    b.onclick = () => pick(books.find((x) => x.line === key && x.name === book.name) ?? books.filter((x) => x.line === key).sort((a, c) => c.needed - a.needed)[0]);
    $("lines").append(b);
  }
  $("names").innerHTML = books.filter((b) => b.line === line).map((b) => `<option value="${b.label.replace(/"/g, "&quot;")}">`).join("");
}
$("find").onchange = (e) => {
  const q = e.target.value.trim().toLowerCase();
  const hit = q && (books.find((b) => b.line === line && b.label.toLowerCase() === q) ?? books.find((b) => b.label.toLowerCase().includes(q)));
  if (hit) { pick(hit); e.target.value = ""; }
  else if (q) $("hover").textContent = `No insurer called "${e.target.value}" here.`;
};

const about = (b) => `${b.label}: set aside ${money(b.held)}, really needed ${money(b.needed)}.`;
function drawSkyline() {
  const here = books.filter((b) => b.line === line);
  const wide = Math.max(14, Math.min(46, 1180 / here.length)), H = 190;
  const lo = Math.log(700), hi = Math.log(Math.max(...here.map((b) => b.held)));
  const svg = $("skyline");
  svg.setAttribute("viewBox", `0 0 ${here.length * wide} ${H}`);
  svg.style.width = `${here.length * wide}px`;
  svg.innerHTML = here.map((b, n) => {
    const h = 24 + ((Math.log(Math.max(b.held, 800)) - lo) / (hi - lo)) * 146, x = n * wide + 1.5, w = wide - 3;
    // Lit panes: how much of its reserve had been paid after three years.
    const rows = Math.floor((h - 12) / 9), lit = Math.round(rows * Math.min(1, b.paid[3] / Math.max(b.held, 1)));
    let panes = "";
    for (let r = 0; r < rows; r++) panes += `<rect x="${x + w * 0.22}" y="${H - 8 - r * 9}" width="${w * 0.56}" height="4" class="${r < lit ? "lit" : "dark"}"/>`;
    const mood = b.needed > b.held * 1.03 ? "short" : b.needed < b.held * 0.97 ? "spare" : "even";
    return `<g class="tower ${mood}" data-id="${b.id}" role="button" tabindex="${b === book ? 0 : -1}" aria-label="${about(b).replace(/"/g, "")}" aria-pressed="${b === book}"><rect class="hit" x="${n * wide}" y="0" width="${wide}" height="${H}"/><rect class="body" x="${x}" y="${H - h}" width="${w}" height="${h}"/><rect class="roof" x="${x}" y="${H - h - 5}" width="${w}" height="5"/>${panes}</g>`;
  }).join("");
  $("hover").textContent = about(book);
}
const tower = (e) => e.target.closest?.(".tower");
$("skyline").addEventListener("pointerover", (e) => tower(e) && ($("hover").textContent = about(books[tower(e).dataset.id])));
$("skyline").addEventListener("pointerleave", () => ($("hover").textContent = about(book)));
$("skyline").addEventListener("click", (e) => tower(e) && pick(books[tower(e).dataset.id]));
$("skyline").addEventListener("keydown", (e) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  if (!step) return;
  e.preventDefault();
  const here = books.filter((b) => b.line === line);
  pick(here[(here.indexOf(book) + step + here.length) % here.length]);
  $("skyline").querySelector('[tabindex="0"]').focus();
});

const t = data.test;
$("lead").innerHTML = `Yes. For <b>${pct(t.model_closer_share)}</b> of ${t.insurers} insurers, our guess landed closer to the real cost than what the insurer itself set aside. Insurers were the better judge for workers' compensation.`;
const most = Math.max(...Object.values(t.by_line).flatMap((v) => [v.booked_miss, v.model_miss]));
$("by-line").innerHTML =
  `<div class="legend"><span class="i"></span>Insurer <span class="o"></span>Our guess</div>` +
  Object.entries(t.by_line).map(([k, v]) =>
    `<div class="pair"><span>${data.lines[k]} <small>${v.insurers} insurers</small></span><div><i style="width:${(v.booked_miss / most) * 84}%"></i><em>${pct(v.booked_miss, 1)}</em></div><div><b style="width:${(v.model_miss / most) * 84}%"></b><em>${pct(v.model_miss, 1)}</em></div></div>`).join("");
$("coverage").innerHTML =
  `<div class="cover"><span>Textbook range</span><div class="dots">${dots(t.textbook_coverage)}</div><strong>${pct(t.textbook_coverage)}</strong></div>
   <div class="cover good"><span>Our range</span><div class="dots">${dots(t.range_coverage)}</div><strong>${pct(t.range_coverage)}</strong></div>
   <p>Each square is one in fifty insurers. A promise of 80% should fill up to the outlined one.</p>`;
function dots(share) {
  return Array.from({ length: 50 }, (_, n) => `<i class="${n < Math.round(share * 50) ? "in" : ""}${n === 39 ? " mark" : ""}"></i>`).join("");
}

drawLines();
drawSkyline();
draw();
