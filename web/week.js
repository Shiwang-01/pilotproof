/* Add this week: the founder adds the week's exports, calls and emails; they are checked here against the columns
   locked at the start, saved for that week (POST /api/pilots/{id}/weeks/{n}/intake), and the review opens. */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v); else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter(x => x != null && x !== false));
  return el;
}
const d = iso => new Date(iso + "T12:00");
const short = iso => d(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const dayLong = iso => d(iso).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
const dow = iso => d(iso).toLocaleDateString("en-GB", { weekday: "short" });
const addDays = (iso, n) => { const x = d(iso); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
const range = (a, b) => d(a).getMonth() === d(b).getMonth() ? `${d(a).getDate()}–${short(b)}` : `${short(a)} – ${short(b)}`;
const AREA = { used: "Used", worked: "Worked", buyer: "Buyer" };

let P, N, WK;                       // pilot setup, week number, that week's dates
const got = { usage: null, results: null, talk: [] }, remap = {};

/* ---------- sample files for this week (preview only) ---------- */
function sampleUsage() {
  const rows = ["date,store,manager,alerts_sent,alerts_done"];
  for (let i = 0; i < 7; i++) {
    const day = addDays(WK.start, i);
    if (i === 3) continue;                                  // one day missing from the export
    for (let s = 1; s <= 12; s++) {
      const sent = 3 + ((s * 5 + i * 3) % 6), done = s === 4 || s === 9 ? 0 : Math.max(0, sent - ((s + i) % 3));
      rows.push(`${day},PF-${String(s).padStart(2, "0")},m-${String(s).padStart(2, "0")},${sent},${done}`);
    }
  }
  return rows.join("\n");
}
function sampleResults() {
  const rows = ["week_start,store,lines_checked,lines_empty"];
  for (let s = 1; s <= 12; s++) { const c = 900 + s * 37; rows.push(`${WK.start},PF-${String(s).padStart(2, "0")},${c},${Math.round(c * (.062 + (s % 3) * .008))}`); }
  return rows.join("\n");
}
function sampleCall() {
  return `# Weekly call, ${P.startup} pilot at ${P.partner}
# ${dayLong(addDays(WK.start, 4))}
# Participants: ${P.founder}, ${P.champion.name}
${P.founder.split(" ")[0]}: How did the first week go?
${P.champion.name.split(" ")[0]}: Really well, the managers love the alerts.
${P.champion.name.split(" ")[0]}: Two stores were short-staffed, so they didn't get to them every day.
${P.founder.split(" ")[0]}: Has ${P.budget_owner.name.split(" ")[0]} seen anything yet?
${P.champion.name.split(" ")[0]}: Not yet, I'll show him the numbers after week three.`;
}

/* ---------- parsing and checking ---------- */
function parse(text) {
  const rows = text.trim().split(/\r?\n/).map(r => r.split(",").map(x => x.trim()));
  return { head: rows[0], rows: rows.slice(1).filter(r => r.length === rows[0].length) };
}
function checkCsv(k, text, name) {
  const want = P.columns[k], data = parse(text);
  const fields = k === "usage" ? ["who", "when", "use"] : ["when", "top", "bottom"];
  const missing = fields.filter(f => want[f] && !data.head.includes(want[f]));
  const col = c => data.head.indexOf(c);
  const out = { name, text, data, missing, map: { ...want } };
  if (missing.length) return out;
  if (k === "usage") {
    const days = Array.from({ length: 7 }, (_, i) => addDays(WK.start, i));
    const inWeek = data.rows.filter(r => days.includes(r[col(want.when)]));
    out.outside = data.rows.length - inWeek.length;
    out.days = days.map(day => ({ day, rows: inWeek.filter(r => r[col(want.when)] === day).length }));
    out.people = new Set(inWeek.map(r => r[col(want.who)])).size;
    out.active = new Set(inWeek.filter(r => +r[col(want.use)] > 0).map(r => r[col(want.who)])).size;
  } else {
    const inWeek = data.rows.filter(r => r[col(want.when)] >= WK.start && r[col(want.when)] <= WK.end);
    out.found = inWeek.length; out.outside = data.rows.length - inWeek.length;
  }
  return out;
}

/* ---------- head: same strip as the review, this week marked "Adding now" ---------- */
function renderHead() {
  const weeks = P.weeks.length ? P.weeks : P.planned;
  const total = P.length || weeks.length;
  $("#head").replaceChildren(
    h("a", { class: "back", href: `/pilots.html?show=${encodeURIComponent(P.id)}` }, "All pilots"),
    h("div", { class: "hrow" },
      h("div", {},
        h("p", { class: "ind" }, P.product || (P.card && P.card.label) || ""),
        h("h1", {}, `${P.startup} `, h("span", {}, `at ${P.partner}`)),
        h("p", { class: "when" }, `Decision day ${dayLong(P.ends)}`))),
    h("nav", { class: "wstrip", "aria-label": "Weeks", style: `--cols:${total}` }, Array.from({ length: total }, (_, i) => {
      const n = i + 1, start = addDays(P.start, 7 * i), end = addDays(start, 6);
      const cls = "wk" + (n === N ? " now" : "") + (n > N ? " future" : "");
      return h("span", { class: cls, "aria-current": n === N ? "step" : null },
        h("b", {}, `Week ${n}`), h("span", { class: "wd" }, range(start, end)),
        h("span", { class: "ws" }, n === N ? "Adding now" : n < N ? "Signed" : `Starts ${short(start)}`));
    })));
}

/* ---------- main: one box per source, in the order the rail lists them ---------- */
const critText = k => P.criteria.filter(c => c.source === k).map(c => c.text);
function box(k, title, body, status) {
  return h("section", { class: "card src-card", id: `b-${k}` },
    h("div", { class: "st" }, h("h3", {}, title), status),
    body);
}
function tag(text, cls = "") { return h("span", { class: `tag ${cls}` }, text); }
function fileBtns(k, hasFile) {
  return h("span", { class: "acts" },
    h("label", { class: "ghost sm" }, hasFile ? "Replace file" : "Upload CSV",
      h("input", { type: "file", accept: ".csv,text/csv", hidden: true, onchange: e => readFile(e, t => { got[k] = checkCsv(k, t, e.target.files[0].name); render(); }) })),
    hasFile || !P.practice ? null : h("button", { class: "ghost sm", type: "button", onclick: () => { got[k] = checkCsv(k, k === "usage" ? sampleUsage() : sampleResults(), P.columns[k].file); render(); } }, "Use the sample file"));
}
function readFile(e, cb) { const f = e.target.files[0]; if (!f) return; const r = new FileReader(); r.onload = () => cb(String(r.result)); r.readAsText(f); }

function usageBox() {
  const g = got.usage, want = P.columns.usage;
  const proves = h("p", { class: "for" }, "Proves: ", critText("usage").join("; "), ".");
  if (!g) return box("usage", "Usage export", [proves, h("p", { class: "hint" }, `This week's ${want.file}, ${range(WK.start, WK.end)}.`), fileBtns("usage")], tag("Needs a file"));
  if (g.missing.length) return box("usage", "Usage export", [proves, mismatch("usage", g), fileBtns("usage", true)], tag("Check the columns", "warn"));
  const gaps = g.days.filter(x => !x.rows);
  const strip = h("div", { class: "days" }, g.days.map(x => h("span", { class: "day" + (x.rows ? "" : " gap") },
    h("i", { class: "c " + (x.rows ? "good" : "none") }), h("b", {}, dow(x.day)), h("small", {}, String(d(x.day).getDate())))));
  return box("usage", "Usage export", [proves,
    h("p", { class: "ok-line" }, `${g.name} matches the columns you confirmed on ${short(P.locked.date)}: `, h("code", {}, want.who), ", ", h("code", {}, want.when), ", ", h("code", {}, want.use), "."),
    strip,
    h("p", { class: "key-line" }, h("span", {}, h("i", { class: "c good" }), "Rows that day"), h("span", {}, h("i", { class: "c none" }), "No rows")),
    h("p", { class: "facts" }, `${g.people} of ${P.n} ${P.vocab.people} appear this week.`,
      g.outside ? ` ${g.outside} rows from other weeks are ignored.` : ""),
    gaps.length ? h("p", { class: "gapnote" }, `No rows for ${gaps.map(x => `${dow(x.day)} ${short(x.day)}`).join(" and ")}. The review will show a range for ${gaps.length > 1 ? "those days" : "that day"}, never a zero. If the rows turn up later, add them and the review updates.`) : null,
    fileBtns("usage", true)], gaps.length ? tag(`${7 - gaps.length} of 7 days`, "warn") : tag("Checked", "ok"));
}
function resultsBox() {
  const g = got.results, want = P.columns.results;
  const proves = h("p", { class: "for" }, "Proves: ", critText("results").join("; "), ".");
  if (!g) return box("results", "Results export", [proves, h("p", { class: "hint" }, `The ${want.file} rows for the week of ${short(WK.start)}.`), fileBtns("results")], tag("Needs a file"));
  if (g.missing.length) return box("results", "Results export", [proves, mismatch("results", g), fileBtns("results", true)], tag("Check the columns", "warn"));
  return box("results", "Results export", [proves,
    h("p", { class: "ok-line" }, `${g.name} matches the columns you confirmed: result = `, h("code", {}, want.top), want.bottom ? [" ÷ ", h("code", {}, want.bottom)] : "", "."),
    g.found ? h("p", { class: "facts" }, `Found ${g.found} rows for the week of ${short(WK.start)}.${g.outside ? ` ${g.outside} rows from other weeks are ignored.` : ""}`)
      : h("p", { class: "gapnote" }, `No rows for the week of ${short(WK.start)}. Without them the Worked check stays unclear this week.`),
    fileBtns("results", true)], g.found ? tag("Checked", "ok") : tag("No rows this week", "warn"));
}
function mismatch(k, g) {
  return h("div", { class: "mismatch" },
    h("p", {}, `This file has no ${g.missing.map(f => `“${P.columns[k][f]}”`).join(" or ")} column, which you confirmed when you started. Pick the column that means the same, or upload the right file.`),
    h("div", { class: "fields" }, g.missing.map(f => h("label", {}, P.columns[k][f], " is now ",
      h("select", { onchange: e => { P.columns[k][f] = e.target.value; (remap[k] = remap[k] || {})[f] = e.target.value; got[k] = checkCsv(k, g.text, g.name); render(); } },
        h("option", { value: "" }, "Pick a column"), g.data.head.map(c => h("option", {}, c)))))));
}
function talkBox() {
  const buyer = P.budget_owner.name, first = buyer.split(" ")[0];
  const mentions = got.talk.some(t => t.text.includes(buyer + ":") || new RegExp(`^From: ${buyer}`, "m").test(t.text));
  const list = got.talk.length ? h("ul", { class: "talk" }, got.talk.map((t, i) => h("li", {},
    h("b", {}, t.title), h("span", {}, `${t.lines} lines`),
    h("button", { class: "linkbtn", type: "button", onclick: () => { got.talk.splice(i, 1); render(); } }, "Remove")))) : null;
  return box("talk", "Calls and emails", [
    h("p", { class: "for" }, "Proves: what the customer and the budget owner say. Every quote in the review points back to a line here."),
    list,
    h("details", { class: "paste" }, h("summary", {}, "Paste a call or email"),
      h("textarea", { id: "pastebox", rows: 6, placeholder: `Paste notes or a transcript. Start lines with the speaker's name, like “${P.champion.name.split(" ")[0]}: …”` }),
      h("button", { class: "ghost sm", type: "button", onclick: () => { const t = $("#pastebox").value.trim(); if (t) { addTalk(t, "Pasted notes"); render(); } } }, "Add it")),
    h("p", { class: "acts" },
      h("label", { class: "ghost sm" }, "Upload files", h("input", { type: "file", accept: ".txt,.md,.eml", multiple: true, hidden: true,
        onchange: e => { let left = e.target.files.length; [...e.target.files].forEach(f => { const r = new FileReader(); r.onload = () => { addTalk(String(r.result), f.name); if (!--left) render(); }; r.readAsText(f); }); } })),
      got.talk.length || !P.practice ? null : h("button", { class: "ghost sm", type: "button", onclick: () => { addTalk(sampleCall(), null); render(); } }, "Use a sample call")),
    mentions ? null : h("p", { class: "hint" }, `Optional, but nothing from ${first} yet: the Buyer check stays at “no evidence” until ${first}'s own words appear in a call or email.`)],
    got.talk.length ? tag(`${got.talk.length} added`, "ok") : tag("Optional"));
}
function addTalk(text, name) {
  const head = text.split(/\r?\n/).filter(l => l.startsWith("#")).map(l => l.replace(/^#\s*/, ""));
  got.talk.push({ text, name, title: name || head[0] || "Notes", lines: text.split(/\r?\n/).filter(l => l.trim() && !l.startsWith("#")).length });
}

function ready() {
  const need = ["usage", "results"].filter(k => P.columns[k]);
  return need.every(k => got[k] && !got[k].missing.length);
}
const early = () => new Date().toISOString().slice(0, 10) <= WK.end;
function runBox() {
  const ok = ready();
  return h("section", { class: "card run", id: "b-run" },
    h("h3", {}, `Run the week ${N} review`),
    h("p", { class: "for" }, `The agent checks every claim in the calls and emails against the exports, for each thing you agreed. It takes about 20 seconds. Nothing reaches ${P.champion.name.split(" ")[0]} until you sign.`),
    early() ? h("p", { class: "gapnote" }, `Week ${N} isn't over yet: it ends ${dayLong(WK.end)}. You can run it now; it covers the days in your files, and you can add the rest later.`) : null,
    h("div", { class: "runrow" },
      h("button", { class: "btn", type: "button", id: "run", disabled: ok ? null : true, onclick: run }, `Run the week ${N} review`),
      h("span", { class: "why", id: "runnote" }, ok ? "" : "Add the exports above first.")),
    h("ol", { class: "steps", id: "runsteps", hidden: true }));
}
async function run() {
  const files = [...["usage", "results"].filter(k => got[k]).map(k => ({ kind: k, name: got[k].name, text: got[k].text })),
    ...got.talk.map(t => ({ kind: "talk", name: t.name, text: t.text }))];
  const steps = [`Saving ${files.length} file${files.length > 1 ? "s" : ""} for week ${N}`, `Checking ${P.criteria.length} criteria against the data`, "Finding claims in the calls and emails", "Writing the findings"];
  const ol = $("#runsteps"); ol.hidden = false; $("#run").disabled = true; $("#runnote").textContent = "";
  ol.replaceChildren(...steps.map(s => h("li", {}, s)));
  try {
    const r = await fetch(`/api/pilots/${encodeURIComponent(P.id)}/weeks/${N}/intake`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ files, columns: remap }) });
    const out = await r.json();
    if (!r.ok) throw new Error(out.detail || "Saving failed.");
    ol.children[0].classList.add("done");
    let i = 1; const tick = setInterval(() => { if (i < steps.length - 1) ol.children[i++].classList.add("done"); }, 4000);
    const w = await fetch(`/api/pilots/${encodeURIComponent(P.id)}/weeks/${N}`);   // runs the agent; the review then opens instantly
    clearInterval(tick);
    if (!w.ok) throw new Error("The files are saved, but the review couldn't run. Open it from your pilots to try again.");
    [...ol.children].forEach(li => li.classList.add("done"));
    location.href = out.review;
  } catch (e) {
    $("#runnote").textContent = e.message; $("#run").disabled = false;
  }
}

/* ---------- rail: same checklist and agreed card as the review ---------- */
function renderRail() {
  const items = [
    P.columns.usage && { k: "usage", text: "Usage export", done: got.usage && !got.usage.missing.length },
    P.columns.results && { k: "results", text: "Results export", done: got.results && !got.results.missing.length },
    { k: "talk", text: "Calls and emails (optional)", done: got.talk.length > 0 },
    { k: "run", text: "Run the review", done: false },
  ].filter(Boolean);
  const n = items.filter(i => i.done).length;
  $("#rail").replaceChildren(
    h("section", { class: "card todo" },
      h("button", { class: "sheet-toggle", type: "button", "aria-expanded": String($("#rail").classList.contains("open")), onclick: e => { const o = $("#rail").classList.toggle("open"); e.currentTarget.setAttribute("aria-expanded", o); } },
        h("span", { class: "ctop" }, h("h2", {}, `To run week ${N}`), h("span", { class: "count" }, `${n} of ${items.length} done`)),
        h("span", { class: "bar" }, h("i", { style: `width:${Math.round(n / items.length * 100)}%` }))),
      h("ol", {}, items.map(t => h("li", { class: t.done ? "ok" : "" }, h("button", { type: "button", onclick: () => { $("#rail").classList.remove("open"); $(`#b-${t.k}`).scrollIntoView({ behavior: "smooth", block: "center" }); } },
        h("span", { class: "tick", "aria-hidden": "true" }), h("span", { class: "tt" }, t.text), h("span", { class: "sr" }, t.done ? "Done." : "Not done."))))),
      h("p", { class: "cnote" }, `Week ${N} is ${range(WK.start, WK.end)}. You can add it from ${dayLong(addDays(WK.end, 1))}.`)),
    h("section", { class: "card agreed" },
      h("h2", {}, "What you agreed"),
      h("p", { class: "cnote" }, `Locked ${short(P.locked.date)} by ${P.locked.by.join(" and ")}.`),
      h("dl", { class: "people" }, h("dt", {}, "Champion"), h("dd", {}, [P.champion.name, P.champion.role].filter(Boolean).join(", ")),
        h("dt", {}, "Budget owner"), h("dd", {}, [P.budget_owner.name, P.budget_owner.role].filter(Boolean).join(", "))),
      h("ol", {}, P.criteria.map(c => h("li", {}, h("span", { class: "pill none" }, AREA[c.proof] || c.proof),
        h("div", {}, h("p", { class: "ct" }, c.text), h("p", { class: "cs" }, "Not checked yet")))))));
}

function render() {
  $("#main").replaceChildren(
    h("div", { class: "intro" }, h("h2", {}, `Add week ${N}`),
      h("p", {}, `${range(WK.start, WK.end)}. Add what happened this week. The agent checks it against what you agreed, then opens the review.`)),
    P.columns.usage ? usageBox() : null,
    P.columns.results ? resultsBox() : null,
    talkBox(),
    runBox());
  renderRail();
}

(async function boot() {
  const q = new URLSearchParams(location.search);
  try {
    const r = await fetch(`/api/pilots/${encodeURIComponent(q.get("pilot") || "")}/setup`);
    if (!r.ok) throw new Error();
    P = await r.json();
  } catch { $("#loading").textContent = "This pilot couldn't be found. Go back to your pilots."; return; }
  P.columns = P.columns || {};
  const weeks = P.planned || P.weeks;
  N = Math.min(Math.max(+q.get("week") || P.weeks.length + 1, 1), weeks.length);
  WK = (P.planned || P.weeks).find(w => w.n === N);
  document.title = `${P.partner}, add week ${N} – PilotProof`;
  renderHead(); render();
  $("#loading").hidden = true; $("#intake").hidden = false;
})();
