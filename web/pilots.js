/* Pilots list, built to stay usable at 100+ pilots: triage tabs, search, filters, compact rows,
   and a side panel for the selected pilot. Every row comes from GET /api/pilots, computed from the real reviews. */
const TODAY = new Date(); TODAY.setHours(12, 0, 0, 0);
const S = { o: "good", u: "warn", r: "bad", m: "none" };
const TONE = { Contradicted: "bad", "At risk": "bad", Unproven: "warn", "No evidence": "gray", Confirmed: "good", "Rolled out": "good", Stopped: "gray", Extended: "warn", Starting: "gray", Ended: "gray" };
const MEANS = {
  Contradicted: "Complete data disagrees with what the customer said.",
  "At risk": "A target is missed, and the data is complete.",
  Unproven: "Part of the data is missing, so the claim can't be checked yet.",
  "No evidence": "Nothing in the calls, emails or exports backs the claim.",
  Confirmed: "Every check is on track and backed by a source.",
  "Rolled out": "You signed off a paid rollout.", Stopped: "You signed off stopping the pilot.", Extended: "You signed off an extension.",
  Starting: "Week 1 isn't over yet, so there is nothing to check.",
};
const STATE = { good: "on track", warn: "unclear", bad: "at risk", none: "no evidence yet", future: "not reached yet" };
const RISK = { Contradicted: 0, "At risk": 1, "No evidence": 2, Unproven: 3, Confirmed: 4 };
let PILOTS = [], OWNERS = {};
const initials = n => String(n || "?").split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase();
function load(rows) {
  PILOTS = rows.map(p => ({ ...p, real: p.status !== "starting" && !p.error, firstReview: p.first_review, ended: p.state === "ended",
    ready: p.state === "ready", days: Math.round((new Date(p.ends + "T12:00") - TODAY) / 864e5) }));
  OWNERS = Object.fromEntries(PILOTS.filter(p => p.owner).map(p => [p.owner, p.owner]));
}

/* rendering */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const addDays = (iso, n) => { const x = new Date(iso + "T12:00"); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
const fmt = d => new Date(d + "T12:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const ui = { tab: "needs", q: "", v: "", o: "", sort: "due", sel: null };

function fillOwners() { $("#fo").innerHTML = `<option value="">Anyone</option>` + Object.keys(OWNERS).sort().map(k => `<option value="${esc(k)}">${esc(k)}</option>`).join(""); }
function counts() {
  const c = { needs: 0, ready: 0, quiet: 0, ended: 0, all: PILOTS.length };
  PILOTS.forEach(p => c[p.state]++);
  $$(".tabs button").forEach(b => b.querySelector("b").textContent = c[b.dataset.tab]);
  $("#headline").textContent = !PILOTS.length ? "No pilots yet" : c.needs ? `${c.needs} pilot${c.needs > 1 ? "s" : ""} need${c.needs > 1 ? "" : "s"} you this week` : "Nothing needs you this week";
  const samples = PILOTS.filter(p => p.sample).length;
  $("#samplenote").textContent = samples ? `Includes ${samples} sample pilot${samples > 1 ? "s" : ""}, marked Sample, so you can try a full review before your own first week.` : "";
}
function visible() {
  const q = ui.q.toLowerCase();
  const list = PILOTS.filter(p => (ui.tab === "all" || p.state === ui.tab) && (!ui.v || p.verdict === ui.v) && (!ui.o || p.owner === ui.o)
    && (!q || [p.startup, p.partner, p.ind, p.by, p.owner].join(" ").toLowerCase().includes(q)));
  const by = { due: (a, b) => Math.abs(a.days) - Math.abs(b.days), name: (a, b) => a.startup.localeCompare(b.startup),
    risk: (a, b) => (RISK[a.verdict] ?? 9) - (RISK[b.verdict] ?? 9) || a.days - b.days };
  return list.sort(by[ui.sort]);
}
function dots(p) {
  const cur = p.weeks.length ? p.weeks[p.weeks.length - 1] : "fff";
  S.f = "future";
  return `<span class="dots">${["Used", "Worked", "Buyer"].map((n, k) => `<span title="${n}: ${STATE[S[cur[k]]]}"><i class="c ${S[cur[k]]}"></i><span class="sr">${n}: ${STATE[S[cur[k]]]}.</span></span>`).join("")}</span>`;
}
function due(p) {
  if (p.ended) return `<span class="due">${fmt(p.ends)}<small>ended</small></span>`;
  return `<span class="due ${p.days <= 7 ? "soon" : ""}">${fmt(p.ends)}<small>in ${p.days} days</small></span>`;
}
function renderList() {
  const list = visible();
  if (!list.find(p => p.id === ui.sel)) ui.sel = list[0] && list[0].id;
  $("#rows").innerHTML = list.map(p => `
    <li class="row" role="option" data-id="${p.id}" aria-selected="${p.id === ui.sel}">
      <span class="nm"><b>${esc(p.startup)}</b> <span>at ${esc(p.partner)}</span><span class="wk">${p.ended ? "Ended" : p.decide ? "Decision day" : p.week ? `Week ${p.week} of ${p.len}` : `Starts ${fmt(p.start)}`}</span>${p.sample ? `<span class="smp">Sample</span>` : p.practice ? `<span class="smp">Practice</span>` : ""}</span>
      ${dots(p)}
      <span class="vd"><span class="stamp ${TONE[p.verdict]}-t" title="${MEANS[p.verdict]}">${p.verdict}</span></span>
      ${due(p)}
      <span class="who" title="${esc(p.owner)}">${esc(initials(p.owner))}</span>
    </li>`).join("");
  $("#empty").hidden = list.length > 0;
  $("#count").textContent = list.length;
  renderPeek();
}
function renderPeek() {
  const p = PILOTS.find(x => x.id === ui.sel), el = $("#peek");
  if (!p) { el.innerHTML = ""; return; }
  const track = [["Used", 0], ["Worked", 1], ["Buyer", 2]].map(([n, k]) => `<span>${n}</span>` +
    Array.from({ length: p.len }, (_, w) => `<i class="c ${w < p.weeks.length ? S[p.weeks[w][k]] : "future"}"></i>`).join("")).join("");
  const label = p.ended ? "Open the signed record" : p.ready ? `Sign week ${p.week}` : p.wait ? `Review week ${p.week}` : `Open week ${p.week}`;
  const note = p.ended ? "" : p.ready ? "All checks backed by a source" : p.wait ? `${p.wait} decision${p.wait > 1 ? "s" : ""} waiting` : "Signed. Nothing to do.";
  const add = n => `/week.html?pilot=${encodeURIComponent(p.id)}&week=${n}`;
  const next = !p.sample && p.signed && !p.ended && p.week < p.len;
  const dd = `/decide.html?pilot=${encodeURIComponent(p.id)}`;
  const action = p.decide ? `<a class="btn" href="${dd}">Open decision day</a><span>${p.week >= p.len ? `All ${p.len} weeks are signed.` : `Decision day is here.`} Make the final call.</span>`
    : p.ended && p.closable ? `<a class="btn" href="${dd}">Open the signed record</a><span>${MEANS[p.verdict] || ""}</span>`
    : p.verdict === "Starting" ? `<a class="btn" href="${add(1)}">Add week 1</a><span>Week 1 ends ${fmt(addDays(p.start, 6))}. You can add it early.</span>`
    : next ? `<a class="btn" href="${add(p.week + 1)}">Add week ${p.week + 1}</a><span>Week ${p.week} is signed.</span>`
    : p.real ? `<a class="btn" href="/review.html?pilot=${p.id}">${label}</a><span>${note}</span>`
    : `<span>${esc(p.error || "")}</span>`;
  el.innerHTML = `
    <span class="stamp big ${TONE[p.verdict]}-t">${p.verdict}</span>
    <p class="ind">${esc(p.ind)}</p>
    <h2>${esc(p.startup)}<span>at ${esc(p.partner)}</span></h2>
    <p class="means"><b class="${TONE[p.verdict]}-t">${p.verdict}:</b> ${esc(p.mean || MEANS[p.verdict])}</p>
    ${p.said ? `<p class="said">“${esc(p.said.replace(/\.$/, ""))}”</p><p class="by">${esc(p.by)}</p>
    <p class="shown"><i>Data</i>${esc(p.shown)}</p>` : p.shown ? `<p class="shown"><i>Data</i>${esc(p.shown)}</p>` : `<p class="shown"><i>Next</i>Criteria locked. Add week 1's exports and the agent runs the first review.</p>`}
    <div class="track"><span class="t"><b>${p.ended ? "Ended" : p.week ? `Week ${p.week} of ${p.len}` : `Starts ${fmt(p.start)}`}</b>, decision ${fmt(p.ends)}, owner ${esc(p.owner)}</span>${track}</div>
    <div class="go">${action}</div>`;
}
function select(id, open) {
  const p = PILOTS.find(x => x.id === id);
  if (open || getComputedStyle($("#peek")).display === "none") { if (p.real) location.href = `/review.html?pilot=${p.id}`; else { ui.sel = id; renderList(); } return; }
  ui.sel = id;
  $$(".row").forEach(r => r.setAttribute("aria-selected", r.dataset.id === id));
  renderPeek();
}

$("#rows").addEventListener("click", e => { const r = e.target.closest(".row"); if (r) select(r.dataset.id); });
$("#rows").addEventListener("dblclick", e => { const r = e.target.closest(".row"); if (r) select(r.dataset.id, true); });
$("#rows").addEventListener("keydown", e => {
  const ids = $$(".row").map(r => r.dataset.id), i = ids.indexOf(ui.sel);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); const j = Math.max(0, Math.min(ids.length - 1, i + (e.key === "ArrowDown" ? 1 : -1))); select(ids[j]); $(`.row[data-id="${ids[j]}"]`).scrollIntoView({ block: "nearest" }); }
  if (e.key === "Enter" && ui.sel) select(ui.sel, true);
});
$$(".tabs button").forEach(b => b.addEventListener("click", () => {
  ui.tab = b.dataset.tab; $$(".tabs button").forEach(x => x.setAttribute("aria-selected", x === b)); renderList();
}));
$("#q").addEventListener("input", e => { ui.q = e.target.value.trim(); renderList(); });
$("#fv").addEventListener("change", e => { ui.v = e.target.value; renderList(); });
$("#fo").addEventListener("change", e => { ui.o = e.target.value; renderList(); });
$("#so").addEventListener("change", e => { ui.sort = e.target.value; renderList(); });
addEventListener("keydown", e => { if (e.key === "/" && document.activeElement !== $("#q")) { e.preventDefault(); $("#q").focus(); } });

(async () => {
  try { const r = await fetch("/api/pilots"); if (!r.ok) throw 0; load(await r.json()); }
  catch { $("#empty").textContent = "The pilots couldn't be loaded. Reload the page."; }
  fillOwners(); counts();
  const show = new URLSearchParams(location.search).get("show"), shown = PILOTS.find(p => p.id === show);
  if (shown) ui.tab = shown.state, ui.sel = shown.id;
  else if (!PILOTS.some(p => p.state === "needs")) ui.tab = "all";
  $$(".tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === ui.tab));
  renderList();
  if (shown) { const r = $(`.row[data-id="${shown.id}"]`); r && r.scrollIntoView({ block: "center" }); }
})();
