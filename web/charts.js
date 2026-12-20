const blue = "#225ae5",
  green = "#078672",
  gray = "#60718b";
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const clamp = (v, low, high) => Math.max(low, Math.min(high, v));

function add(parent, tag, attrs, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs))
    node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  parent.append(node);
  return node;
}

// Round bounds outward and leave a little space above and below the line.
function ticks(data, bars, integers) {
  const lo = bars ? 0 : Math.min(...data),
    hi = Math.max(...data);
  const span = hi - lo || hi * 0.1 || 1;
  const raw = Math.max(span / 4, integers ? 1 : 0.1);
  const scale = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].find((n) => n * scale >= raw) * scale;
  const start = Math.max(0, Math.floor((lo - span * 0.05) / step));
  const end = Math.max(
    start + 1,
    Math.ceil((hi + (bars ? 0 : span * 0.05)) / step),
  );
  return Array.from({ length: end - start + 1 }, (_, i) => (start + i) * step);
}

export function drawTrend(container, result, metric, lang) {
  container.replaceChildren();
  const ja = lang === "ja";
  const { metrics, config } = result;
  const salary = metric === "salary",
    share = metric === "female_share";
  const man = salary && ja && config.currency === "JPY";
  const count = !salary && !share && metric !== "engagement";
  const unit = salary
    ? man
      ? "万円"
      : " " + config.currency
    : share
      ? "%"
      : ja
        ? count
          ? "人"
          : "点"
        : "";
  const values = metrics.map((row) =>
    row[metric] == null
      ? null
      : (row[metric] * (share ? 100 : 1)) / (man ? 10000 : 1),
  );
  const data = values.filter(Number.isFinite);
  if (!data.length) {
    container.textContent = ja
      ? "対象データがありません。"
      : "No observations.";
    return;
  }
  const dates = metrics.map((m) => {
    const [year, month] = m.base_date.split("-");
    return [year, ja ? Number(month) + "月" : months[month - 1]];
  });
  const last = values.length - 1;
  const bars =
    !last || ["hires", "exits", "transfers", "promotions"].includes(metric);
  const axis = ticks(data, bars, count);
  const width = Math.max(container.clientWidth, 220),
    height = 256,
    top = 15,
    bottom = 213;
  const svg = add(container, "svg", {
    width: "100%",
    height,
    viewBox: "0 0 " + width + " " + height,
    fill: gray,
    "font-size": 12,
    role: "slider",
    tabindex: 0,
    "aria-label": ja ? "月別推移" : "Monthly trend",
    "aria-valuemin": 1,
    "aria-valuemax": last + 1,
  });
  svg.style.display = "block";
  const left =
    Math.ceil(
      Math.max(...axis.map((v) => (number.format(v) + unit).length)) * 7.5,
    ) + 18;
  const right = width - 19,
    spacing = (right - left) / (last + Number(bars));
  const x = (i) => left + spacing * (i + (bars ? 0.5 : 0));
  const y = (value) =>
    bottom - ((value - axis[0]) / (axis.at(-1) - axis[0])) * (bottom - top);
  for (const value of axis) {
    add(svg, "line", {
      x1: left,
      x2: right,
      y1: y(value),
      y2: y(value),
      stroke: "#e4eaf2",
      "stroke-dasharray": "4 4",
    });
    add(
      svg,
      "text",
      { x: left - 10, y: y(value) + 4, "text-anchor": "end" },
      number.format(value) + unit,
    );
  }
  const marks = Math.min(last, Math.max(1, Math.floor((right - left) / 42)));
  let previous;
  for (let k = 0; k <= marks; k++) {
    const i = marks ? Math.round((last * k) / marks) : 0;
    const [year, month] = dates[i];
    add(
      svg,
      "text",
      { x: x(i), y: bottom + 19, "text-anchor": "middle" },
      month,
    );
    if (year !== previous && dates[0][0] !== dates[last][0])
      add(
        svg,
        "text",
        { x: x(i), y: bottom + 35, "text-anchor": "middle", "font-size": 11 },
        year,
      );
    previous = year;
  }
  if (bars) {
    const w = Math.min(50, spacing * 0.58);
    values.forEach((v, i) => {
      if (v != null)
        add(svg, "rect", {
          x: x(i) - w / 2,
          y: y(v),
          width: w,
          height: bottom - y(v),
          rx: Math.min(3, w / 3),
          fill: metric === "hires" ? green : blue,
        });
    });
  } else {
    const gradient = add(add(svg, "defs", {}), "linearGradient", {
      id: "trend-fill",
      x2: "0%",
      y2: "100%",
    });
    add(gradient, "stop", {
      offset: 0,
      "stop-color": blue,
      "stop-opacity": 0.16,
    });
    add(gradient, "stop", {
      offset: 1,
      "stop-color": blue,
      "stop-opacity": 0.01,
    });
    let path = "",
      start;
    values.forEach((v, i) => {
      if (v == null) return;
      if (!path) start = i;
      path += (path ? " L" : "M") + x(i) + " " + y(v);
      if (values[i + 1] == null) {
        add(svg, "path", {
          d: path + " V" + bottom + " H" + x(start) + " Z",
          fill: "url(#trend-fill)",
        });
        add(svg, "path", {
          d: path,
          fill: "none",
          stroke: blue,
          "stroke-width": 3,
          "stroke-linejoin": "round",
        });
        path = "";
      }
    });
    values.forEach((v, i) => {
      if (v != null)
        add(svg, "circle", {
          cx: x(i),
          cy: y(v),
          r: i === last ? 4.5 : Math.min(3.5, spacing / 3),
          fill: i === last ? blue : "white",
          stroke: blue,
          "stroke-width": 2,
        });
    });
  }

  const hover = add(svg, "g", { "pointer-events": "none" });
  const guide = add(hover, "line", {
    y1: top,
    y2: bottom,
    stroke: gray,
    "stroke-dasharray": "3 3",
  });
  const bg = add(hover, "rect", { height: 30, fill: "#172b49", rx: 6 });
  const label = add(hover, "text", { fill: "white", "text-anchor": "middle" });
  let selected = last;
  function show(i) {
    selected = clamp(i, 0, last);
    const [year, month] = dates[selected],
      v = values[selected];
    const date = ja ? year + "年" + month : month + " " + year;
    label.textContent =
      date + " · " + (v == null ? "—" : number.format(v) + unit);
    svg.setAttribute("aria-valuenow", selected + 1);
    svg.setAttribute("aria-valuetext", label.textContent);
    hover.setAttribute("visibility", "visible");
    const w = label.getComputedTextLength() + 22;
    const cx = clamp(x(selected), w / 2, width - w / 2),
      cy = v == null || y(v) > 54 ? 8 : bottom - 38;
    guide.setAttribute("x1", x(selected));
    guide.setAttribute("x2", x(selected));
    bg.setAttribute("width", w);
    bg.setAttribute("x", cx - w / 2);
    bg.setAttribute("y", cy);
    label.setAttribute("x", cx);
    label.setAttribute("y", cy + 19);
  }
  const hide = () => hover.setAttribute("visibility", "hidden");
  const point = (e) => {
    const rect = svg.getBoundingClientRect();
    show(
      Math.round(
        (((e.clientX - rect.left) * width) / rect.width - x(0)) / spacing,
      ),
    );
  };
  show(last);
  hide();
  svg.onpointerdown = svg.onpointermove = point;
  svg.onpointerleave = (e) => {
    if (e.pointerType === "mouse") hide();
  };
  svg.onfocus = () => show(selected);
  svg.onblur = hide;
  svg.onkeydown = (e) => {
    const move = {
      ArrowLeft: selected - 1,
      ArrowRight: selected + 1,
      ArrowUp: selected + 1,
      ArrowDown: selected - 1,
      Home: 0,
      End: last,
    };
    if (e.key === "Escape") hide();
    if (Object.hasOwn(move, e.key)) {
      e.preventDefault();
      show(move[e.key]);
    }
  };
}

export function drawBreakdown(container, result, index, lang) {
  container.replaceChildren();
  const { departments, gender, pay } = result.breakdown[index];
  const ja = lang === "ja";
  const total = result.metrics[index].closing;
  if (!total) {
    container.textContent = ja
      ? "月末の在籍者はいません。"
      : "No employees at month end.";
    return;
  }
  function title(text) {
    const heading = document.createElement("h3");
    heading.textContent = text;
    container.append(heading);
  }
  function counts(label, entries, color) {
    title(label);
    for (const [name, n] of Object.entries(entries)) {
      const row = document.createElement("div"),
        bar = document.createElement("span");
      row.style.cssText =
        "display:grid;grid-template-columns: minmax(0,35%) 1fr auto;align-items:center;gap:12px;margin:8px 0;font-size:13px";
      bar.style.cssText =
        "height:8px;border-radius:4px;background:" +
        color +
        ";width:" +
        (100 * n) / total +
        "%";
      row.append(
        name,
        bar,
        number.format(n) +
          (ja ? "人" : "") +
          " · " +
          ((100 * n) / total).toFixed(1) +
          "%",
      );
      container.append(row);
    }
  }
  counts(
    ja ? "月末の部門別人数" : "Closing headcount by department",
    departments,
    blue,
  );
  counts(ja ? "性別構成" : "Gender mix", gender, green);
  if (!pay.length) return;
  title(
    (ja ? "役職別の年収分布" : "Pay by position") +
      " · " +
      result.config.currency,
  );
  const wrap = document.createElement("div"),
    table = document.createElement("table");
  wrap.className = "scroll";
  const head = table.createTHead().insertRow();
  for (const label of ja
    ? ["役職", "最小", "第1四分位", "中央値", "第3四分位", "最大"]
    : ["Position", "Min", "Q1", "Median", "Q3", "Max"]) {
    const th = document.createElement("th");
    th.textContent = label;
    head.append(th);
  }
  const body = table.createTBody();
  for (const group of pay) {
    const row = body.insertRow();
    row.insertCell().textContent = group.position;
    for (const key of ["min", "q1", "median", "q3", "max"])
      row.insertCell().textContent = number.format(group[key]);
  }
  wrap.append(table);
  container.append(wrap);
}
