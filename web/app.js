/* PilotProof weekly review. Everything shown comes from the API. The agent suggests; only the founder signs. */
const OPENED = Date.now();
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const DAYS = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];

let PID = null, N = null, W = null, PILOT = null;
const state = { flags: {}, decision: null, reason: "" };

/* ---------- small helpers ---------- */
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
const MARK = { "met": "met", "agreed": "met", "on track": "track", "unclear": "unclear", "unverified": "unclear", "not met": "miss", "no evidence": "none" };
const PROOF = { "on track": "On track", "unclear": "Unclear", "missing": "Missing", "at risk": "At risk" };
const AREA = { used: "Usage", worked: "Results", approved: "Buyer approval" };
const signed = () => W && W.state === "signed";
const chip = (status, text) => h("span", { class: "chip " + tone(status) }, text);

async function api(path, body) {
  const r = await fetch("/api" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : "Request failed"), { status: r.status, detail: j.detail });
  return j;
}

/* ---------- left column: the agreement ---------- */
function critText(c) {
  const a = (c.amendments || []).find(x => x.field === "threshold" && c.text.includes(x.to));
  if (!a) return [c.text];
  const i = c.text.indexOf(a.to);
  return [c.text.slice(0, i), h("s", {}, a.from), " ", c.text.slice(i)];
}

function renderLeft(p) {
  const pilot = p.pilot, card = pilot.card || {};
  const what = (card.label || "").split("·").pop().trim();
  const open = c => c.kind === "active_weekly" ? h("button", { class: "open", "data-open": "usage" }, ...critText(c)) : critText(c);
  $("#left").replaceChildren(
    h("h1", {}, pilot.title),
    h("p", { class: "sub" }, [what, `ends ${short(pilot.ends)}`].filter(Boolean).join(", ") + "."),
    h("h2", {}, "Success criteria"),
    h("p", { class: "note" }, `Agreed ${short(pilot.locked.date)} by ${pilot.locked.by[0]} and ${pilot.locked.by[1]}.`),
    h("ol", { class: "criteria" }, p.criteria.map(c => h("li", {},
      h("span", { class: "mark", "data-mark": MARK[c.status] || "none", "aria-hidden": "true" }),
      h("div", { class: "crit" }, h("div", { class: "ctext" }, open(c)), h("div", { class: "meta" }, c.meta),
        (c.amendments || []).map(a => h("p", { class: "amend" }, `Amended ${short(a.date)} by ${a.by}. ${a.reason}`)),
        h("div", { class: "cstatus " + tone(c.status) }, c.display))))),
    h("h2", {}, "Readiness"),
    h("dl", { class: "readiness" }, ["used", "worked", "approved"].map(k => {
      const v = p.proofs[k];
      return h("div", { class: "rrow" }, h("dt", {}, AREA[k]), h("dd", {}, chip(v.status, PROOF[v.status] || v.status), h("p", { class: "why" }, v.why)));
    })));
}

/* ---------- right column: this week's review ---------- */
function quoteBlock(claim) {
  const said = claim.said || claim.quote, i = said.indexOf(claim.quote);
  const body = i < 0 ? [h("mark", { id: "claim" }, said)] : [said.slice(0, i), h("mark", { id: "claim" }, claim.quote), said.slice(i + claim.quote.length)];
  return h("blockquote", { class: "quote" }, "“", ...body, "”");
}

function srcButton(p, id, line, label) {
  const s = p.sources.find(x => x.id === id) || { folder: "sources" };
  return h("button", { class: "open", "data-src": `${s.folder}/${id}`, "data-line": line || "" }, label);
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
  const chart = usageChart(p.usage_history, { threshold: res.threshold, total: now && now.total, people: p.pilot.vocab.people, width: 270 });
  const note = now && !now.complete
    ? `Week ${now.week}: ${now.confirmed} confirmed, up to ${now.possible} of ${now.total}. ${now.possible - now.confirmed} unknown because data is missing.`
    : now ? `Week ${now.week}: ${now.confirmed} of ${now.total}. Data complete.` : "";
  return h("figure", { class: "data" },
    h("p", { class: "dcap" }, `Active ${p.pilot.vocab.people} per week`), chart,
    note && h("p", { class: "qual" }, note),
    ur && h("figcaption", {}, h("button", { class: "open", "data-open": "usage" }, `${ur.source}, rows ${ur.from}–${ur.to}`)));
}

const CONF = { low: "Low", medium: "Medium", high: "High" };

function flagEl(p, f, idx) {
  const c = p.criteria.find(x => x.id === f.criterion) || {}, n = p.criteria.indexOf(c) + 1;
  const title = f.proof === "approved" ? "Buyer approval" : cap(c.short || AREA[f.proof]);
  const statusTxt = f.type === "missing" ? "No evidence" : f.type === "unverified" ? "Not agreed yet" : cap(f.status);
  const kids = [h("header", { class: "fhead" }, h("h3", {}, title), chip(f.status, statusTxt), h("span", { class: "crit-ref" }, `Criterion ${n}`))];
  if (f.claim || (f.proof === "used" && p.usage_history.length)) {
    const verdict = f.type === "conflict" ? ["Contradicted", "by complete data"] : f.status === "unclear" ? ["Unproven", "data incomplete"] : ["Unproven", "not in the data"];
    kids.push(h("div", { class: "evidence " + (f.type === "conflict" ? "bad" : "warn") },
      f.claim ? h("figure", { class: "said" }, h("span", { class: "elabel" }, "Said"), quoteBlock(f.claim),
        h("figcaption", {}, srcButton(p, f.claim.source, f.claim.line, srcLabel(p, f.claim.source, f.claim.line)),
          f.claim.verified === "exact" ? h("span", { class: "verified" }, "Exact quote") : h("span", { class: "verified" }, "Quote found on another line, corrected"))) : h("div"),
      h("div", { class: "vs" }, h("b", {}, verdict[0]), h("span", {}, verdict[1])),
      f.proof === "used" ? h("div", { class: "shown" }, h("span", { class: "elabel" }, "Shown"), usageFigure(p)) : h("div")));
  }
  const agent = [h("p", { class: "analysis" }, f.analysis)];
  if (f.type !== "missing" && f.type !== "unverified") {
    agent.push(h("p", { class: "conf" }, `Confidence: ${CONF[f.confidence] || "Medium"}` +
      (f.confidence === "low" && f.gaps && Object.keys(f.gaps).length ? ", until the missing days arrive." : ".")));
  } else if (f.type === "unverified") {
    agent.push(h("p", { class: "conf" }, `${p.pilot.budget_owner.name} appears in the sources but has not agreed to rollout terms.`));
  } else if (f.mentions && f.mentions.length) {
    agent.push(h("p", { class: "conf" }, `${p.pilot.budget_owner.name} is mentioned ${f.mentions.length} times but never speaks. `,
      h("button", { class: "open", "data-open": "mentions", "data-flag": f.id }, "Show mentions")));
  }
  if (f.weakest) agent.push(h("p", { class: "weak" }, h("b", {}, "Weakest point: "), f.weakest, " ",
    f.claim ? srcButton(p, f.claim.source, [f.claim.line, ...f.limits.map(l => l.line)].join(","), "Open call") : null));
  kids.push(h("div", { class: "agent" }, h("span", { class: "who-label" }, "Agent"), agent));

  const box = h("div", { class: "reasonbox" },
    h("label", { class: "lbl", for: `r-${f.id}` }, `Why you disagree (included in the update to ${first(p.pilot.champion.name)})`),
    h("textarea", { id: `r-${f.id}`, rows: 2, placeholder: f.type === "missing" ? `${first(p.pilot.budget_owner.name)} approved the pilot budget by phone.` : "The dip is the closure; the site was shut for repairs." }),
    h("label", { class: "lbl", for: `m-${f.id}` }, "What would change your mind (saved as next week's check)"),
    h("input", { type: "text", id: `m-${f.id}`, placeholder: "Still no activity there next week" }),
    h("div", { class: "actions" }, h("button", { class: "act primary", "data-act": "save-override" }, "Save override"), h("button", { class: "act", "data-act": "cancel" }, "Cancel")));
  kids.push(h("div", { class: "actions fact" }, f.actions.map(a => h("button", { class: "act" + (a.primary ? " primary" : ""), "data-act": a.act }, a.label))), box, h("p", { class: "decided" }));

  const el = h("article", { class: "flag", id: f.id, "data-flag": f.id }, kids);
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
  if (entry.act === "override") return "Overrode the agent";
  const a = f.actions.find(x => x.act === entry.act);
  return a ? a.label.replace(/^Ask/, "Asked").replace(/^Keep/, "Kept") : entry.act;
}

function setFlag(f, entry) {
  state.flags[f.id] = entry;
  const el = document.getElementById(f.id); el.classList.add("done");
  const p = el.querySelector(".decided");
  p.replaceChildren(h("b", {}, "Your call: "), [pastTense(f, entry), entry.reason && `Reason: ${entry.reason}`, entry.mind && `Next week's check: ${entry.mind}`]
    .filter(Boolean).map(x => x.replace(/[.!?]+$/, "")).join(". ") + ".");
  if (!signed()) p.append(" ", h("button", { class: "open change", type: "button", onclick: () => { delete state.flags[f.id]; el.classList.remove("done"); refresh(); } }, "Change"));
  refresh();
}

function renderRight(p) {
  const champ = p.pilot.champion, wk = p.week, flags = p.flags;
  const sec = $("#right"); sec.setAttribute("aria-label", `Week ${wk.n} review`);
  sec.replaceChildren(
    h("header", { class: "week-head" },
      h("div", {}, h("h1", {}, `Week ${wk.n} review`), h("p", { class: "sub" }, `${range(wk.start, wk.end)}`)),
      h("span", { class: "lockstate", id: "lockstate" }, "Draft")),
    p.timeline && h("figure", { class: "pilot-tl" }, h("figcaption", {}, "The pilot so far"), pilotTimeline(p.timeline, { current: wk.n })),
    h("p", { class: "summary " + (flags.length ? "warn" : "good") }, flags.length
      ? `${flags.length} finding${flags.length > 1 ? "s" : ""} need${flags.length > 1 ? "" : "s"} your decision before you can sign.`
      : "No findings. Every criterion is on track and backed by a source."),
    ...flags.map((f, i) => flagEl(p, f, i)),
    h("section", { class: "decision", "aria-labelledby": "dtitle" },
      h("h2", { id: "dtitle" }, "Decision"),
      h("div", { class: "agent compact" }, h("span", { class: "who-label" }, "Agent"), h("p", {}, p.recommendation.text)),
      h("div", { class: "choices", role: "radiogroup", "aria-label": "Decision" }, p.decisions.map(v =>
        h("label", { class: "choice" }, h("input", { type: "radio", name: "dec", value: v, onchange: () => { state.decision = v; refresh(); } }), h("span", {}, v)))),
      h("label", { class: "lbl", for: "why" }, "Reason (included in the update as written)"),
      h("textarea", { id: "why", rows: 2, placeholder: flags.length ? "Usage may have fallen, but two days are missing. I'll decide once they arrive." : "Every goal is met and the budget owner agreed in writing.", oninput: e => { state.reason = e.target.value.trim(); refresh(); } }),
      h("div", { class: "witness" },
        h("div", { class: "signbox" },
          h("form", { class: "signrow", id: "signform", onsubmit: signPage },
            h("label", { for: "name", class: "lbl" }, "Full name"),
            h("div", { class: "row" },
              h("input", { type: "text", id: "name", autocomplete: "name", oninput: refresh }),
              h("button", { class: "act sign", type: "submit", id: "signbtn", disabled: true }, "Sign and lock"))),
          h("p", { class: "hint block", id: "blocker" }),
          h("div", { class: "signed-as", id: "signedas" }),
          h("p", { class: "record", id: "record" })),
        h("div", { class: "draft", "aria-live": "polite" },
          h("div", { class: "dhead" }, h("span", { class: "to" }, `Update to ${champ.name}`), h("span", { class: "state", id: "lock" }, "Preview")),
          h("div", { class: "body", id: "draftbody" }),
          h("div", { class: "actions" }, h("button", { class: "act", type: "button", id: "send", disabled: true, onclick: sendUpdate }, "Mark as sent"), h("button", { class: "act", type: "button", id: "copy", disabled: true, onclick: copyUpdate }, "Copy text")),
          h("p", { class: "sent", id: "sentnote" })))),
    followup(p));
}

/* ---------- live preview and sign gate (the server re-checks everything) ---------- */
let pt = null, previewVersion = 0;
function refresh() {
  if (signed()) return;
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
      $("#blocker").textContent = missing.length ? "Before signing: " + missing.map(m => m[0].toLowerCase() + m.slice(1)).join(", ") + "." : "Ready. Your decisions, the update and the exact sources are locked when you sign.";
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
  $("#lock").textContent = "Signed text"; $("#lock").className = "state good";
  $("#send").disabled = false; $("#copy").disabled = false;
  $("#signform").style.display = "none"; $("#blocker").style.display = "none";
  $("#signedas").replaceChildren(h("span", { class: "sig" }, rec.name),
    h("span", { class: "sub" }, new Date(sig.signed_at * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })));
  const n = p.sources.length, differ = rec.decision !== rec.agent_recommended;
  $("#record").textContent = `Fingerprint ${sig.fingerprint.slice(0, 12)} covers your decisions, the update and all ${n} sources. ` +
    (differ ? `You decided against the agent's recommendation; your reason is on record. ` : "") + `Review time ${fmt(rec.review_seconds)}.`;
  showSent();
}

/* ---------- follow-up: evidence after signing opens a dated entry; the signed review never changes ---------- */
function followup(p) {
  const c = W.continuation, champ = first(p.pilot.champion.name);
  const sec = h("section", { class: "followup", "aria-labelledby": "ftitle" },
    h("h2", { id: "ftitle" }, "Late evidence"),
    h("p", { class: "note" }, "Signed reviews stay locked. A file that arrives later opens a dated follow-up."));
  if (!c) {
    const gap = (p.flags.find(f => f.gaps && Object.keys(f.gaps).length) || {}).gaps;
    const site = gap ? Object.keys(gap)[0] : "the";
    sec.append(h("div", { class: "actions" },
      p.pilot.has_late ? h("button", { class: "act", type: "button", onclick: () => addEvidence({ demo: true }) }, `Add ${champ}'s missing ${site} days (demo)`) : null,
      h("label", { class: "act upload" }, "Upload a file",
        h("input", { type: "file", accept: ".csv,.txt", onchange: async e => { const f = e.target.files[0]; if (f) addEvidence({ filename: f.name, content: await f.text() }); } }))),
      h("p", { class: "err", id: "everr" }));
    return sec;
  }
  const np = c.page, added = new Date(c.added_on * 1000).toISOString().slice(0, 10);
  const row = (k, v, klass) => [h("dt", {}, k), h("dd", { class: klass }, v)];
  const shortOf = x => (p.criteria.find(cr => cr.id === x.id) || {}).short;
  const changed = c.changes.map(x => ({ k: cap(shortOf(x)) || x.text, b: x.before, n: x.now }));
  const before = W.page;
  sec.append(h("div", { id: "cont", class: "on" },
    h("div", { class: "cont-head" }, h("h3", {}, `Follow-up, ${dayLong(added)}`)),
    h("p", {}, "New evidence: ", c.added.flatMap((s, i) => [i ? ", " : "", h("button", { class: "open", "data-src": `${s.folder}/${s.id}` }, s.id)]), ". ",
      c.changes.length ? `${c.changes.length} criteri${c.changes.length === 1 ? "on" : "a"} changed.` : "No criterion changed."),
    h("div", { class: "compare" },
      h("div", { class: "col" }, h("h4", {}, "As signed"),
        h("dl", { class: "num" }, changed.map(x => row(x.k, x.b)), ["used", "worked", "approved"].map(k => row(AREA[k], PROOF[before.proofs[k].status], tone(before.proofs[k].status))))),
      h("div", { class: "col" }, h("h4", {}, "Now"),
        h("dl", { class: "num" }, changed.map(x => row(x.k, x.n, x.n.startsWith("Met") ? "good" : null)), ["used", "worked", "approved"].map(k => row(AREA[k], PROOF[np.proofs[k].status], tone(np.proofs[k].status)))))),
    h("div", { class: "agent compact" }, h("span", { class: "who-label" }, "Agent"), h("p", {}, c.recommendation.text)),
    h("h4", {}, c.question),
    h("div", { class: "choices", role: "radiogroup", "aria-label": "Follow-up decision" }, c.options.map(v =>
      h("label", { class: "choice" }, h("input", { type: "radio", name: "dec2", value: v, onchange: upd2 }), h("span", {}, v)))),
    h("label", { class: "lbl", for: "why2" }, "Reason"),
    h("textarea", { id: "why2", rows: 2, placeholder: "Usage is fine now, but without the budget owner there is no rollout.", oninput: upd2 }),
    h("form", { class: "signrow", id: "signform2", onsubmit: signCont },
      h("label", { for: "name2", class: "lbl" }, "Full name"),
      h("div", { class: "row" }, h("input", { type: "text", id: "name2", oninput: upd2 }),
        h("button", { class: "act sign", type: "submit", id: "signbtn2", disabled: true }, "Sign follow-up"))),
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
  // Preserve quoted commas and multiline records exactly as supplied.
  if (text.includes('"')) return h("pre", { class: "csvwrap num" }, text);
  const lines = text.trim().split(/\r?\n/), head = lines[0].split(",");
  const body = lines.slice(1).map((l, i) => {
    const n = i + 2, inside = from && n >= from && n <= to;
    return h("tr", { class: inside ? "in" : null, "data-n": n }, h("td", { class: "ln" }, String(n)), l.split(",").map(v => h("td", {}, v)));
  });
  return h("div", { class: "csvwrap" }, h("table", { class: "num" }, h("thead", {}, h("tr", {}, h("th", {}, "line"), head.map(x => h("th", {}, x)))), h("tbody", {}, body)));
}

async function openSource(path, hitLines) {
  const [folder, id] = path.split("/");
  const saved = [...W.page.sources, ...(W.continuation?.page.sources || [])].find(s => s.folder === folder && s.id === id);
  const s = saved?.text !== undefined ? saved : await api(`/pilots/${PID}/sources/${folder}/${encodeURIComponent(id)}`);
  const p = W.page, hits = new Set(String(hitLines || "").split(",").filter(Boolean).map(Number));
  if (s.kind === "csv") {
    const ur = p.usage_rows && p.usage_rows.source === id ? p.usage_rows : null;
    openDrawer(id, h("p", { class: "note sub" }, folder === "sources" ? "Exported data, exactly as received." : "Received after the page was signed."),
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
  openDrawer(meta[0] || id, h("p", { class: "note sub" }, meta.slice(1).join(". ")), h("div", { class: "transcript" }, rows),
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
    h("p", { class: "note sub" }, `${citation}. Week ${p.week.n} is ${long(p.week.start)} to ${long(p.week.end)}. Active means a ${vb.person} ${vb.action} at least once that week.`),
    h("table", { class: "num" }, h("thead", {}, h("tr", {}, h("th", {}, vb.site.charAt(0).toUpperCase() + vb.site.slice(1)), h("th", { class: "r" }, "Active"), h("th", { class: "r" }, "Open days with data"))),
      h("tbody", {}, Object.entries(r.per_site).map(([s, v]) => h("tr", {}, h("td", {}, s), h("td", { class: "r" }, `${v.active} of ${v.of}` + (v.missing.length ? " confirmed" : "")), h("td", { class: "r" + (v.missing.length ? " gap" : "") }, `${v.covered} of ${v.open_days}`))),
        h("tr", {}, h("td", {}, h("b", {}, `Week ${p.week.n}`)), h("td", { class: "r" }, h("b", {}, r.complete ? `${r.confirmed} of ${r.total}` : `${r.confirmed} confirmed`)), h("td", { class: "r" }, "")))),
    gaps.length ? h("div", { class: "coverage" }, gaps.map(([s, v]) => `${s} has incomplete coverage for ${v.missing.map(long).join(" and ")}` + (v.closed.length ? ` (it was closed on ${v.closed.map(long).join(", ")}, so that day is not counted)` : "") + ". ").join(""),
      `Missing days are not counted as zero. Range for the week: ${r.confirmed} to ${r.possible} of ${r.total}, against a target of ${r.threshold}.`) : null,
    h("h4", {}, "Every week so far"),
    h("table", { class: "num" }, h("thead", {}, h("tr", {}, h("th", {}, "Week"), h("th", { class: "r" }, "Active"))),
      h("tbody", {}, r.history.map(w => h("tr", {}, h("td", {}, `${w.week}, ${range(w.start, w.end)}`), h("td", { class: "r" }, w.complete ? `${w.confirmed} of ${w.total}` : `${w.confirmed} to ${w.possible} of ${w.total}`))))),
    h("h4", {}, "The raw rows"),
    r.rows && h("p", {}, h("button", { class: "open", "data-src": `sources/${r.rows.source}` }, `Open ${r.rows.source}`)));
}

function openMentions(fid) {
  const f = W.page.flags.find(x => x.id === fid), p = W.page;
  openDrawer(`Where ${first(p.pilot.budget_owner.name)} appears`,
    h("p", { class: "note sub" }, `Every line that names ${p.pilot.budget_owner.name}. None of them is ${first(p.pilot.budget_owner.name)} speaking or writing.`),
    h("ul", { class: "mentions print" }, f.mentions.map(m => h("li", {}, m.text, " ", srcButton(p, m.source, m.line, `(${m.source}, line ${m.line})`)))));
}

function openTrace() {
  const t = W.page.trace, s = t.summary, rec = W.signature && W.signature.record;
  openDrawer("Run log",
    h("p", { class: "note sub" }, "Every step of the run for this review, in order. Numbers, findings and the recommendation are computed in code. A model only finds quotes and drafts the agent notes, and both are checked."),
    h("ol", { class: "steps" }, t.events.map(e => h("li", {}, h("span", { class: e.warn ? "warn" : null }, e.text,
      e.provider && e.provider !== "code" ? h("span", { class: "provider" }, `· ${e.provider}${e.model ? " " + e.model : ""}${e.retried ? ", retried once" : ""}`) : null),
      h("span", { class: "t" }, e.ms ? (e.ms < 1000 ? e.ms + " ms" : (e.ms / 1000).toFixed(1) + " s") : "")))),
    h("p", { class: "totals num" }, `Total ${s.ms < 1000 ? s.ms + " ms" : (s.ms / 1000).toFixed(1) + " s"} · ${s.tokens.toLocaleString("en-GB")} tokens · ${s.model_calls} live model calls · ${s.replayed} replayed from cache · ${s.cost_eur == null ? "provider cost unverified" : "model cost €" + s.cost_eur}`),
    s.offline ? h("p", { class: "totals" }, "Offline rules supplied one or more answers. The steps above show why. Flags, numbers and the recommendation are computed the same way either way.") : null,
    h("p", { class: "totals num" }, rec ? `Your review time, measured on this page: ${fmt(rec.review_seconds)} from opening to signing.` : `Your review time so far: ${fmt(reviewSeconds())}. It is saved with your signature.`));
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
  $("#crumbs").replaceChildren(h("a", { href: "/" }, "Pilots"), h("span", { "aria-hidden": "true" }, "/"), h("span", {}, p.pilot.title));
  $("#weeks").replaceChildren(...Array.from({ length: PILOT.weeks }, (_, i) => i + 1).map(n =>
    h("a", { href: `/notebook.html?pilot=${PID}&week=${n}`, "aria-current": n === N ? "page" : null, "aria-label": `Week ${n}` }, h("span", { class: "wk" }, "Week "), String(n))));
  document.body.classList.remove("signed");
  for (const k in state.flags) delete state.flags[k];
  state.decision = null; state.reason = "";
  renderLeft(p); renderRight(p);
  if (signed()) showSigned(); else refresh();
  showCont();
}

(async function boot() {
  const q = new URLSearchParams(location.search);
  const pilots = await api("/pilots");
  PILOT = pilots.find(x => x.id === q.get("pilot")) || pilots[0];
  PID = PILOT.id; N = Math.min(Math.max(Number(q.get("week")) || PILOT.weeks, 1), PILOT.weeks);
  W = await api(`/pilots/${PID}/weeks/${N}`);
  $("#loading").hidden = true; $("#review").hidden = false; $("#foot").hidden = false;
  render();
  $("#resetdemo").addEventListener("click", async () => { await api(`/pilots/${PID}/reset`, {}); location.reload(); });
})().catch(e => { $("#loading").textContent = "Could not load this pilot: " + e.message; });
