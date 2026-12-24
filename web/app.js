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
  name === "boosted" ? "Gradient boosting" : "Logistic regression";
const metricNames = {
  roc_auc: "ROC AUC",
  average_precision: "Average precision",
  brier: "Brier score",
  log_loss: "Log loss",
};

function heading(kicker, title, controls = "") {
  return `<div class="toolbar"><div><p class="eyebrow">${kicker}</p><h2>${title}</h2></div>${controls}</div>`;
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
  content += `<line class="ideal" x1="68" y1="408" x2="618" y2="58"/><text class="axis-title" x="343" y="455" text-anchor="middle">Predicted default probability</text><text class="axis-title" transform="translate(16 235) rotate(-90)" text-anchor="middle">Observed default rate</text>`;
  const populated = bins.filter((bin) => bin.count);
  content += `<path class="curve" d="${populated.map((bin, index) => `${index ? "L" : "M"}${x(bin.mean_prediction)},${y(bin.observed_rate)}`).join(" ")}"/>`;
  for (const bin of populated) {
    const cx = x(bin.mean_prediction),
      cy = y(bin.observed_rate);
    content += `<line class="whisker" x1="${cx}" x2="${cx}" y1="${y(bin.wilson_lower)}" y2="${y(bin.wilson_upper)}"/><line class="whisker" x1="${cx - 4}" x2="${cx + 4}" y1="${y(bin.wilson_lower)}" y2="${y(bin.wilson_lower)}"/><line class="whisker" x1="${cx - 4}" x2="${cx + 4}" y1="${y(bin.wilson_upper)}" y2="${y(bin.wilson_upper)}"/><circle class="point" data-bin="${bin.bin}" cx="${cx}" cy="${cy}" r="${state.bin === bin.bin ? 7 : 4.5}" tabindex="0" role="button" aria-label="Bin ${bin.bin + 1}, ${bin.count} observations, predicted ${pct(bin.mean_prediction)}, observed ${pct(bin.observed_rate)}"/>`;
  }
  content += `<text x="68" y="482" font-size="10">OBSERVATIONS PER BIN</text>`;
  for (const bin of bins) {
    const height = maximum ? (42 * bin.count) / maximum : 0;
    content += `<rect x="${x(bin.lower) + 3}" y="${536 - height}" width="49" height="${height}" fill="${state.bin === bin.bin ? "#087c78" : "#b6d7cb"}"/><text x="${x(bin.lower) + 27}" y="552" text-anchor="middle" style="font-size:9px">${number(bin.count)}</text>`;
  }
  return `<svg viewBox="0 0 660 568" role="img" aria-label="Reliability curve with 95 percent Wilson intervals and observation counts">${content}</svg>`;
}

function calibration() {
  const model = data.evaluation.models[state.model];
  const mode = state.calibrated ? "calibrated" : "raw";
  const scores = model[mode];
  const bins = model[state.calibrated ? "reliability" : "raw_reliability"];
  const detail = bins[state.bin];
  const controls = `<div class="control-row"><select id="model" aria-label="Model"><option value="boosted" ${state.model === "boosted" ? "selected" : ""}>Gradient boosting</option><option value="logistic" ${state.model === "logistic" ? "selected" : ""}>Logistic regression</option></select><div class="segmented" aria-label="Probability representation"><button id="calibrated" class="${state.calibrated ? "active" : ""}" aria-pressed="${state.calibrated}">Calibrated</button><button id="raw" class="${!state.calibrated ? "active" : ""}" aria-pressed="${!state.calibrated}">Raw</button></div></div>`;
  return (
    heading(
      "Locked test · 4,430 records · 4,377 distinct behavioral groups",
      "Probability calibration",
      controls,
    ) +
    `<div class="workspace"><section class="chart-area"><div class="chart-top"><span>Predicted vs. observed</span><div class="legend"><span><i></i> ${modelName(state.model)}</span><span><i class="dashed"></i> Perfect calibration</span></div></div>${reliabilityChart(bins)}<p class="chart-note">10 equal-width bins · Whiskers: descriptive 95% Wilson intervals · Select a point to inspect its sample size. Bins with no observations are not connected as points.</p></section><aside class="side"><div class="model-tag">${state.model === data.decision.selected_model ? "SELECTED ON SELECTION SPLIT" : "COMPARISON BASELINE"}</div>${["roc_auc", "brier", "log_loss"].map((key) => `<div class="metric"><div class="label">${metricNames[key]}<span>${key === "roc_auc" ? "higher is better" : "lower is better"}</span></div><strong>${fixed(scores[key])}</strong>${state.calibrated ? `<small>95% group bootstrap ${fixed(model.confidence_intervals[key].lower)}–${fixed(model.confidence_intervals[key].upper)}</small>` : `<small>Raw probabilities · before sigmoid calibration</small>`}</div>`).join("")}<div class="bin-detail"><b>Bin ${detail.bin + 1} · ${pct(detail.lower, 0)}–${pct(detail.upper, 0)}</b>${detail.count ? `<dl><dt>Observations</dt><dd>${number(detail.count)}</dd><dt>Mean prediction</dt><dd>${pct(detail.mean_prediction)}</dd><dt>Observed rate</dt><dd>${pct(detail.observed_rate)}</dd><dt>Wilson interval</dt><dd>${pct(detail.wilson_lower)}–${pct(detail.wilson_upper)}</dd></dl>` : `<p>No observations. No rate estimate.</p>`}</div><div class="callout"><b>Calibration did not improve proper scores.</b><br>The fixed sigmoid step increased test log loss from ${fixed(model.raw.log_loss)} to ${fixed(model.calibrated.log_loss)}. Both versions are shown; the experiment was not retuned after viewing test results.</div></aside></div><div class="summary-strip"><span><b>${number(scores.positives)}</b> published default labels</span><span><b>${pct(scores.prevalence)}</b> test prevalence</span><span><b>300</b> group bootstrap draws</span><span>One historical population · no out-of-time validation</span></div>`
  );
}

function experiment() {
  const names = {
    train: "Training",
    calibration: "Calibration",
    selection: "Selection",
    locked_test: "Locked test",
  };
  const purposes = {
    train: "Fit scaling, category encoding and model parameters.",
    calibration: "Fit the sigmoid mapping from raw log-odds to probabilities.",
    selection: "Apply the declared selection rule and release gates.",
    locked_test:
      "Evaluate once after the selection decision has been persisted.",
  };
  return (
    heading(
      "Declared before metric inspection · Seed 3502026",
      "Four partitions. One selection rule.",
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
          `<div><p class="eyebrow">${names[key]}</p><strong>${number(value.rows)}</strong><p>${number(value.groups)} behavioral groups<br>${purposes[key]}</p></div>`,
      )
      .join(
        "",
      )}</div><div class="pair"><section class="panel"><h3>Selection evidence</h3><p>Lower calibrated log loss on the selection split wins. A tie within 0.000001 selects logistic regression.</p>${["logistic", "boosted"].map((name) => `<div class="gate"><span>${modelName(name)}</span><span>${fixed(data.decision.metrics[name].calibrated.log_loss, 6)} ${name === data.decision.selected_model ? "← selected" : ""}</span></div>`).join("")}<p>Constant training-prevalence baseline: ${fixed(data.decision.constant_selection_log_loss, 6)} log loss.</p><div class="gate"><span>Selection ROC AUC ≥ 0.65</span><span>PASS</span></div><div class="gate"><span>Selection Brier ≤ 0.22</span><span>PASS</span></div></section><section class="panel"><h3>Leakage controls</h3><div class="gate"><span>Behavioral groups across partitions</span><span>0 overlaps</span></div><div class="gate"><span>Duplicate-behavior rows grouped together</span><span>${number(data.splits.exact_behavior_duplicate_rows)}</span></div><div class="gate"><span>Model input columns</span><span>19</span></div><p>SHA-256 groups use only behavioral inputs. Row ID, demographics and target do not define groups. Scaling is fit on training rows only.</p><div class="code">ID · SEX · AGE · EDUCATION · MARRIAGE<br>Excluded from model inputs</div></section></div><h3 class="section-gap">Locked-test comparison <span class="subtle">— evaluation, not selection</span></h3>${comparisonTable()}<p class="subtle">The group split preserves repeated behavior within one partition. It does not establish unique borrowers or represent future lending populations.</p>`
  );
}

function comparisonTable() {
  return `<div class="table-wrap"><table><thead><tr><th>Model</th><th>Probability</th><th>ROC AUC</th><th>Average precision</th><th>Brier</th><th>Log loss</th></tr></thead><tbody>${[
    "logistic",
    "boosted",
  ]
    .flatMap((name) =>
      ["raw", "calibrated"].map((mode) => {
        const m = data.evaluation.models[name][mode];
        return `<tr class="${name === data.decision.selected_model && mode === "calibrated" ? "selected" : ""}"><td>${modelName(name)}</td><td>${mode}</td>${["roc_auc", "average_precision", "brier", "log_loss"].map((key) => `<td class="number">${fixed(m[key])}</td>`).join("")}</tr>`;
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
      "Selected calibrated model · locked test",
      "Aggregate error analysis",
      `<div class="table-controls"><label for="audit-group" class="subtle">Group by</label><select id="audit-group"><option value="age_band" ${state.audit === "age_band" ? "selected" : ""}>Age band</option><option value="source_sex_code" ${state.audit === "source_sex_code" ? "selected" : ""}>Source sex code</option><option value="latest_repayment_code" ${state.audit === "latest_repayment_code" ? "selected" : ""}>Latest repayment code</option></select></div>`,
    ) +
    `<div class="table-wrap"><table><thead><tr><th>Group</th><th>Rows</th><th>Default rate</th><th>Mean prediction</th><th>ROC AUC</th><th>Brier</th><th>Log loss</th></tr></thead><tbody>${groups.map((group) => `<tr><td>${group.group}</td><td class="number">${number(group.rows)}</td>${group.metrics ? `<td class="number">${pct(group.metrics.prevalence)}</td><td class="number">${pct(group.mean_prediction)}</td><td class="number">${fixed(group.metrics.roc_auc)}</td><td class="number">${fixed(group.metrics.brier)}</td><td class="number">${fixed(group.metrics.log_loss)}</td>` : `<td colspan="5">${group.suppressed}</td>`}</tr>`).join("")}</tbody></table></div><div class="pair section-gap"><section class="panel"><h3>How to read the differences</h3><p>Prevalence, sample size and case mix differ between groups. Discrimination and proper scoring rules answer different questions; a single metric is not a certification of fairness.</p><p>These exploratory slices were created after model selection. They did not change features, hyperparameters, calibration or the selected model.</p></section><section class="panel"><h3>Separate audit attributes</h3><p>Age and source sex codes are joined by source ID for this aggregate review. They are never passed to the model. Excluding these fields does not eliminate demographic proxies.</p><p>Groups need at least 100 test rows and both label classes. No approval threshold, individual decision or protected-group targeting is implemented.</p></section></div><h3 class="section-gap">Probabilistic error</h3><div class="panel"><p>Log loss penalizes confident errors. Brier score is the mean squared probability error. Both reflect calibration and discrimination; a lower Brier score alone does not prove improved calibration.</p><p>Return to <button class="text-link" data-go="calibration">calibration →</button> to inspect the reliability curve and sparse bins.</p></div>`
  );
}

function serving() {
  const evidence = data.service;
  if (!evidence) return heading("Local service", "Validation has not been run");
  return (
    heading(
      "Actual loopback HTTP · temporary local release registry",
      "Release and recovery checks",
      `<span class="badge">${evidence.checks_passed} / ${evidence.checks_passed} PASSED</span>`,
    ) +
    `<div class="pair"><section class="panel"><h3>Release history</h3><p>Recorded during the validation run. This is a controlled local drill.</p><div class="timeline">${evidence.release_history.map((event) => `<div class="event"><small>GENERATION ${event.generation} · ${event.action.toUpperCase()}</small><h3>${event.version}</h3><p>${event.reason}</p></div>`).join("")}</div><div class="code">BEGIN IMMEDIATE<br>Check expected generation<br>Verify artifact + update pointer + append event<br>COMMIT</div></section><section class="panel"><h3>Measured HTTP latency</h3><p>100 sequential requests per batch, after 5 warmups. Includes transport, JSON and integrity hashing.</p>${evidence.latency.map((row) => `<div class="latency-row"><span>${row.batch_rows} ${row.batch_rows === 1 ? "row" : "rows"}</span><div class="meter"><i style="width:${Math.min(100, (row.p95_ms / Math.max(...evidence.latency.map((item) => item.p95_ms))) * 100)}%"></i></div><small>p95 ${fixed(row.p95_ms, 1)} ms</small></div><p class="subtle">Median ${fixed(row.p50_ms, 1)} ms · ${row.errors} errors · ${row.requests} requests</p>`).join("")}<p>Local measurements depend on this machine and cache state. They are not production load or capacity estimates.</p><h3 class="section-gap">Failure behavior</h3><ul class="checklist">${evidence.checks
      .slice(0, 8)
      .map((check) => `<li>${check.name}</li>`)
      .join(
        "",
      )}</ul></section></div><h3 class="section-gap">Strict prediction contract</h3><div class="table-wrap"><table><thead><tr><th>Rejected input</th><th>HTTP</th><th>Validation response</th></tr></thead><tbody>${Object.entries(
      evidence.rejected_examples,
    )
      .map(
        ([name, value]) =>
          `<tr><td>${name}</td><td class="number">${value.status}</td><td>${value.error}</td></tr>`,
      )
      .join(
        "",
      )}</tbody></table></div><p class="subtle">POST /v1/scores returns probabilities and a version/generation pair. No approval or decline decision is returned.</p>`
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
    content += `<rect x="${x}" y="${330 - a}" width="18" height="${a}" fill="#9cbbb8"/><rect x="${x + 21}" y="${330 - b}" width="18" height="${b}" fill="${state.fixture ? "#b8773e" : "#087c78"}"/><text x="${x + 20}" y="351" text-anchor="middle">${index + 1}</text>`;
  });
  content +=
    '<text class="axis-title" x="350" y="386" text-anchor="middle">Training quantile bin · LIMIT_BAL</text><text class="axis-title" transform="translate(13 205) rotate(-90)" text-anchor="middle">Share of observations</text>';
  return `<svg viewBox="0 0 685 410" role="img" aria-label="Training and observed credit limit distributions by training-only quantile bins">${content}</svg>`;
}

function drift() {
  const profile = state.fixture
    ? data.drift.controlled_fixture
    : data.drift.baseline;
  return (
    heading(
      "Input monitoring · training reference only",
      "A controlled distribution shift",
      `<div class="segmented"><button id="baseline-drift" class="${!state.fixture ? "active" : ""}" aria-pressed="${!state.fixture}">Unmodified selection</button><button id="shifted-drift" class="${state.fixture ? "active" : ""}" aria-pressed="${state.fixture}">Controlled ×2</button></div>`,
    ) +
    `<div class="drift-layout"><section class="panel"><div class="chart-top"><span>Credit limit distribution</span><div class="legend"><span><i style="background:#9cbbb8"></i> Training</span><span><i style="background:${state.fixture ? "#b8773e" : "#087c78"}"></i> ${state.fixture ? "Controlled fixture" : "Selection"}</span></div></div>${driftChart(profile)}<p>All observations are counted, including values beyond the original training range. Repeated quantile edges are merged.</p></section><aside class="panel"><p class="eyebrow">Population Stability Index</p><div class="big-metric">${fixed(profile.psi, 3)}</div><p>${state.fixture ? "Deliberately modified selection inputs" : "Untouched selection inputs"}</p><div class="drift-summary"><h3>${number(profile.reference_rows)} reference rows</h3><p>${number(profile.observed_rows)} observed rows</p></div><div class="code">${state.fixture ? "LIMIT_BAL = LIMIT_BAL × 2" : "LIMIT_BAL unchanged"}</div><div class="callout"><b>Test fixture, not live drift.</b><br>No future observations or production traffic exist in this single-vintage dataset. PSI does not establish model degradation.</div></aside></div><h3 class="section-gap">Bin reconciliation</h3><div class="table-wrap"><table><thead><tr><th>Training quantile bin</th><th>Lower bound (NT$)</th><th>Upper bound (NT$)</th><th>Training count</th><th>Observed count</th></tr></thead><tbody>${profile.bins.map((bin, index) => `<tr><td>${index + 1}</td><td class="number">${bin.lower === null ? "−∞" : number(bin.lower)}</td><td class="number">${bin.upper === null ? "+∞" : number(bin.upper)}</td><td class="number">${number(bin.training_count)}</td><td class="number">${number(bin.observed_count)}</td></tr>`).join("")}</tbody></table></div>`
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
      "Review data is unavailable. Run python -m model_lab review.",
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
    `<p>Original public dataset by I-Cheng Yeh, distributed through the <a href="https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients" target="_blank" rel="noopener">UCI Machine Learning Repository</a> under <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>.</p><p>Credit-card bill and payment histories from April–September 2005 in Taiwan. Amounts are New Taiwan dollars. The target is the publisher's next-period default label; individual outcome dates are not available.</p><p><b>Educational evaluation only.</b> This is not a Canadian borrower model, out-of-time study or lending-decision system. Demographic inputs and ID are excluded. Ambiguous repayment codes −2 and 0 are preserved as source categories.</p><p class="eyebrow">Accepted workbook SHA-256</p><code>${data.source.workbook_sha256}</code><p>Retrieved ${data.source.retrieved_at_utc.slice(0, 10)} · 30,000 rows · 19 model inputs</p>`;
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
