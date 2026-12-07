/* Weekly usage bars. A week with missing data is drawn as a solid bar (confirmed) plus a hatched band up to what is possible:
   missing data is a range, never a zero. Shared by the first page and the review. */
function usageChart(history, { threshold, total, people = "people", dark = false, weeks = 0, width = 380 } = {}) {
  const NS = "http://www.w3.org/2000/svg";
  const el = (t, a = {}, text) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };
  const n = Math.max(history.length, weeks), W = width, H = 190, L = 8, R = threshold ? 64 : 8, T = 22, B = 26;
  const max = Math.max(total || 0, ...history.map(w => w.possible ?? w.confirmed), threshold || 0) || 1;
  const y = v => T + (H - T - B) * (1 - v / max), slot = (W - L - R) / n, bw = Math.min(34, slot * .56);
  const c = dark ? { bar: "#D8E2F0", hatch: "#D8E2F0", text: "#93A3B8", strong: "#FFFFFF", rule: "#2A3850", target: "#F2C14E", future: "#22304A" }
                 : { bar: "#16212E", hatch: "#16212E", text: "#5A6573", strong: "#16212E", rule: "#DCE1E7", target: "#B25E09", future: "#EBEEF2" };
  const id = "h" + Math.random().toString(36).slice(2, 8);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "uchart", role: "img",
    "aria-label": `Active ${people} per week: ` + history.map(w => `week ${w.week} ${w.complete ? w.confirmed : w.confirmed + " to " + w.possible} of ${w.total}`).join(", ") + (threshold ? `. Target ${threshold}.` : "") });
  const defs = el("defs"); const pat = el("pattern", { id, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  pat.append(el("rect", { width: 6, height: 6, fill: "none" }), el("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: c.hatch, "stroke-width": 2.2, opacity: .55 }));
  defs.append(pat); svg.append(defs);
  svg.append(el("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: c.rule }));
  for (let i = 0; i < n; i++) {
    const w = history[i], x = L + slot * i + (slot - bw) / 2, cx = x + bw / 2;
    svg.append(el("text", { x: cx, y: H - 8, "text-anchor": "middle", fill: c.text, "font-size": 11 }, `W${i + 1}`));
    if (!w) { svg.append(el("rect", { x, y: y(max) , width: bw, height: y(0) - y(max), fill: "none", stroke: c.future, "stroke-dasharray": "3 3", rx: 2 })); continue; }
    const top = w.complete ? w.confirmed : w.possible;
    svg.append(el("rect", { x, y: y(w.confirmed), width: bw, height: y(0) - y(w.confirmed), fill: c.bar, rx: 2 }));
    if (!w.complete && w.possible > w.confirmed)
      svg.append(el("rect", { x: x + .75, y: y(w.possible), width: bw - 1.5, height: y(w.confirmed) - y(w.possible), fill: `url(#${id})`, stroke: c.hatch, "stroke-width": 1.2, "stroke-dasharray": "3 2", rx: 2 }));
    svg.append(el("text", { x: cx, y: y(top) - 6, "text-anchor": "middle", fill: c.strong, "font-size": 12, "font-weight": 600 }, w.complete ? String(w.confirmed) : `${w.confirmed}–${w.possible}`));
  }
  if (threshold) {
    svg.append(el("line", { x1: L, x2: W - R, y1: y(threshold), y2: y(threshold), stroke: c.target, "stroke-width": 1.4, "stroke-dasharray": "5 4" }));
    svg.append(el("text", { x: W - R + 8, y: y(threshold) + 4, "text-anchor": "start", fill: c.target, "font-size": 11.5, "font-weight": 600 }, `Target ${threshold}`));
  }
  return svg;
}

/* The pilot so far: the three checks for each week, empty cells for weeks still to come, and the decision date at the end. */
function pilotTimeline(tl, { current } = {}) {
  const NAMES = { used: "Usage", worked: "Results", approved: "Buyer approval" };
  const TONE = { "on track": "good", "unclear": "warn", "at risk": "bad", "missing": "none" };
  const WORD = { "on track": "on track", "unclear": "unclear", "at risk": "at risk", "missing": "no evidence yet" };
  const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], end = new Date(tl.ends + "T12:00:00");
  const box = mk("div", "timeline"); box.style.setProperty("--cols", tl.total);
  box.append(mk("span", "tl-corner"));
  for (let i = 1; i <= tl.total; i++) { const hd = mk("span", "tl-wk" + (i === current ? " now" : ""), `W${i}`); box.append(hd); }
  box.append(mk("span", "tl-end", `Decision ${end.getDate()} ${MON[end.getMonth()]}`));
  for (const k of ["used", "worked", "approved"]) {
    box.append(mk("span", "tl-name", NAMES[k]));
    for (let i = 1; i <= tl.total; i++) {
      const w = tl.weeks.find(x => x.n === i), s = w && w.proofs[k];
      const cell = mk("span", "tl-cell " + (s ? TONE[s] || "warn" : "future") + (i === current ? " now" : ""));
      cell.title = s ? `Week ${i}: ${NAMES[k].toLowerCase()} ${WORD[s] || s}` : `Week ${i}: not reached yet`;
      cell.setAttribute("aria-label", cell.title);
      box.append(cell);
    }
    box.append(mk("span", "tl-gap"));
  }
  const wrap = mk("div", "tl-wrap"); wrap.append(box);
  const lg = mk("div", "tl-legend");
  for (const [cls, label] of [["good", "On track"], ["warn", "Unclear"], ["bad", "At risk"], ["none", "No evidence yet"], ["future", "Not reached"]]) {
    const s = mk("span"), i = mk("i", "tl-cell " + cls); i.style.height = "12px"; s.append(i, label); lg.append(s);
  }
  wrap.append(lg);
  return wrap;
}
