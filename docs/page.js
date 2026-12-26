const INK = "#0d2747", HOT = "#ff4f18", WHITE = "#ffffff";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const N = DATA.months.length;

// ------------------------------------------------------------------ title: letters follow the calendar, January to December, shaped by average cooling degree-days
{
  const heat = MONTHS.map((_, m) => (DATA.cdd[m] + DATA.cdd[m + 12] + DATA.cdd[m + 24]) / 3), top = Math.max(...heat);
  let m = 0;
  const NOTE = "Letter shapes follow average cooling degree-days by calendar month.";
  $("#titleNote").textContent = NOTE;
  for (const line of ["Energy Baseline", "Regression and", "Savings Measurement"]) {
    const row = document.createElement("div");
    row.className = "line"; row.ariaHidden = "true";
    for (const ch of line) {
      const s = document.createElement("span");
      if (ch === " ") s.className = "gap";
      else {
        const k = m++ % 12;
        s.textContent = ch; s.dataset.m = k;
        s.style.fontVariationSettings = `"YEAR" 1979`;
        setTimeout(() => s.style.fontVariationSettings = `"YEAR" ${Math.round(1979 + 27 * (heat[k] / top) ** 1.15)}`, CALM ? 0 : 300 + m * 35);
        s.onpointerenter = () => { s.classList.add("now"); $("#titleNote").textContent = `${MONTHS[k]}: ${heat[k] < 1 ? "no" : num(heat[k])} cooling degree-days on average.`; };
        s.onpointerleave = () => { s.classList.remove("now"); $("#titleNote").textContent = NOTE; };
      }
      row.append(s);
    }
    $("#title").append(row);
  }
  // the undeformed letters set the size, so the title does not change width while it animates
  const fit = () => {
    const h = $("#title"), wide = l => [...l.children].reduce((a, c) => a + c.getBoundingClientRect().width, 0);
    h.style.fontSize = "100px";
    h.style.fontSize = 100 * h.clientWidth / Math.max(...[...h.children].map(wide)) * .99 + "px";
  };
  document.fonts.ready.then(fit);
  onResize(fit);
}

// ------------------------------------------------------------------ consumption by component
const off = { heat: 0, crowd: 0 };                     // 0 = still there, 1 = removed
function drawStack() {
  const box = $("#stack"), W = box.clientWidth, H = box.clientHeight, small = W < 700;
  box.replaceChildren(); box.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const L = small ? 4 : 0, w = (W - L) / N, y = scale(0, 10500, H - 30, 8), gap = small ? 1.5 : 4;
  for (let i = 0; i < N; i++) {
    const x = L + i * w, b = DATA.base, c = DATA.crowd[i], h = DATA.heat[i], extra = DATA.actual[i] - DATA.fitted[i];
    const block = (from, size, fill, gone) => size > 0 && svg("rect", { x: x + gap / 2, width: w - gap, y: y(from + size) - gone * H * 1.05, height: y(from) - y(from + size), fill, opacity: 1 - gone * .15 }, box);
    block(0, b, INK, 0);
    block(b, c, WHITE, off.crowd);
    block(b + c * (1 - off.crowd), h, HOT, off.heat);
    // recorded consumption, less the removed components
    const real = b + c * (1 - off.crowd) + h * (1 - off.heat) + extra * 1;
    svg("line", { x1: x, x2: x + w, y1: y(real), y2: y(real), stroke: INK, "stroke-width": small ? 2.5 : 4 }, box);
    const hit = svg("rect", { x, width: w, y: 0, height: H - 30, fill: "transparent" }, box);
    hit.onpointermove = e => tip.show(`<b>${MONTHS[+DATA.months[i].slice(5) - 1]} ${DATA.months[i].slice(0, 4)}</b>Consumption ${num(DATA.actual[i])} MWh<br>${num(DATA.pax[i])} passengers<br>Mean temperature ${num(DATA.temp[i], 1)} °C<br>Residual ${pct(extra / DATA.fitted[i])}`, e.clientX, e.clientY);
    hit.onpointerleave = () => tip.hide();
    if (i % 12 === 0) svg("text", { x: x + gap / 2, y: H - 6, "font-weight": 700, text: DATA.months[i].slice(0, 4) }, box);
  }
  const g = svg("g", { opacity: Math.max(0, 1 - off.heat * 3) }, box), peak = 4;
  if (!small) {
    const lx = L + 8.3 * w;
    svg("text", { x: lx, y: 34, "font-weight": 700, text: "Line: total consumption, MWh a month" }, g);
  }
}
const SAY = {
  "00": "Orange is cooling load and white is passenger load. Dark is base load, at the lowest passenger volume with no cooling demand.",
  "10": "Without cooling load, the remaining increase follows passenger volume.",
  "01": "Without passenger load, the remaining variation follows cooling demand.",
  "11": "With both removed, the difference between the line and the base load is the model residual.",
};
let halt = () => {};
function flip(which) {
  const b = $("#" + which), on = b.getAttribute("aria-pressed") !== "true", from = off[which];
  b.setAttribute("aria-pressed", on);
  b.textContent = `${on ? "Restore" : "Remove"} ${which === "heat" ? "cooling" : "passenger"} load`;
  const key = ["heat", "crowd"].map(k => +($("#" + k).getAttribute("aria-pressed") === "true")).join("");
  $("#stackText").textContent = SAY[key];
  tween(800, t => { off[which] = lerp(from, on ? 1 : 0, t); drawStack(); });
}
$("#heat").onclick = () => flip("heat");
$("#crowd").onclick = () => flip("crowd");
$("#stackText").textContent = SAY["00"];

// ------------------------------------------------------------------ one hundred intervals at a time
const METHODS = { ols: "OLS", hac: "Newey-West", ar1: "AR(1) GLS" };
const zip = { m: "ols", batch: 0 };
$("#method").insertAdjacentHTML("beforeend", Object.entries(METHODS).map(([k, n]) => `<label><input type="radio" name="m" value="${k}" ${k === "ols" ? "checked" : ""}><span>${n}</span></label>`).join(""));
function drawZip(grow = 1) {
  const box = $("#zip"), W = box.clientWidth, H = box.clientHeight, x = scale(.15, .75, 6, W - 6);
  const all = DATA.intervals[zip.m], rows = all.slice(zip.batch * 100, zip.batch * 100 + 100), step = (H - 70) / 100;
  box.replaceChildren(); box.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg("line", { x1: x(DATA.truth), x2: x(DATA.truth), y1: 30, y2: H - 34, stroke: INK, "stroke-width": 3 }, box);
  svg("text", { x: x(DATA.truth), y: 20, "text-anchor": "middle", "font-weight": 700, text: "True value 0.45" }, box);
  rows.slice(0, Math.ceil(grow * 100)).forEach(([est, lo, hi], i) => {
    const miss = lo > DATA.truth || hi < DATA.truth, y = 40 + i * step;
    svg("line", { x1: x(Math.max(lo, .15)), x2: x(Math.min(hi, .75)), y1: y, y2: y, stroke: miss ? HOT : "#3f7ea8", "stroke-width": miss ? 4 : 2 }, box);
    if (miss) svg("circle", { cx: x(est), cy: y, r: 4, fill: INK }, box);
  });
  for (const v of [.2, .3, .4, .5, .6, .7]) svg("text", { x: x(v), y: H - 8, "text-anchor": "middle", text: num(v, 1) }, box);
  if (grow < 1) return;
  const missed = rows.filter(r => r[1] > DATA.truth || r[2] < DATA.truth).length;
  $("#tally").textContent = `${missed} of these 100 intervals miss the true value. About 5 would be expected. Coverage over all 2,000 simulations is ${pct(DATA.coverage[zip.m])}.`;
}
$("#method").onchange = e => { zip.m = e.target.value; tween(500, drawZip); };
$("#again").onclick = () => { zip.batch = (zip.batch + 1) % 10; tween(900, drawZip); };

// ------------------------------------------------------------------ detecting a saving
const cdf = z => { const t = 1 / (1 + .2316419 * Math.abs(z)), p = Math.exp(-z * z / 2) * .3989423 * t * (.3193815 + t * (-.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return z > 0 ? 1 - p : p; };
let wait = "6";
$("#wait").insertAdjacentHTML("beforeend", ["3", "6", "12", "24"].map(m => `<label><input type="radio" name="w" value="${m}" ${m === wait ? "checked" : ""}><span>${m === "24" ? "2 years" : m === "12" ? "1 year" : m + " months"}</span></label>`).join(""));
function drawBlur() {
  const s = $("#real").value / 100, sd = DATA.sd[wait], cut = 1.645 * sd, power = 1 - cdf((cut - s) / sd);
  $("#realOut").textContent = pct(s);
  const box = $("#blur"), W = box.clientWidth, H = box.clientHeight, x = scale(-.07, .18, 0, W), y = scale(0, 1.05, H - 46, 46);
  box.replaceChildren(); box.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const bell = (mu, from = -.07) => { let d = `M${x(from)} ${y(0)}`; for (let v = from; v <= .1801; v += .001) d += `L${x(v).toFixed(1)} ${y(Math.exp(-(((v - mu) / sd) ** 2) / 2)).toFixed(1)}`; return d + `L${x(.18)} ${y(0)}Z`; };
  svg("path", { d: bell(s), fill: "#7fb9dd" }, box);
  svg("path", { d: bell(s, cut), fill: HOT }, box);
  svg("path", { d: bell(0), fill: "none", stroke: "var(--ink)", "stroke-width": 3 }, box);
  svg("line", { x1: 0, x2: W, y1: y(0), y2: y(0), stroke: "var(--ink)", "stroke-width": 3 }, box);
  svg("line", { x1: x(cut), x2: x(cut), y1: 26, y2: y(0), stroke: "var(--ink)", "stroke-width": 3, "stroke-dasharray": "2 7", "stroke-linecap": "round" }, box);
  svg("text", { x: x(cut) + 8, y: 34, "font-weight": 700, text: "5% significance" }, box);
  for (const v of [-.05, 0, .05, .1, .15]) svg("text", { x: x(v), y: H - 22, "text-anchor": "middle", text: num(v * 100) + "%" }, box);
  svg("text", { x: W / 2, y: H - 2, "text-anchor": "middle", "font-weight": 700, text: "Estimated saving" }, box);
  $("#proof").textContent = s === 0 ? "With no true saving, 5% of estimates would still be significant." : `A true saving of ${pct(s)} would be detected in ${pct(power, 0)} of cases.`;
}
$("#real").oninput = drawBlur;
$("#wait").onchange = e => { wait = e.target.value; drawBlur(); };

// ------------------------------------------------------------------ diagnostics
$("#tests tbody").innerHTML = DATA.tests.map(([n, v, r]) => `<tr><td><b>${n}</b><br><span>${r[0].toUpperCase() + r.slice(1)}</span></td><td class="r"><b>${num(v, v >= 10 ? 1 : v > .99 && v < 1.6 ? 2 : 3)}</b></td></tr>`).join("");
$("#eq").innerHTML = `ln(electricity) = ${num(DATA.coef.const, 2)} + ${num(DATA.coef.ln_pax, 2)} ln(passengers) + ${num(DATA.coef.cdd, 5)} cooling degree-days. The coefficients used to generate the data are 2.85, 0.45 and 0.0012.`;

const all = () => { drawStack(); drawZip(); drawBlur(); };
all(); onResize(all);
