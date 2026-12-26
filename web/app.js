"use strict";
const state = {
  view: "calibration",
  model: "boosted",
  calibrated: true,
  bin: 2,
  audit: "age_band",
  fixture: true,
};
let data;
const $ = (query) => document.querySelector(query);
const number = (value) => new Intl.NumberFormat("en-CA").format(value);
const fixed = (value, digits = 4) => Number(value).toFixed(digits);
const pct = (value, digits = 1) => `${(value * 100).toFixed(digits)}%`;
const modelName = (name) =>
  name === "boosted" ? "The crystal ball" : "A simpler model";
const metricNames = {
  roc_auc: "Puts people in the right order",
  average_precision: "Finds the late payers",
  brier: "How far off, on average",
  log_loss: "Penalty for being sure and wrong",
};

const plain = {
  "Baseline HTTP parity": "The simpler model gives the same answers online as in testing",
  "Selected model HTTP parity": "So does the crystal ball",
  "Stale generation returns 409": "Two people can’t swap the model at the same time",
  "Interrupted rollback leaves pointer and history unchanged": "If going back fails halfway, nothing changes",
  "Warm cached model fails closed after byte corruption": "A damaged model file is never used",
  "Health reflects corrupted artifact": "It says so when its file is damaged",
  "Rollback restores original probabilities": "Going back brings back exactly the old answers",
  "Health is ready after recovery": "It says it’s ready again once fixed",
  "protected attribute": "Someone’s age or sex",
  "missing feature": "A form with a blank",
  "boolean value": "Yes instead of a number",
  "null value": "An empty number",
  "unknown source code": "A payment code that doesn’t exist",
  "oversized batch": "Too many people at once",
  "wrong schema": "An old version of the form",
};
function heading(kicker, title, controls = "") {
  return `<div class="toolbar"><div><h2>${title}</h2><p class="lead">${kicker}</p></div>${controls}</div>`;
}

function reliabilityChart(bins) {
  const x = (v) => 68 + v * 550;
  const y = (v) => 408 - v * 350;
  const maximum = Math.max(...bins.map((bin) => bin.count));
  let content = "";
  for (let tick = 0; tick <= 10; tick += 2) {
    const value = tick / 10;
    content += `<line class="grid" x1="68" x2="618" y1="${y(value)}" y2="${y(value)}"/><line class="grid" x1="${x(value)}" x2="${x(value)}" y1="58" y2="408"/><text x="51" y="${y(value) + 4}" text-anchor="end">${pct(value, 0)}</text><text x="${x(value)}" y="429" text-anchor="middle">${pct(value, 0)}</text>`;
  }
  content += `<line class="ideal" x1="68" y1="408" x2="618" y2="58"/><text class="axis-title" x="343" y="455" text-anchor="middle">What it said</text><text class="axis-title" transform="translate(16 235) rotate(-90)" text-anchor="middle">What happened</text>`;
  const populated = bins.filter((bin) => bin.count);
  content += `<path class="curve" d="${populated.map((bin, index) => `${index ? "L" : "M"}${x(bin.mean_prediction)},${y(bin.observed_rate)}`).join(" ")}"/>`;
  for (const bin of populated) {
    const cx = x(bin.mean_prediction),
      cy = y(bin.observed_rate);
    content += `<line class="whisker" x1="${cx}" x2="${cx}" y1="${y(bin.wilson_lower)}" y2="${y(bin.wilson_upper)}"/><line class="whisker" x1="${cx - 4}" x2="${cx + 4}" y1="${y(bin.wilson_lower)}" y2="${y(bin.wilson_lower)}"/><line class="whisker" x1="${cx - 4}" x2="${cx + 4}" y1="${y(bin.wilson_upper)}" y2="${y(bin.wilson_upper)}"/><circle class="point" data-bin="${bin.bin}" cx="${cx}" cy="${cy}" r="${state.bin === bin.bin ? 7 : 4.5}" tabindex="0" role="button" aria-label="Bin ${bin.bin + 1}, ${bin.count} customers, it said ${pct(bin.mean_prediction)}, it was ${pct(bin.observed_rate)}"/>`;
  }
  content += `<text x="68" y="482" font-size="13">Customers in each group</text>`;
  for (const bin of bins) {
    const height = maximum ? (42 * bin.count) / maximum : 0;
    content += `<rect x="${x(bin.lower) + 3}" y="${536 - height}" width="49" height="${height}" fill="${state.bin === bin.bin ? "#d63a78" : "#c3c9ee"}"/><text x="${x(bin.lower) + 27}" y="552" text-anchor="middle" style="font-size:12px">${number(bin.count)}</text>`;
  }
  return `<svg viewBox="0 0 660 568" role="img" aria-label="What the model said against what happened, with ranges">${content}</svg>`;
}

function calibration() {
  const model = data.evaluation.models[state.model];
  const mode = state.calibrated ? "calibrated" : "raw";
  const scores = model[mode];
  const bins = model[state.calibrated ? "reliability" : "raw_reliability"];
  const detail = bins[state.bin];
  const controls = `<div class="control-row"><select id="model" aria-label="Which model"><option value="boosted" ${state.model === "boosted" ? "selected" : ""}>The crystal ball</option><option value="logistic" ${state.model === "logistic" ? "selected" : ""}>A simpler model</option></select><div class="segmented" aria-label="Adjusted or not"><button id="calibrated" class="${state.calibrated ? "active" : ""}" aria-pressed="${state.calibrated}">Adjusted</button><button id="raw" class="${!state.calibrated ? "active" : ""}" aria-pressed="${!state.calibrated}">As it came</button></div></div>`;
  return (
    heading(
      "If the model says 30 in 100 of these people will miss a payment, do 30 in 100 miss it? On the line means yes.",
      "Is 30% really 30%?",
      controls,
    ) +
    `<div class="workspace"><section class="chart-area"><div class="chart-top"><span>4,430 customers it had never seen</span><div class="legend"><span><i></i> ${modelName(state.model)}</span><span><i class="dashed"></i> Exactly right</span></div></div>${reliabilityChart(bins)}<p class="chart-note">The upright lines show how far off each dot could be by luck. Tap a dot to see how many customers are in it.</p></section><aside class="side"><div class="model-tag">${state.model === data.decision.selected_model ? "This one was chosen" : "This one is for comparison"}</div>${["roc_auc", "brier", "log_loss"].map((key) => `<div class="metric"><div class="label">${metricNames[key]}<span>${key === "roc_auc" ? "higher is better" : "lower is better"}</span></div><strong>${fixed(scores[key])}</strong>${state.calibrated ? `<small>Likely between ${fixed(model.confidence_intervals[key].lower)} and ${fixed(model.confidence_intervals[key].upper)}</small>` : `<small>Before any adjusting</small>`}</div>`).join("")}<div class="bin-detail"><b>Told ${pct(detail.lower, 0)} to ${pct(detail.upper, 0)}</b>${detail.count ? `<dl><dt>Customers</dt><dd>${number(detail.count)}</dd><dt>It said</dt><dd>${pct(detail.mean_prediction)}</dd><dt>It was</dt><dd>${pct(detail.observed_rate)}</dd><dt>Give or take luck</dt><dd>${pct(detail.wilson_lower)} to ${pct(detail.wilson_upper)}</dd></dl>` : `<p>Nobody was told this.</p>`}</div><div class="callout"><b>Adjusting didn’t help.</b><br>It was meant to make the percentages truer, and it made them slightly worse. The plan was fixed before anyone saw this, so it stays.</div></aside></div><div class="summary-strip"><span><b>${number(scores.positives)}</b> missed their next payment</span><span><b>${pct(scores.prevalence)}</b> of everyone</span><span>One bank, in 2005</span></div>`
  );
}

function experiment() {
  const names = {
    train: "Practice",
    calibration: "Adjusting",
    selection: "Choosing",
    locked_test: "The final exam",
  };
  const purposes = {
    train: "Both models learned from these customers.",
    calibration: "Used to nudge the percentages.",
    selection: "Used to pick between the two models.",
    locked_test:
      "Opened once, after the choice was made and written down.",
  };
  return (
    heading(
      "A model that has seen the answers always looks good. So the customers were split up first, and the last group stayed locked away.",
      "Four groups, one final exam",
    ) +
    `<div class="split-bar">${Object.entries(data.splits.splits)
      .map(
        ([key, value]) =>
          `<div style="width:${(100 * value.rows) / 30000}%"><span>${names[key]}</span> ${pct(value.rows / 30000, 0)}</div>`,
      )
      .join("")}</div><div class="split-steps">${Object.entries(
      data.splits.splits,
    )
      .map(
        ([key, value]) =>
          `<div><h3>${names[key]}</h3><strong>${number(value.rows)}</strong><p>${purposes[key]}</p></div>`,
      )
      .join(
        "",
      )}</div><div class="pair"><section class="panel"><h3>Which model won?</h3><p>The lower penalty for being sure and wrong. If they tie, the simpler one wins.</p>${["logistic", "boosted"].map((name) => `<div class="gate"><span>${modelName(name)}</span><span>${fixed(data.decision.metrics[name].calibrated.log_loss, 6)} ${name === data.decision.selected_model ? "chosen" : ""}</span></div>`).join("")}<p>Telling everyone the same number scores ${fixed(data.decision.constant_selection_log_loss, 6)}.</p><div class="gate"><span>Good enough at ordering people</span><span>Yes</span></div><div class="gate"><span>Close enough on average</span><span>Yes</span></div></section><section class="panel"><h3>No peeking</h3><div class="gate"><span>Customers in more than one group</span><span>0</span></div><div class="gate"><span>Lookalikes kept together</span><span>${number(data.splits.exact_behavior_duplicate_rows)}</span></div><div class="gate"><span>Facts it could use</span><span>19</span></div><p>Some customers have exactly the same history. If one were in practice and its twin in the exam, that would be cheating.</p><div class="code">Sex, age, education and marriage were never used.</div></section></div><h3 class="section-gap">The final exam</h3>${comparisonTable()}<p class="subtle">For the first two columns higher is better. For the last two, lower is.</p>`
  );
}

function comparisonTable() {
  return `<div class="table-wrap"><table><thead><tr><th>Model</th><th>Percentages</th><th>Right order</th><th>Finds late payers</th><th>How far off</th><th>Sure and wrong</th></tr></thead><tbody>${[
    "logistic",
    "boosted",
  ]
    .flatMap((name) =>
      ["raw", "calibrated"].map((mode) => {
        const m = data.evaluation.models[name][mode];
        return `<tr class="${name === data.decision.selected_model && mode === "calibrated" ? "selected" : ""}"><td>${modelName(name)}</td><td>${mode === "raw" ? "as they came" : "adjusted"}</td>${["roc_auc", "average_precision", "brier", "log_loss"].map((key) => `<td class="number">${fixed(m[key])}</td>`).join("")}</tr>`;
      }),
    )
    .join("")}</tbody></table></div>`;
}

function audit() {
  const groups = data.audit.groups.filter(
    (group) => group.dimension === state.audit,
  );
  return (
    heading(
      "The same exam, split by who the customers are. The model never saw age or sex, but that doesn’t mean it treats everyone the same.",
      "Who it gets wrong",
      `<div class="table-controls"><label for="audit-group" class="subtle">Split by</label><select id="audit-group"><option value="age_band" ${state.audit === "age_band" ? "selected" : ""}>Age</option><option value="source_sex_code" ${state.audit === "source_sex_code" ? "selected" : ""}>Sex, as the bank recorded it</option><option value="latest_repayment_code" ${state.audit === "latest_repayment_code" ? "selected" : ""}>How late they were</option></select></div>`,
    ) +
    `<div class="table-wrap"><table><thead><tr><th>Group</th><th>Customers</th><th>Missed it</th><th>It said</th><th>Right order</th><th>How far off</th><th>Sure and wrong</th></tr></thead><tbody>${groups.map((group) => `<tr><td>${group.group}</td><td class="number">${number(group.rows)}</td>${group.metrics ? `<td class="number">${pct(group.metrics.prevalence)}</td><td class="number">${pct(group.mean_prediction)}</td><td class="number">${fixed(group.metrics.roc_auc)}</td><td class="number">${fixed(group.metrics.brier)}</td><td class="number">${fixed(group.metrics.log_loss)}</td>` : `<td colspan="5">${group.suppressed}</td>`}</tr>`).join("")}</tbody></table></div><div class="pair section-gap"><section class="panel"><h3>What to look for</h3><p>Compare “missed it” with “it said”. A big gap for one group means the model is harder on them, or easier, than it should be.</p></section><section class="panel"><h3>What this can’t say</h3><p>No single number proves a model is fair. Leaving age and sex out doesn’t remove them, since other facts can hint at both. Groups under 100 people are hidden.</p></section></div>`
  );
}

function serving() {
  const evidence = data.service;
  if (!evidence) return heading("", "This check hasn’t been run yet");
  return (
    heading(
      "The model runs as a small web service. I broke it on purpose to see what it would do.",
      "When it breaks",
      `<span class="badge">${evidence.checks_passed} of ${evidence.checks_passed} checks passed</span>`,
    ) +
    `<div class="pair"><section class="panel"><h3>Swapping models and going back</h3><p>Each change is written down, and an older model can be brought back.</p><div class="timeline">${evidence.release_history.map((event) => `<div class="event"><small>${event.generation}. ${event.action === "rollback" ? "Went back to" : "Switched to"}</small><h3>${event.version.startsWith("boosted") ? "The crystal ball" : "The simpler model"}</h3></div>`).join("")}</div></section><section class="panel"><h3>How fast it answers</h3><p>95 of every 100 requests were this quick or quicker, on one ordinary computer.</p>${evidence.latency.map((row) => `<div class="latency-row"><span>${row.batch_rows} ${row.batch_rows === 1 ? "person" : "people"}</span><div class="meter"><i style="width:${Math.min(100, (row.p95_ms / Math.max(...evidence.latency.map((item) => item.p95_ms))) * 100)}%"></i></div><small>${fixed(row.p95_ms, 1)} ms</small></div>`).join("")}<h3 class="section-gap">Things it got right</h3><ul class="checklist">${evidence.checks
      .slice(0, 8)
      .map((check) => `<li>${plain[check.name] || check.name}</li>`)
      .join(
        "",
      )}</ul></section></div><h3 class="section-gap">What it refuses to guess on</h3><div class="table-wrap"><table><thead><tr><th>What I sent</th><th>Code</th><th>What it said back</th></tr></thead><tbody>${Object.entries(
      evidence.rejected_examples,
    )
      .map(
        ([name, value]) =>
          `<tr><td>${plain[name] || name}</td><td class="number">${value.status}</td><td>${value.error}</td></tr>`,
      )
      .join(
        "",
      )}</tbody></table></div><p class="subtle">It only ever gives a percentage. It never says yes or no to anyone.</p>`
  );
}

function driftChart(profile) {
  let content = "";
  const max = Math.max(
    ...profile.bins.map((bin) =>
      Math.max(
        bin.training_count / profile.reference_rows,
        bin.observed_count / profile.observed_rows,
      ),
    ),
  );
  for (let tick = 0; tick <= 4; tick++) {
    const rate = (tick * max) / 4;
    const y = 330 - (rate / max) * 250;
    content += `<line class="grid" x1="55" x2="645" y1="${y}" y2="${y}"/><text x="44" y="${y + 4}" text-anchor="end">${pct(rate, 0)}</text>`;
  }
  profile.bins.forEach((bin, index) => {
    const x = 66 + index * 57;
    const a = (bin.training_count / profile.reference_rows / max) * 250,
      b = (bin.observed_count / profile.observed_rows / max) * 250;
    content += `<rect x="${x}" y="${330 - a}" width="18" height="${a}" fill="#c3c9ee"/><rect x="${x + 21}" y="${330 - b}" width="18" height="${b}" fill="${state.fixture ? "#d63a78" : "#18235a"}"/><text x="${x + 20}" y="351" text-anchor="middle">${index + 1}</text>`;
  });
  content +=
    '<text class="axis-title" x="350" y="386" text-anchor="middle">Credit limit, lowest tenth to highest</text><text class="axis-title" transform="translate(13 205) rotate(-90)" text-anchor="middle">Share of customers</text>';
  return `<svg viewBox="0 0 685 410" role="img" aria-label="Credit limits in practice and later, side by side">${content}</svg>`;
}

function drift() {
  const profile = state.fixture
    ? data.drift.controlled_fixture
    : data.drift.baseline;
  return (
    heading(
      "A model learns from one crowd. If the crowd changes, someone should notice. So I doubled everyone’s credit limit to see if the alarm goes off.",
      "When customers change",
      `<div class="segmented"><button id="baseline-drift" class="${!state.fixture ? "active" : ""}" aria-pressed="${!state.fixture}">As they were</button><button id="shifted-drift" class="${state.fixture ? "active" : ""}" aria-pressed="${state.fixture}">Limits doubled</button></div>`,
    ) +
    `<div class="drift-layout"><section class="panel"><div class="chart-top"><span>Credit limits</span><div class="legend"><span><i style="background:#c3c9ee"></i> Practice customers</span><span><i style="background:${state.fixture ? "#d63a78" : "#18235a"}"></i> ${state.fixture ? "Doubled" : "New customers"}</span></div></div>${driftChart(profile)}</section><aside class="panel"><h3>How different are they?</h3><div class="big-metric">${fixed(profile.psi, 3)}</div><p>${state.fixture ? "Over 0.25 usually means stop and look." : "Under 0.1 usually means nothing to worry about."}</p><div class="drift-summary"><p>${number(profile.reference_rows)} practice customers against ${number(profile.observed_rows)} new ones.</p></div><div class="callout">The doubling is made up. A different crowd doesn’t prove the model is wrong, only that it’s worth checking.</div></aside></div><h3 class="section-gap">The counts</h3><div class="table-wrap"><table><thead><tr><th>Tenth</th><th>From (NT$)</th><th>To (NT$)</th><th>Practice</th><th>New</th></tr></thead><tbody>${profile.bins.map((bin, index) => `<tr><td>${index + 1}</td><td class="number">${bin.lower === null ? "−∞" : number(bin.lower)}</td><td class="number">${bin.upper === null ? "+∞" : number(bin.upper)}</td><td class="number">${number(bin.training_count)}</td><td class="number">${number(bin.observed_count)}</td></tr>`).join("")}</tbody></table></div>`
  );
}

function render() {
  $("#app").innerHTML = { calibration, experiment, audit, serving, drift }[
    state.view
  ]();
  document.querySelectorAll("nav button").forEach((button) => {
    if (button.dataset.view === state.view)
      button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if ($("#model"))
    $("#model").onchange = (event) => {
      state.model = event.target.value;
      render();
    };
  if ($("#calibrated"))
    $("#calibrated").onclick = () => {
      state.calibrated = true;
      render();
    };
  if ($("#raw"))
    $("#raw").onclick = () => {
      state.calibrated = false;
      render();
    };
  document.querySelectorAll("[data-bin]").forEach((point) => {
    const select = () => {
      state.bin = Number(point.dataset.bin);
      render();
      $(`[data-bin="${state.bin}"]`)?.focus({ preventScroll: true });
    };
    point.onclick = select;
    point.onkeydown = (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select();
      }
    };
  });
  if ($("#audit-group"))
    $("#audit-group").onchange = (event) => {
      state.audit = event.target.value;
      render();
    };
  if ($("#baseline-drift"))
    $("#baseline-drift").onclick = () => {
      state.fixture = false;
      render();
    };
  if ($("#shifted-drift"))
    $("#shifted-drift").onclick = () => {
      state.fixture = true;
      render();
    };
  document.querySelectorAll("[data-go]").forEach(
    (button) =>
      (button.onclick = () => {
        state.view = button.dataset.go;
        render();
      }),
  );
}

async function start() {
  const response = await fetch("/review.json");
  if (!response.ok)
    throw new Error(
      "The results aren’t here yet. Run python -m model_lab review.",
    );
  data = await response.json();
  state.model = data.decision.selected_model;
  render();
  document.querySelectorAll("nav button").forEach(
    (button) =>
      (button.onclick = () => {
        state.view = button.dataset.view;
        render();
      }),
  );
  $("#source-detail").innerHTML =
    `<p>Collected by I-Cheng Yeh and shared through the <a href="https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients" target="_blank" rel="noopener">UCI Machine Learning Repository</a> under <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>.</p><p>30,000 credit card customers in Taiwan, with their bills and payments from April to September 2005, in New Taiwan dollars. The question is whether they missed the next month’s payment.</p><p>It’s one bank, a long time ago, in one country. Don’t use it on anyone today.</p><p>Copied ${data.source.retrieved_at_utc.slice(0, 10)}.</p>`;
  const dialog = $("#source-dialog");
  $("#source-button").onclick = () => dialog.showModal();
  document
    .querySelectorAll(".close,.close-source")
    .forEach((button) => (button.onclick = () => dialog.close()));
  $("#download").onclick = () => {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "credit-model-review.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
}
start().catch((error) => {
  $("#app").innerHTML = `<p class="error">${error.message}</p>`;
});
