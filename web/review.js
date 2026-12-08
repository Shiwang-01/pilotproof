/* PilotProof weekly review (redesign preview). Same API and sign logic as app.js; new layout:
   header with verdict, the pilot so far, one card per finding, decision and signature,
   and a sticky checklist of what is left before you can sign. The agent suggests; only the founder signs. */
const OPENED = Date.now();
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const DAYS = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];

let PID = null, N = null, W = null, PILOT = null, WEEKS = {};   // WEEKS: signed state of every reached week
const state = { flags: {}, decision: null, reason: "" };

/* ---------- helpers ---------- */
function h(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) e.append(k instanceof Node ? k : String(k));
  return e;
}
const d = iso => new Date(iso + "T12:00:00");
const short = iso => `${d(iso).getDate()} ${MONTHS[d(iso).getMonth()].slice(0, 3)}`;
const long = iso => `${d(iso).getDate()} ${MONTHS[d(iso).getMonth()]}`;
const dayLong = iso => `${DAYS[d(iso).getDay()]} ${long(iso)}`;
const range = (a, b) => d(a).getMonth() === d(b).getMonth() ? `${d(a).getDate()}–${d(b).getDate()} ${MONTHS[d(b).getMonth()].slice(0, 3)}` : `${short(a)} – ${short(b)}`;
const fmt = s => s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
const reviewSeconds = () => Math.round((Date.now() - OPENED) / 1000);
const first = name => (name || "").split(" ")[0];
const cap = s => (s || "").charAt(0).toUpperCase() + (s || "").slice(1);
const tone = s => ({ "met": "good", "on track": "good", "agreed": "good", "unclear": "warn", "unverified": "warn" }[s] || "bad");
const PROOF = { "on track": "On track", "unclear": "Unclear", "missing": "No evidence yet", "at risk": "At risk" };
const SQ = { "on track": "good", "unclear": "warn", "at risk": "bad", "missing": "none" };
const AREA = { used: "Used", worked: "Worked", approved: "Buyer" };
const VERDICT = {
  Contradicted: ["bad", "Complete data disagrees with what the customer said."],
  "At risk": ["bad", "A target is missed, and the data is complete."],
  Unproven: ["warn", "Part of the data is missing, so a claim can't be checked yet."],
  "No evidence": ["gray", "Nothing in the calls, emails or exports backs a claim."],
  Confirmed: ["good", "Every check is on track and backed by a source."],
};
const FIND = { conflict: "Contradicted", missed: "At risk", incomplete: "Unproven", missing: "No evidence", unverified: "Not agreed yet" };
const FTONE = { Contradicted: "bad", "At risk": "bad", Unproven: "warn", "No evidence": "gray", "Not agreed yet": "gray" };
const signed = () => W && W.state === "signed";
const sentence1 = t => (t || "").match(/^.*?[.!?](\s|$)/)?.[0].trim() || t;

async function api(path, body) {
  const r = await fetch("/api" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : "Request failed"), { status: r.status, detail: j.detail });
  return j;
}
function verdictOf(p) {
  const t = p.flags.map(f => f.type);
  return t.includes("conflict") ? "Contradicted" : t.includes("missed") ? "At risk" : t.includes("incomplete") ? "Unproven" : (t.includes("missing") || t.includes("unverified")) ? "No evidence"
    : Object.values(p.proofs || {}).some(x => x.status !== "on track") ? "Unproven" : "Confirmed";
}

/* ---------- header ---------- */
function renderHead(p) {
  const pilot = p.pilot, wk = p.week, v = verdictOf(p), [vt, vmean] = VERDICT[v];
  const what = (pilot.card && pilot.card.label || "").split("·").map(s => s.trim()).filter(Boolean).join(", ");
  $("#head").replaceChildren(
    h("a", { class: "back", href: "/pilots.html" }, "All pilots"),
    h("div", { class: "hrow" },
      h("div", {},
        h("p", { class: "ind" }, what),
        h("h1", {}, `${pilot.startup} `, h("span", {}, `at ${pilot.partner}`)),
        h("p", { class: "when" }, `Decision day ${dayLong(pilot.ends)}`)),
      h("div", { class: "verdict" }, h("span", { class: `stamp big ${vt}-t` }, v), h("p", {}, vmean))),
    weekStrip(p));
}
/* every week of the pilot: past weeks open their review and say whether they are signed */
function weekStrip(p) {
  const total = PILOT.len || p.timeline?.total || PILOT.week, wk1 = (p.timeline && p.timeline.weeks[0]) || p.week;
  const dd = PILOT.sample && !PILOT.closable ? null : h("a", { class: "wk dday" + (PILOT.state === "ended" ? " ok" : PILOT.decide ? " next" : " future"), href: `/decide.html?pilot=${encodeURIComponent(PID)}` },
    h("b", {}, "Decision"), h("span", { class: "wd" }, short(PILOT.ends)), h("span", { class: "ws" }, PILOT.state === "ended" ? "Closed" : PILOT.decide ? "Open now" : "Not open yet"));
  return h("nav", { class: "wstrip" + (dd ? " dw" : ""), "aria-label": "Weeks", style: `--cols:${total + (dd ? 1 : 0)}` }, Array.from({ length: total }, (_, i) => {
    const n = i + 1, start = PILOT.planned?.[i]?.start || (() => { const x = d(wk1.start); x.setDate(x.getDate() + 7 * i); return x.toISOString().slice(0, 10); })();
    const end = (() => { const x = d(start); x.setDate(x.getDate() + 6); return x.toISOString().slice(0, 10); })();
    const st = n === N ? (signed() ? "Signed" : "Draft, not signed") : WEEKS[n] === "signed" ? "Signed" : WEEKS[n] ? "Not signed" : `Starts ${short(start)}`;
    const cls = "wk" + (n === N ? " now" : "") + (WEEKS[n] === "signed" || (n === N && signed()) ? " ok" : "") + (n > PILOT.week ? " future" : "");
    const kids = [h("b", {}, "W", h("span", { class: "lg" }, "eek "), n), h("span", { class: "wd" }, range(start, end)), h("span", { class: "ws", id: n === N ? "lockstate" : null }, st)];
    if (n === PILOT.week + 1 && !PILOT.sample && signed() && N === PILOT.week)
      return h("a", { class: cls.replace(" future", " next"), href: `/week.html?pilot=${encodeURIComponent(PID)}&week=${n}` }, kids[0], kids[1], h("span", { class: "ws" }, "Add this week"));
    return n > PILOT.week ? h("span", { class: cls, "aria-disabled": "true" }, kids)
      : h("a", { class: cls, href: `/review.html?pilot=${PID}&week=${n}`, "aria-current": n === N ? "page" : null }, kids);
  }), dd);
}

/* ---------- the pilot so far: same squares and words as the pilots list ---------- */
function timeline(p) {
  const tl = p.timeline; if (!tl) return null;
  const grid = h("div", { class: "tl", style: `--cols:${tl.total}` }, h("span"),
    Array.from({ length: tl.total }, (_, i) => h("span", { class: "tw" + (i + 1 === p.week.n ? " now" : ""), "data-n": `W${i + 1}` }, `Week ${i + 1}`)));
  for (const k of ["used", "worked", "approved"]) {
    grid.append(h("span", { class: "tn" }, AREA[k]));
    for (let i = 1; i <= tl.total; i++) {
      const w = tl.weeks.find(x => x.n === i), s = w && w.proofs[k], word = s ? (PROOF[s] || s).toLowerCase() : "not reached yet";
      grid.append(h("span", { class: "tc", title: `Week ${i}, ${AREA[k].toLowerCase()}: ${word}` }, h("i", { class: "c " + (s ? SQ[s] : "future") }), h("span", { class: "sr" }, `Week ${i}, ${AREA[k]}: ${word}.`)));
    }
  }
  return h("section", { class: "card so-far", "aria-labelledby": "sofar" },
    h("div", { class: "ctop" }, h("h2", { id: "sofar" }, "The pilot so far"), h("span", { class: "decide" }, `Decision ${short(tl.ends)}`)),
    h("p", { class: "cnote" }, "Every week the agent checks three things: is it used, does it work, has the buyer agreed."),
    grid,
    h("div", { class: "key" }, [["good", "On track"], ["warn", "Unclear, data missing"], ["bad", "At risk"], ["none", "No evidence yet"], ["future", "Not reached yet"]]
      .map(([c, t]) => h("span", {}, h("i", { class: "c " + c }), t))));
}

/* ---------- findings ---------- */
function quoteBlock(claim) {
  const said = claim.said || claim.quote, i = said.indexOf(claim.quote);
  const body = i < 0 ? [h("mark", {}, said)] : [said.slice(0, i), h("mark", {}, claim.quote), said.slice(i + claim.quote.length)];
  return h("blockquote", { class: "quote" }, "“", ...body, "”");
}
function srcButton(p, id, line, label) {
  const s = p.sources.find(x => x.id === id) || { folder: "sources" };
  return h("button", { class: "src", type: "button", "data-src": `${s.folder}/${id}`, "data-line": line || "" }, label);
}
function srcLabel(p, id, line) {
  const s = p.sources.find(x => x.id === id);
  const date = (id.match(/\d{4}-\d{2}-\d{2}/) || [])[0];
  const who = s && s.title.match(/with ([^,]+)/), kind = id.startsWith("email") ? "Email from" : "Call with";
  const name = who ? who[1] : (s && s.title.match(/from ([^ ]+ [^ ]+)/) || [])[1];
  return name ? `${kind} ${name}${date ? ", " + short(date) : ""}, line ${line}` : `${id}, line ${line}`;
}
function usageFigure(p) {
  const used = p.criteria.find(c => c.kind === "active_weekly"), res = used ? p.results[used.id] || {} : {};
  const now = p.usage_history.find(w => w.week === p.week.n), ur = p.usage_rows;
  const chart = usageChart(p.usage_history, { threshold: res.threshold, total: now && now.total, people: p.pilot.vocab.people, width: 300 });
  const note = now && !now.complete
    ? `Week ${now.week}: ${now.confirmed} confirmed, up to ${now.possible} of ${now.total}. The hatched part is unknown because data is missing. Missing days never count as zero.`
    : now ? `Week ${now.week}: ${now.confirmed} of ${now.total}. The data is complete.` : "";
  return [h("p", { class: "dcap" }, `Active ${p.pilot.vocab.people} per week`), chart, note && h("p", { class: "qual" }, note),
    ur && h("button", { class: "src", type: "button", "data-open": "usage" }, `${ur.source}, rows ${ur.from}–${ur.to}`)];
}
function dataSide(p, f, c) {
  if (f.proof === "used" && p.usage_history.length) return usageFigure(p);
  if (f.type === "missing" || f.type === "unverified") {
    const b = p.pilot.budget_owner;
    return [h("p", { class: "big-fact" }, f.type === "missing" ? `No call, email or document from ${b.name}.` : `${b.name} hasn't agreed to rollout terms.`),
      h("p", { class: "qual" }, `${b.name}, ${b.role}, holds the budget. ` + (f.mentions && f.mentions.length ? `Named ${f.mentions.length} times by others, never speaking.` : "")),
      f.mentions && f.mentions.length ? h("button", { class: "src", type: "button", "data-open": "mentions", "data-flag": f.id }, "Show every mention") : null];
  }
  const r = p.results[c.id] || {};
  if (c.kind === "rate" && r.value != null)
    return [h("p", { class: "dcap" }, cap(c.short || "Result")), h("p", { class: "big-fact" }, `${r.value}% in week ${p.week.n}`),
      h("p", { class: "qual" }, `Target: ${r.comparison || (r.direction === "below" ? "at most" : "at least")} ${r.threshold}%.` + (r.previous != null ? ` Last week: ${r.previous}%.` : "") + ` From ${r.rows} rows of the results export.`)];
  return [h("p", { class: "big-fact" }, c.display || cap(f.status)), h("p", { class: "qual" }, c.meta || "")];
}
function flagEl(p, f, i, total) {
  const c = p.criteria.find(x => x.id === f.criterion) || {}, n = p.criteria.indexOf(c) + 1;
  const title = f.proof === "approved" ? "Buyer approval" : cap(c.short || AREA[f.proof]);
  const word = FIND[f.type] || cap(f.status);
  const rest = (f.analysis || "").slice(sentence1(f.analysis).length).trim();
  const body = [
    h("div", { class: "fhead" }, h("span", { class: "fno" }, `Finding ${i + 1} of ${total}`), h("h3", {}, title),
      h("span", { class: "crit-ref" }, `${AREA[f.proof]}, criterion ${n}: ${c.text || ""}`), h("span", { class: `stamp ${FTONE[word] || "warn"}-t` }, word)),
    h("div", { class: "vs" },
      h("figure", { class: "said" }, h("span", { class: "lbl" }, "What they said"),
        f.claim ? [quoteBlock(f.claim), h("figcaption", {}, srcButton(p, f.claim.source, f.claim.line, srcLabel(p, f.claim.source, f.claim.line)),
          h("span", { class: "ok" }, f.claim.verified === "exact" ? "Exact quote" : "Quote found on another line, corrected"))]
          : h("p", { class: "none" }, f.type === "missing" ? `Nobody claimed ${first(p.pilot.budget_owner.name)} agreed. ${first(p.pilot.budget_owner.name)} has said nothing at all.` : "No claim on this in the calls or emails.")),
      h("figure", { class: "shown" }, h("span", { class: "lbl" }, "What the data shows"), dataSide(p, f, c))),
    h("div", { class: "agent" }, h("span", { class: "byagent" }, "Agent"),
      h("div", {}, h("p", {}, sentence1(f.analysis)),
        f.weakest ? h("p", { class: "weak" }, h("b", {}, "Weakest point: "), f.weakest, " ",
          f.claim ? srcButton(p, f.claim.source, [f.claim.line, ...(f.limits || []).map(l => l.line)].join(","), "Open the call") : null) : null,
        (rest || f.confidence) ? h("details", {}, h("summary", {}, "Full reasoning"), rest && h("p", {}, rest),
          f.type !== "missing" && f.type !== "unverified" ? h("p", { class: "conf" }, `Confidence: ${cap(f.confidence || "medium")}` +
            (f.confidence === "low" && f.gaps && Object.keys(f.gaps).length ? ", until the missing days arrive." : ".")) : null) : null)),
  ];
  const box = h("div", { class: "reasonbox" },
    h("label", { for: `r-${f.id}` }, `Why you disagree with the agent (included in the update to ${first(p.pilot.champion.name)})`),
    h("textarea", { id: `r-${f.id}`, rows: 2, placeholder: f.type === "missing" ? `${first(p.pilot.budget_owner.name)} approved the pilot budget by phone.` : "The dip is the closure; the site was shut for repairs." }),
    h("label", { for: `m-${f.id}` }, "What would change your mind (saved as next week's check)"),
    h("input", { type: "text", id: `m-${f.id}`, placeholder: "Still no activity there next week" }),
    h("div", { class: "acts" }, h("button", { class: "btn", type: "button", "data-act": "save-override" }, "Save override"), h("button", { class: "ghost", type: "button", "data-act": "cancel" }, "Cancel")));
  body.push(h("div", { class: "decide-row" }, h("span", { class: "q" }, "Your call:"),
    h("div", { class: "acts" }, f.actions.map(a => h("button", { class: a.primary ? "btn" : "ghost", type: "button", "data-act": a.act }, a.label)))), box, h("p", { class: "decided" }));
  const el = h("article", { class: "card flag", id: f.id, "data-flag": f.id }, body);
  el.addEventListener("click", e => {
    const b = e.target.closest("[data-act]"); if (!b || signed()) return;
    const a = b.dataset.act;
    if (a === "override") { box.classList.add("open"); box.querySelector("textarea").focus(); return; }
    if (a === "cancel") { box.classList.remove("open"); return; }
    if (a === "save-override") {
      const ta = box.querySelector("textarea"), r = ta.value.trim(), m = box.querySelector("input").value.trim();
      if (r.length < 8) { ta.focus(); ta.placeholder = "A reason is required to override the agent."; return; }
      box.classList.remove("open"); setFlag(f, { act: "override", reason: r, mind: m }); return;
    }
    setFlag(f, { act: a });
  });
  return el;
}
function pastTense(f, entry) {
  if (entry.act === "override") return "You overrode the agent";
  const a = f.actions.find(x => x.act === entry.act);
  return a ? a.label.replace(/^Ask/, "Asked").replace(/^Keep/, "Kept") : entry.act;
}
function setFlag(f, entry) {
  state.flags[f.id] = entry;
  const el = document.getElementById(f.id); el.classList.add("done");
  const p = el.querySelector(".decided");
  p.replaceChildren(h("b", {}, "Your call: "), [pastTense(f, entry), entry.reason && `Reason: ${entry.reason}`, entry.mind && `Next week's check: ${entry.mind}`]
    .filter(Boolean).map(x => x.replace(/[.!?]+$/, "")).join(". ") + ".");
  if (!signed()) p.append(" ", h("button", { class: "linkbtn", type: "button", onclick: () => { delete state.flags[f.id]; el.classList.remove("done"); refresh(); } }, "Change"));
  refresh();
}

/* ---------- main column ---------- */
function renderMain(p) {
  const champ = p.pilot.champion, flags = p.flags;
  $("#main").replaceChildren(...[
    timeline(p),
    h("h2", { class: "sec" }, flags.length ? `${flags.length} finding${flags.length > 1 ? "s" : ""} to decide` : "No findings this week"),
    flags.length ? null : h("p", { class: "cnote" }, Object.values(p.proofs).every(x => x.status === "on track")
      ? "Every criterion is on track and backed by a source." : "Nothing to decide this week, but not every check is proven yet. The squares above show which."),
    ...flags.map((f, i) => flagEl(p, f, i, flags.length)),
    h("section", { class: "card decision", id: "decision", "aria-labelledby": "dtitle" },
      h("h2", { id: "dtitle" }, "What happens next"),
      h("div", { class: "agent rec" }, h("span", { class: "byagent" }, "Agent recommends"), h("p", {}, p.recommendation.text)),
      h("div", { class: "choices", role: "radiogroup", "aria-label": "Decision" }, p.decisions.map(v =>
        h("label", { class: "choice" + (v === p.recommendation.value ? " rec" : "") }, h("input", { type: "radio", name: "dec", value: v, onchange: () => { state.decision = v; refresh(); } }),
          h("span", {}, v), v === p.recommendation.value ? h("small", {}, "Agent's pick") : null))),
      h("label", { class: "lbl", for: "why" }, `Your reason, sent to ${first(champ.name)} as written`),
      h("textarea", { id: "why", rows: 2, placeholder: flags.length ? "Usage may have fallen, but two days are missing. I'll decide once they arrive." : "Every goal is met and the budget owner agreed in writing.", oninput: e => { state.reason = e.target.value.trim(); refresh(); } }),
      h("div", { class: "witness" },
        h("div", { class: "signbox", id: "sign" },
          h("form", { class: "signrow", id: "signform", onsubmit: signPage },
            h("label", { for: "name", class: "lbl" }, "Sign with your full name"),
            h("div", { class: "row" }, h("input", { type: "text", id: "name", autocomplete: "name", oninput: refresh }),
              h("button", { class: "btn", type: "submit", id: "signbtn", disabled: true }, "Sign and lock"))),
          h("p", { class: "blocker", id: "blocker" }),
          h("div", { class: "signed-as", id: "signedas" }),
          h("p", { class: "record", id: "record" })),
        h("div", { class: "draft", "aria-live": "polite" },
          h("div", { class: "dhead" }, h("span", {}, `Update to ${champ.name}`), h("span", { class: "dstate", id: "lock" }, "Preview")),
          h("div", { class: "body", id: "draftbody" }),
          h("div", { class: "acts" }, h("button", { class: "ghost sm", type: "button", id: "send", disabled: true, onclick: sendUpdate }, "Mark as sent"), h("button", { class: "ghost sm", type: "button", id: "copy", disabled: true, onclick: copyUpdate }, "Copy text")),
          h("p", { class: "sent", id: "sentnote" })))),
    followup(p)].filter(Boolean));
}

/* ---------- rail: what is left, and what was agreed ---------- */
function critText(c) {
  const a = (c.amendments || []).find(x => x.field === "threshold" && c.text.includes(x.to));
  if (!a) return [c.text];
  const i = c.text.indexOf(a.to);
  return [c.text.slice(0, i), h("s", {}, a.from), " ", c.text.slice(i)];
}
function renderRail(p) {
  const items = [
    ...p.flags.map((f, i) => ({ id: `t-${f.id}`, go: f.id, text: `Finding ${i + 1}: ${f.proof === "approved" ? "Buyer approval" : cap((p.criteria.find(c => c.id === f.criterion) || {}).short || AREA[f.proof])}` })),
    { id: "t-dec", go: "decision", text: "Choose what happens next" },
    { id: "t-why", go: "why", text: "Write your reason" },
    { id: "t-sign", go: "sign", text: "Sign" },
  ];
  $("#rail").replaceChildren(
    h("section", { class: "card todo" },
      h("button", { class: "sheet-toggle", type: "button", "aria-expanded": "false", "aria-controls": "rail", onclick: e => { const o = $("#rail").classList.toggle("open"); e.currentTarget.setAttribute("aria-expanded", o); } },
        h("span", { class: "ctop" }, h("h2", { id: "todotitle" }, `To sign week ${p.week.n}`), h("span", { class: "count", id: "todocount" })),
        h("span", { class: "bar" }, h("i", { id: "todobar" }))),
      h("ol", {}, items.map(t => h("li", { id: t.id }, h("button", { type: "button", onclick: () => { $("#rail").classList.remove("open"); const el = document.getElementById(t.go); el && el.scrollIntoView({ behavior: "smooth", block: "center" }); } }, h("span", { class: "tick", "aria-hidden": "true" }), h("span", { class: "tt" }, t.text), h("span", { class: "sr st" }))))),
      h("p", { class: "cnote", id: "todonote" }, "Nothing reaches your customer until you sign.")),
    h("section", { class: "card agreed" },
      h("h2", {}, "What you agreed"),
      h("p", { class: "cnote" }, `Locked ${short(p.pilot.locked.date)} by ${p.pilot.locked.by.join(" and ")}.`),
      h("dl", { class: "people" }, h("dt", {}, "Champion"), h("dd", {}, `${p.pilot.champion.name}, ${p.pilot.champion.role}`),
        h("dt", {}, "Budget owner"), h("dd", {}, `${p.pilot.budget_owner.name}, ${p.pilot.budget_owner.role}`)),
      h("ol", {}, p.criteria.map(c => h("li", {},
        h("span", { class: `pill ${tone(c.status)}` }, AREA[c.proof] || ""),
        h("div", {}, h("p", { class: "ct" }, c.kind === "active_weekly" ? h("button", { class: "src", type: "button", "data-open": "usage" }, ...critText(c)) : critText(c)),
          h("p", { class: `cs ${tone(c.status)}-t` }, c.display),
          (c.amendments || []).map(a => h("p", { class: "amend" }, `Changed ${short(a.date)} by ${a.by}: ${a.reason}`))))))));
}
function updateRail(missingFromServer) {
  const p = W.page, done = {};
  p.flags.forEach(f => done[`t-${f.id}`] = !!state.flags[f.id]);
  done["t-dec"] = !!state.decision; done["t-why"] = state.reason.length >= 8; done["t-sign"] = signed();
  if (signed()) Object.keys(done).forEach(k => done[k] = true);
  const ids = Object.keys(done), n = ids.filter(k => done[k]).length;
  ids.forEach(k => { const li = document.getElementById(k); if (!li) return; li.classList.toggle("ok", done[k]); li.querySelector(".st").textContent = done[k] ? " Done." : " Not done."; });
  $("#todocount").textContent = signed() ? "Done" : `${n} of ${ids.length} done`;
  if (signed()) {
    $("#todotitle").textContent = `Week ${p.week.n} signed`;
    $("#todonote").replaceChildren("Next: ", h("button", { class: "linkbtn", type: "button", onclick: () => { $("#rail").classList.remove("open"); $(".draft").scrollIntoView({ behavior: "smooth", block: "center" }); } }, `send the update to ${first(p.pilot.champion.name)}`), ".");
  }
  $("#todobar").style.width = `${Math.round(n / ids.length * 100)}%`;
}

/* ---------- live preview and sign gate (the server re-checks everything) ---------- */
let pt = null, previewVersion = 0;
function refresh() {
  if (signed()) return;
  updateRail();
  const name = $("#name").value.trim();
  const version = ++previewVersion;
  $("#signbtn").disabled = true;
  clearTimeout(pt);
  pt = setTimeout(async () => {
    try {
      const r = await api(`/pilots/${PID}/weeks/${N}/draft`, { ...state, name });
      if (version !== previewVersion || signed()) return;
      $("#draftbody").textContent = r.draft;
      const missing = r.missing;
      $("#signbtn").disabled = missing.length > 0;
      const later = missing.find(m => m.includes("Sign it after that")), rest = missing.filter(m => m !== later);
      $("#blocker").textContent = later && !rest.length ? later : missing.length ? "Before signing: " + rest.map(m => m[0].toLowerCase() + m.slice(1)).join(", ") + "." + (later ? " " + later : "") : "Ready. Your decisions, the update and the exact sources are locked when you sign.";
      $("#blocker").classList.toggle("block", missing.length > 0);
    } catch (e) { if (version === previewVersion && !signed()) $("#blocker").textContent = e.message; }
  }, 180);
}
async function signPage(e) {
  e.preventDefault();
  if ($("#signbtn").disabled) return;
  $("#signbtn").disabled = true;
  try {
    W = await api(`/pilots/${PID}/weeks/${N}/sign`, { ...state, name: $("#name").value.trim(), review_seconds: reviewSeconds(), digest: W.page.digest });
    render();
  } catch (err) {
    $("#blocker").textContent = err.detail && err.detail.missing ? "Before signing: " + err.detail.missing.join(", ") + "." : err.message;
    refresh();
  }
}
async function sendUpdate() {
  try {
    const r = await api(`/pilots/${PID}/weeks/${N}/send`, {});
    W.sent = [...(W.sent || []), { fingerprint: r.fingerprint, sent_at: Date.now() / 1000 }];
    showSent();
  } catch (e) { $("#sentnote").textContent = e.message; }
}
async function copyUpdate() {
  try { await navigator.clipboard.writeText($("#draftbody").textContent); $("#copy").textContent = "Copied"; }
  catch { $("#copy").textContent = "Select the text to copy"; }
}
function showSent() {
  if (!W.sent || !W.sent.length) return;
  const s = W.sent[W.sent.length - 1], when = new Date(s.sent_at * 1000);
  $("#send").textContent = "Marked as sent"; $("#send").disabled = true;
  $("#sentnote").textContent = `Marked as sent ${when.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}. PilotProof never emails anyone.`;
}
function showSigned() {
  const sig = W.signature, rec = sig.record, p = W.page;
  document.body.classList.add("signed");
  $("#lockstate").textContent = "Signed";
  for (const f of p.flags) if (rec.flags[f.id] && rec.flags[f.id].act) setFlag(f, rec.flags[f.id]);
  $$('input[name="dec"]').forEach(r => { r.checked = r.value === rec.decision; r.disabled = true; });
  $("#why").value = rec.reason; $("#why").readOnly = true;
  $("#draftbody").textContent = W.draft;
  $("#lock").textContent = "Signed text"; $("#lock").classList.add("good-t");
  $("#send").disabled = false; $("#copy").disabled = false;
  $("#signform").style.display = "none"; $("#blocker").style.display = "none";
  $("#signedas").replaceChildren(h("span", { class: "sig" }, rec.name),
    h("span", { class: "sub" }, new Date(sig.signed_at * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })));
  const n = p.sources.length, differ = rec.decision !== rec.agent_recommended;
  $("#record").textContent = `Fingerprint ${sig.fingerprint.slice(0, 12)} covers your decisions, the update and all ${n} sources. ` +
    (differ ? `You decided against the agent's recommendation; your reason is on record. ` : "") + `Review time ${fmt(rec.review_seconds)}.`;
  updateRail();
  showSent();
}

/* ---------- late evidence: a dated follow-up; the signed review never changes ---------- */
function followup(p) {
  const c = W.continuation, champ = first(p.pilot.champion.name);
  const sec = h("section", { class: "card followup", "aria-labelledby": "ftitle" },
    h("h2", { id: "ftitle" }, "Late evidence"),
    h("p", { class: "cnote" }, "A signed review stays locked. A file that arrives later opens a dated follow-up below it."));
  if (!c) {
    const gap = (p.flags.find(f => f.gaps && Object.keys(f.gaps).length) || {}).gaps;
    const site = gap ? Object.keys(gap)[0] : "the";
    sec.append(h("div", { class: "acts" },
      p.pilot.has_late ? h("button", { class: "ghost", type: "button", onclick: () => addEvidence({ demo: true }) }, `Add ${champ}'s missing ${site} days (sample)`) : null,
      h("label", { class: "ghost" }, "Upload a file",
        h("input", { type: "file", accept: ".csv,.txt", hidden: true, onchange: async e => { const f = e.target.files[0]; if (f) addEvidence({ filename: f.name, content: await f.text() }); } }))),
      h("p", { class: "blocker block", id: "everr" }));
    return sec;
  }
  const np = c.page, added = new Date(c.added_on * 1000).toISOString().slice(0, 10);
  const row = (k, v, klass) => [h("dt", {}, k), h("dd", { class: klass }, v)];
  const shortOf = x => (p.criteria.find(cr => cr.id === x.id) || {}).short;
  const changed = c.changes.map(x => ({ k: cap(shortOf(x)) || x.text, b: x.before, n: x.now }));
  const before = W.page;
  sec.append(h("div", { id: "cont" },
    h("h3", {}, `Follow-up, ${dayLong(added)}`),
    h("p", {}, "New evidence: ", c.added.flatMap((s, i) => [i ? ", " : "", h("button", { class: "src", type: "button", "data-src": `${s.folder}/${s.id}` }, s.id)]), ". ",
      c.changes.length ? `${c.changes.length} criteri${c.changes.length === 1 ? "on" : "a"} changed.` : "No criterion changed."),
    h("div", { class: "compare" },
      h("div", {}, h("h4", {}, "As signed"), h("dl", {}, changed.map(x => row(x.k, x.b)), ["used", "worked", "approved"].map(k => row(AREA[k], PROOF[before.proofs[k].status], tone(before.proofs[k].status) + "-t")))),
      h("div", {}, h("h4", {}, "Now"), h("dl", {}, changed.map(x => row(x.k, x.n, x.n.startsWith("Met") ? "good-t" : null)), ["used", "worked", "approved"].map(k => row(AREA[k], PROOF[np.proofs[k].status], tone(np.proofs[k].status) + "-t"))))),
    h("div", { class: "agent rec" }, h("span", { class: "byagent" }, "Agent recommends"), h("p", {}, c.recommendation.text)),
    h("h4", {}, c.question),
    h("div", { class: "choices", role: "radiogroup", "aria-label": "Follow-up decision" }, c.options.map(v =>
      h("label", { class: "choice" }, h("input", { type: "radio", name: "dec2", value: v, onchange: upd2 }), h("span", {}, v)))),
    h("label", { class: "lbl", for: "why2" }, "Your reason"),
    h("textarea", { id: "why2", rows: 2, placeholder: "Usage is fine now, but without the budget owner there is no rollout.", oninput: upd2 }),
    h("form", { class: "signrow", id: "signform2", onsubmit: signCont },
      h("label", { for: "name2", class: "lbl" }, "Sign with your full name"),
      h("div", { class: "row" }, h("input", { type: "text", id: "name2", oninput: upd2 }),
        h("button", { class: "btn", type: "submit", id: "signbtn2", disabled: true }, "Sign follow-up"))),
    h("p", { class: "record", id: "record2" })));
  return sec;
}
function upd2() {
  const dec = $('input[name="dec2"]:checked');
  $("#signbtn2").disabled = !(dec && $("#why2").value.trim().length >= 8 && $("#name2").value.trim().length >= 2);
}
function showCont() {
  const c = W.continuation; if (!c || !c.signature) return;
  const r = c.signature.record;
  $$('input[name="dec2"]').forEach(x => { x.checked = x.value === r.answer; x.disabled = true; });
  $("#why2").value = r.reason; $("#why2").readOnly = true; $("#signform2").style.display = "none";
  $("#record2").textContent = `Signed by ${r.name} on ${new Date(c.signature.signed_at * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}: ${r.answer}. Fingerprint ${c.signature.fingerprint.slice(0, 12)}, linked to the review's fingerprint ${c.signature.parent.slice(0, 12)}.`;
}
async function addEvidence(body) {
  try { W = await api(`/pilots/${PID}/weeks/${N}/evidence`, body); render(); $("#cont") && $("#cont").scrollIntoView({ behavior: "smooth", block: "start" }); }
  catch (e) { $("#everr").textContent = e.message; }
}
async function signCont(e) {
  e.preventDefault(); if ($("#signbtn2").disabled) return;
  try {
    W = await api(`/pilots/${PID}/weeks/${N}/continuation/sign`, { digest: W.continuation.page.digest, answer: $('input[name="dec2"]:checked').value, reason: $("#why2").value.trim(), name: $("#name2").value.trim() });
    render();
  } catch (err) { $("#record2").textContent = err.detail && err.detail.missing ? err.detail.missing.join(", ") : err.message; }
}

/* ---------- drawers: every claim opens its source ---------- */
let lastFocus = null;
function openDrawer(title, ...content) {
  lastFocus = document.activeElement;
  $("#dhead").textContent = title; $("#dcontent").replaceChildren(...content.filter(x => x != null && x !== false));
  document.body.classList.add("drawer-open"); $(".drawer [data-close]").focus();
}
function closeDrawer() { document.body.classList.remove("drawer-open"); lastFocus && lastFocus.focus && lastFocus.focus(); }
function csvTable(text, from, to) {
  if (text.includes('"')) return h("pre", { class: "csvwrap" }, text);
  const lines = text.trim().split(/\r?\n/), head = lines[0].split(",");
  const body = lines.slice(1).map((l, i) => {
    const n = i + 2, inside = from && n >= from && n <= to;
    return h("tr", { class: inside ? "in" : null }, h("td", { class: "ln" }, String(n)), l.split(",").map(v => h("td", {}, v)));
  });
  return h("div", { class: "csvwrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "line"), head.map(x => h("th", {}, x)))), h("tbody", {}, body)));
}
async function openSource(path, hitLines) {
  const [folder, id] = path.split("/");
  const saved = [...W.page.sources, ...(W.continuation?.page.sources || [])].find(s => s.folder === folder && s.id === id);
  const s = saved?.text !== undefined ? saved : await api(`/pilots/${PID}/sources/${folder}/${encodeURIComponent(id)}`);
  const p = W.page, hits = new Set(String(hitLines || "").split(",").filter(Boolean).map(Number));
  if (s.kind === "csv") {
    const ur = p.usage_rows && p.usage_rows.source === id ? p.usage_rows : null;
    openDrawer(id, h("p", { class: "cnote" }, folder === "sources" ? "Exported data, exactly as received. Highlighted rows are the ones this week's numbers come from." : "Received after the review was signed."),
      csvTable(s.text, ur && ur.from, ur && ur.to));
    const r = $(".csvwrap tr.in"); r && r.scrollIntoView({ block: "center" });
    return;
  }
  const raw = s.text.split(/\r?\n/), meta = raw.filter(l => l.startsWith("#")).map(l => l.slice(1).trim());
  const rows = raw.map((l, i) => {
    if (l.startsWith("#") || !l.trim()) return null;
    const m = l.match(/^([^:]{1,40}):\s+(.*)$/);
    return h("div", { class: hits.has(i + 1) ? "hit" : null }, h("span", { class: "ln" }, String(i + 1)), h("span", {}, m ? [h("b", {}, m[1] + ": "), m[2]] : l));
  });
  const f = p.flags.find(f => f.claim && f.claim.source === id && f.limits.length);
  openDrawer(meta[0] || id, h("p", { class: "cnote" }, meta.slice(1).join(". ")), h("div", { class: "transcript" }, rows),
    f ? h("div", { class: "coverage" }, `Line ${f.limits[0].line} limits line ${f.claim.line}: ${f.limits[0].speaker} says “${f.limits[0].quote}”, so the praise on line ${f.claim.line} may only cover part of the picture.`) : null);
  const hit = $(".transcript .hit"); hit && hit.scrollIntoView({ block: "center" });
}
function openUsage() {
  const p = W.page, c = p.criteria.find(x => x.kind === "active_weekly"), r = c && p.results[c.id];
  if (!r) return;
  const citation = r.rows ? r.rows.source + ", rows " + r.rows.from + " to " + r.rows.to : "No base usage rows for this week";
  const gaps = Object.entries(r.per_site).filter(([, v]) => v.missing.length);
  const vb = (p.pilot && p.pilot.vocab) || { person: "person", action: "used it", site: "site" };
  openDrawer(`Usage data, week ${p.week.n}`,
    h("p", { class: "cnote" }, `${citation}. Week ${p.week.n} is ${long(p.week.start)} to ${long(p.week.end)}. Active means a ${vb.person} ${vb.action} at least once that week.`),
    h("table", { class: "tbl" }, h("thead", {}, h("tr", {}, h("th", {}, cap(vb.site)), h("th", { class: "r" }, "Active"), h("th", { class: "r" }, "Open days with data"))),
      h("tbody", {}, Object.entries(r.per_site).map(([s, v]) => h("tr", {}, h("td", {}, s), h("td", { class: "r" }, `${v.active} of ${v.of}` + (v.missing.length ? " confirmed" : "")), h("td", { class: "r" + (v.missing.length ? " gap" : "") }, `${v.covered} of ${v.open_days}`))),
        h("tr", {}, h("td", {}, h("b", {}, `Week ${p.week.n}`)), h("td", { class: "r" }, h("b", {}, r.complete ? `${r.confirmed} of ${r.total}` : `${r.confirmed} confirmed`)), h("td", { class: "r" }, "")))),
    gaps.length ? h("div", { class: "coverage" }, gaps.map(([s, v]) => `${s} has incomplete coverage for ${v.missing.map(long).join(" and ")}` + (v.closed.length ? ` (it was closed on ${v.closed.map(long).join(", ")}, so that day is not counted)` : "") + ". ").join(""),
      `Missing days are not counted as zero. Range for the week: ${r.confirmed} to ${r.possible} of ${r.total}, against a target of ${r.threshold}.`) : null,
    h("h4", {}, "Every week so far"),
    h("table", { class: "tbl" }, h("thead", {}, h("tr", {}, h("th", {}, "Week"), h("th", { class: "r" }, "Active"))),
      h("tbody", {}, r.history.map(w => h("tr", {}, h("td", {}, `${w.week}, ${range(w.start, w.end)}`), h("td", { class: "r" }, w.complete ? `${w.confirmed} of ${w.total}` : `${w.confirmed} to ${w.possible} of ${w.total}`))))),
    r.rows && h("p", {}, h("button", { class: "src", type: "button", "data-src": `sources/${r.rows.source}` }, `Open ${r.rows.source}`)));
}
function openMentions(fid) {
  const f = W.page.flags.find(x => x.id === fid), p = W.page;
  openDrawer(`Where ${first(p.pilot.budget_owner.name)} appears`,
    h("p", { class: "cnote" }, `Every line that names ${p.pilot.budget_owner.name}. None of them is ${first(p.pilot.budget_owner.name)} speaking or writing.`),
    h("ul", { class: "mentions" }, f.mentions.map(m => h("li", {}, m.text, " ", srcButton(p, m.source, m.line, `${m.source}, line ${m.line}`)))));
}
function openTrace() {
  const t = W.page.trace, s = t.summary, rec = W.signature && W.signature.record;
  openDrawer("Run log",
    h("p", { class: "cnote" }, "Every step of the run for this review, in order. Numbers, findings and the recommendation are computed in code. A model only finds quotes and drafts the agent notes, and both are checked."),
    h("ol", { class: "steps" }, t.events.map(e => h("li", {}, h("span", { class: e.warn ? "warn-t" : null }, e.text,
      e.provider && e.provider !== "code" ? h("span", { class: "provider" }, `, ${e.provider}${e.model ? " " + e.model : ""}${e.retried ? ", retried once" : ""}`) : null),
      h("span", { class: "t" }, e.ms ? (e.ms < 1000 ? e.ms + " ms" : (e.ms / 1000).toFixed(1) + " s") : "")))),
    h("p", { class: "totals" }, `Total ${s.ms < 1000 ? s.ms + " ms" : (s.ms / 1000).toFixed(1) + " s"}, ${s.tokens.toLocaleString("en-GB")} tokens, ${s.model_calls} live model calls, ${s.replayed} replayed from cache, ${s.cost_eur == null ? "provider cost unverified" : "model cost €" + s.cost_eur}.`),
    s.offline ? h("p", { class: "totals" }, "Offline rules supplied one or more answers. The steps above show why. Flags, numbers and the recommendation are computed the same way either way.") : null,
    h("p", { class: "totals" }, rec ? `Your review time, measured on this page: ${fmt(rec.review_seconds)} from opening to signing.` : `Your review time so far: ${fmt(reviewSeconds())}. It is saved with your signature.`));
}
document.addEventListener("click", e => {
  const src = e.target.closest("[data-src]"); if (src) { openSource(src.dataset.src, src.dataset.line); return; }
  const o = e.target.closest("[data-open]");
  if (o) { const k = o.dataset.open; if (k === "usage") openUsage(); else if (k === "trace") W && openTrace(); else if (k === "mentions") openMentions(o.dataset.flag); return; }
  if (e.target.closest("[data-close]")) closeDrawer();
});
document.addEventListener("keydown", e => { if (e.key === "Escape") closeDrawer(); });

/* ---------- boot ---------- */
function render() {
  const p = W.page;
  document.title = `${p.pilot.partner}, week ${p.week.n} – PilotProof`;
  document.body.classList.remove("signed");
  $("#resetdemo").hidden = !p.pilot.sample;
  $(".foot span").textContent = (p.pilot.sample ? "Sample pilot, made-up data. " : p.pilot.practice ? "Practice pilot, started from the sample notes. Its weeks can be signed early with sample files. " : "") + "“Mark as sent” only records the update. PilotProof never emails anyone.";
  for (const k in state.flags) delete state.flags[k];
  state.decision = null; state.reason = "";
  renderHead(p); renderMain(p); renderRail(p);
  if (signed()) showSigned(); else refresh();
  showCont();
}
(async function boot() {
  const q = new URLSearchParams(location.search);
  const pilots = await api("/pilots");
  PILOT = q.has("pilot") ? pilots.find(x => x.id === q.get("pilot")) : pilots.find(x => x.week > 0);
  if (!PILOT || !PILOT.week) { location.replace(`/pilots.html${PILOT ? `?show=${encodeURIComponent(PILOT.id)}` : ""}`); return; }
  PID = PILOT.id; N = Math.min(Math.max(Number(q.get("week")) || PILOT.week, 1), PILOT.week);
  W = await api(`/pilots/${PID}/weeks/${N}`);
  await Promise.all(Array.from({ length: PILOT.week }, (_, i) => i + 1).filter(n => n !== N)
    .map(n => api(`/pilots/${PID}/weeks/${n}`).then(r => WEEKS[n] = r.state).catch(() => {})));
  $("#loading").hidden = true; $("#review").hidden = false;
  render();
  $("#resetdemo").addEventListener("click", async () => { await api(`/pilots/${PID}/reset`, {}); location.reload(); });
})().catch(e => { $("#loading").textContent = "Could not load this pilot: " + e.message; });
