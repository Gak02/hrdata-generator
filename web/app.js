import { drawTrend, drawBreakdown } from "./charts.js";

// A blocked analytics module must never prevent generation or downloads.
let track = () => {};
import("./analytics.js")
  .then((module) => {
    track = module.track;
  })
  .catch(() => {});

const $ = (id) => document.getElementById(id);
const lang = document.documentElement.lang;
const t = (ja, en) => (lang === "ja" ? ja : en);
const format = (n) => n.toLocaleString("en-US");
const { sample, presets, quality, salaries, limit, practice } = JSON.parse(
  $("initial").textContent,
);
const rates = [
  "resignation_rate",
  "female_share",
  "graduate_share",
  "promotion_rate",
  "salary_growth",
];
const inputs = [
  "employee_count",
  "num_months",
  "annual_hires",
  "org_depth",
  "random_seed",
];
const buttons = [...document.querySelectorAll("[data-kind]")];
const tabs = [...document.querySelectorAll('[role="tab"]')];
const mobile = matchMedia("(max-width: 760px)");
let current = sample;
let worker;
let busy = false;
let lost = false;

function fill(config) {
  for (const key of [
    ...inputs,
    "scenario",
    "start_month",
    "currency",
    "hiring_pattern",
  ])
    $(key).value = config[key];
  for (const key of rates) $(key).value = Math.round(config[key] * 100);
  [$("min_pay").value, $("max_pay").value] = config.salary_range;
  [$("min_age").value, $("max_age").value] = config.age_range;
  $("include_concurrent_positions").checked =
    config.include_concurrent_positions;
  $("description").textContent = presets[config.scenario].description;
}

function settings() {
  const config = { ...presets[$("scenario").value].config };
  for (const key of inputs) config[key] = $(key).valueAsNumber;
  for (const key of rates) config[key] = $(key).valueAsNumber / 100;
  for (const key of ["currency", "hiring_pattern", "start_month"])
    config[key] = $(key).value;
  config.include_concurrent_positions = $(
    "include_concurrent_positions",
  ).checked;
  config.salary_range = [
    $("min_pay").valueAsNumber,
    $("max_pay").valueAsNumber,
  ];
  config.age_range = [$("min_age").valueAsNumber, $("max_age").valueAsNumber];
  if (config.num_months === 1) config.annual_hires = 0;
  const mode = $("mode").value;
  return { config, mode, rate: mode === "clean" ? 5 : $("rate").valueAsNumber };
}

function validate() {
  const { config, mode, rate } = settings();
  const { age_range: age, salary_range: pay, num_months: m } = config;
  const large =
    config.employee_count * m + (config.annual_hires * m * m) / 24 > limit;
  const warning = large
    ? t(
        "概算15万行を超えます。人数や期間を減らすか、PC版をご利用ください。",
        "Estimate exceeds 150,000 rows. Reduce staff or months, or run locally.",
      )
    : age[0] > age[1] || pay[0] > pay[1]
      ? t(
          "年齢・年収の上限を下限以上にしてください。",
          "Check the age and salary ranges.",
        )
      : config.start_month < "1990-01" || config.start_month > "2100-12"
        ? t(
            "開始年月は1990年から2100年までです。",
            "Enter a start month from 1990 to 2100.",
          )
        : "";
  $("generate").disabled = busy || !!warning;
  $("limit").textContent =
    warning ||
    (m === 1
      ? t("初月は期首社員のみです。", "Month one only includes opening staff.")
      : "");
  $("limit").classList.toggle("error", !!warning);
  $("annual_hires").disabled = $("hiring_pattern").disabled = m === 1;
  $("training").hidden = $("rate").disabled = mode === "clean";
  const changed =
    mode !== current.mode ||
    rate !== current.rate ||
    JSON.stringify(config) !== JSON.stringify(current.config);
  const info = [];
  if (changed)
    info.push(
      t(
        "条件を編集中です。再生成するまで表示と保存内容は変わりません。",
        "Settings changed. The preview and files stay the same until you generate again.",
      ),
    );
  if (current.mode !== "clean")
    info.push(
      t(
        "表と単一ファイルに演習用の誤りがあります。集計・解答・ZIPは元のデータです。",
        "Flat files include practice errors. Metrics, solutions and ZIP use clean data.",
      ),
    );
  $("notice").textContent = info.join(" ");
  $("notice").hidden = !info.length;
}

function reset() {
  fill(sample.config);
  $("mode").value = sample.mode;
  $("rate").value = sample.rate;
  $("advanced").open = false;
  if ($("practice-note")) $("practice-note").hidden = true;
  validate();
}
$("reset").onclick = reset;
$("scenario").onchange = () => {
  fill({
    ...presets[$("scenario").value].config,
    employee_count: $("employee_count").value,
  });
  validate();
};
$("currency").onchange = () => {
  [$("min_pay").value, $("max_pay").value] = salaries[$("currency").value];
  validate();
};
$("settings").oninput = validate;
$("settings").addEventListener(
  "invalid",
  (event) => {
    if ($("advanced").contains(event.target)) $("advanced").open = true;
  },
  true,
);

function toggleForm(open) {
  $("toggle").setAttribute("aria-expanded", String(open));
  $("toggle").textContent = open ? t("閉じる", "Close") : t("変更する", "Edit");
  $("settings").hidden = $("reset").hidden = !open;
}
$("toggle").onclick = () => toggleForm($("settings").hidden);
mobile.onchange = () => toggleForm(!mobile.matches);

function preview() {
  const { columns, data } = current.preview;
  $("size").textContent = t(
    "全" +
      format(current.rows) +
      "行・" +
      columns.length +
      "列のうち、先頭" +
      data.length +
      "行を表示しています。",
    "First " +
      data.length +
      " of " +
      format(current.rows) +
      " rows · " +
      columns.length +
      " columns",
  );
  const table = document.createElement("table");
  const head = table.createTHead().insertRow();
  for (const name of columns) {
    const th = document.createElement("th");
    th.textContent = name;
    head.append(th);
  }
  const body = table.createTBody();
  for (const values of data) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().textContent = value ?? "";
  }
  $("grid").replaceChildren(table);
}

function exercises() {
  $("challenge").hidden = current.mode === "clean";
  $("issues").textContent = t(
    "追加した誤りは" +
      format(current.issues) +
      "件です。変更箇所の行番号は見出しを除いて1から数えます。",
    format(current.issues) +
      " issues. Answer key row numbers start at 1 after the header.",
  );
  $("problems").replaceChildren();
  current.questions.forEach(([question, answer], i) => {
    const item = document.createElement("details");
    const title = document.createElement("summary");
    const body = document.createElement("p");
    title.textContent = i + 1 + ". " + question;
    body.textContent = answer;
    item.append(title, body);
    $("problems").append(item);
  });
}

function trend() {
  if (!$("trend").hidden)
    drawTrend($("graph"), current, $("measure").value, lang);
}
function breakdown() {
  drawBreakdown($("composition"), current, $("month").selectedIndex, lang);
}
function selectTab(tab) {
  for (const button of tabs) {
    const active = button === tab;
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
    $(button.getAttribute("aria-controls")).hidden = !active;
  }
  const panel = tab.getAttribute("aria-controls");
  if (panel === "trend") trend();
  if (panel === "preview") preview();
  if (panel === "breakdown") breakdown();
}
tabs.forEach((tab, i) => {
  tab.onclick = () => selectTab(tab);
  tab.onkeydown = (event) => {
    const index = {
      ArrowRight: i + 1,
      ArrowLeft: i - 1,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (index === undefined) return;
    event.preventDefault();
    const next = tabs[(index + tabs.length) % tabs.length];
    next.focus();
    selectTab(next);
  };
});
$("month").onchange = breakdown;
$("measure").onchange = trend;
let lastWidth;
new ResizeObserver(([entry]) => {
  if (entry.contentRect.width !== lastWidth) {
    lastWidth = entry.contentRect.width;
    trend();
  }
}).observe($("graph"));

function render(result) {
  current = result;
  const { config, metrics, mode, rate, rows } = result;
  const preset = presets[config.scenario];
  const last = metrics.at(-1);
  $("title").textContent = preset.title;
  $("badge").textContent =
    result === sample ? t("サンプル", "Sample") : t("生成済み", "Generated");
  $("meta").textContent = [
    config.start_month + " – " + last.base_date.slice(0, 7),
    format(rows) + t("行", " rows"),
    config.currency,
    quality[mode],
  ].join("   ·   ");
  $("opening").textContent = format(metrics[0].opening);
  for (const key of ["hires", "exits"])
    $(key).textContent = format(metrics.reduce((n, m) => n + m[key], 0));
  $("closing").textContent = format(last.closing);
  $("measure").value = preset.metric;
  $("month").replaceChildren(
    ...metrics.map((m) => new Option(m.base_date.slice(0, 7))),
  );
  $("month").selectedIndex = metrics.length - 1;
  $("config").textContent = JSON.stringify(
    { ...config, quality: mode, issue_percent: mode === "clean" ? 0 : rate },
    null,
    2,
  );
  document.querySelector('[data-kind="json"] span').textContent =
    rows > 100000 ? "JSON.gz" : "JSON";
  if (result !== sample) {
    if ($("practice-note")) $("practice-note").hidden = true;
    // Remove sample URLs so opening a link in another tab cannot save stale data.
    for (const a of buttons.filter((b) => b.tagName === "A")) {
      const button = document.createElement("button");
      button.className = a.className;
      button.dataset.kind = a.dataset.kind;
      button.append(...a.childNodes);
      a.replaceWith(button);
      buttons[buttons.indexOf(a)] = button;
    }
    $("language").target = "_blank";
    for (const link of document.querySelectorAll('a[href^="./guides/"]'))
      link.target = "_blank";
  }
  exercises();
  selectTab(tabs[0]);
  validate();
}

function status(text, error = false) {
  $("status").hidden = !text;
  $("status").textContent = text;
  $("status").classList.toggle("error", error);
}
function setBusy(value) {
  busy = value;
  $("report").setAttribute("aria-busy", String(value));
  for (const button of buttons)
    if (button.tagName === "BUTTON") button.disabled = value || lost;
  validate();
}
function failed() {
  setBusy(false);
  if (lost) {
    status(
      t(
        "計算が中断されました。保存するには、もう一度データを生成してください。",
        "Processing stopped. Generate the data again before downloading.",
      ),
      true,
    );
    return;
  }
  status(
    t(
      "処理できませんでした。接続を確認するか、人数や期間を減らして再度お試しください。",
      "Could not finish. Check your connection or try fewer employees or months.",
    ),
    true,
  );
}
function trackDownload(source, format) {
  if (["csv", "xlsx", "zip", "json", "audit", "clean"].includes(format))
    track("download_start", { source, format });
}
function receive({ data: message }) {
  if (!busy) return;
  if (message.type === "progress") {
    status(
      message.stage === "loading"
        ? t(
            "初回の生成に必要なファイルを読み込み中です（約25MB）…",
            "Loading files for the first run (about 25 MB)…",
          )
        : t("データを生成しています…", "Generating data…"),
    );
    return;
  }
  if (message.type === "error") {
    failed();
    return;
  }
  if (message.type === "result") {
    lost = false;
    render(message.result);
    if (mobile.matches) toggleForm(false);
    if ($("report").getBoundingClientRect().top < 0 || mobile.matches)
      $("report").scrollIntoView({ block: "start" });
  } else if (message.type === "file") {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([message.data], { type: message.mime }),
    );
    link.download = message.name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  setBusy(false);
  status("");
  if (message.type === "result") track("generate_success");
  if (message.type === "file") trackDownload("generated", message.kind);
}

function run(request) {
  if (busy) return;
  setBusy(true);
  status(
    request.type === "generate"
      ? t("データを生成しています…", "Generating data…")
      : t("ファイルを準備しています…", "Preparing file…"),
  );
  try {
    if (!worker) {
      worker = new Worker(new URL("./worker.js", import.meta.url), {
        type: "module",
      });
      worker.onmessage = receive;
      worker.onerror = worker.onmessageerror = () => {
        lost = current !== sample;
        worker.terminate();
        worker = undefined;
        failed();
      };
    }
    worker.postMessage(request);
  } catch {
    failed();
  }
}
$("settings").onsubmit = (event) => {
  event.preventDefault();
  if (!$("generate").disabled) run({ type: "generate", payload: settings() });
};
$("report").onclick = (event) => {
  const link = event.target.closest("a[download][data-kind]");
  if (link && current === sample && event.isTrusted && !event.defaultPrevented)
    trackDownload("sample", link.dataset.kind);
  const button = event.target.closest("button[data-kind]");
  if (button && !lost) run({ type: "download", kind: button.dataset.kind });
};
reset();
toggleForm(!mobile.matches);
render(sample);
// A guide can prefill a known scenario, never start a download or run Python.
const lesson = location.hash.match(/^#practice=([a-z0-9-]+)$/)?.[1];
if (lesson && practice && Object.hasOwn(practice.guides, lesson)) {
  const [scenario, mode] = practice.guides[lesson];
  fill({ ...presets[scenario].config, ...practice.settings });
  $("mode").value = mode;
  $("practice-note").hidden = false;
  $("practice-back").href = "./guides/" + lesson + "/";
  $("language").hash = location.hash;
  toggleForm(true);
  validate();
}
