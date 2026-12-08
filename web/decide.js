/* Decision day: the last screen of a pilot. Every agreed result across the signed weeks, the agent's final
   recommendation, and the founder's call, reason and signature (GET/POST /api/pilots/{id}/close).
   Closing ends the pilot, or extends it by whole weeks. The server re-checks everything. */
const $ = s => document.querySelector(s);
const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const DAYS = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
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
const plus = (iso, n) => { const x = d(iso); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
const first = s => (s || "").split(" ")[0];
const stamp = t => { const x = new Date(t * 1000); return `${x.getDate()} ${MONTHS[x.getMonth()]} ${x.getFullYear()}, ${String(x.getHours()).padStart(2, "0")}:${String(x.getMinutes()).padStart(2, "0")}`; };
async function api(path, body) {
  const r = await fetch("/api" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : (j.detail && j.detail.missing || []).join(". ") || "Request failed"), { status: r.status });
  return j;
}

const PID = new URLSearchParams(location.search).get("pilot");
let S = null;
const state = { choice: null, extend: 2, reason: "", name: "" };
const champ = () => first(S.pilot.champion.name), owner = () => first(S.pilot.budget_owner.name);
const closed = () => !!S.closed;
const open = () => !S.blocker && !closed();

/* ---------- header and week strip ---------- */
function renderHead() {
  const p = S.pilot, [tone, word, mean] = S.verdict;
  const strip = h("nav", { class: "wstrip dw", "aria-label": "Weeks", style: `--cols:${S.total + 1}` },
    Array.from({ length: S.total }, (_, i) => {
      const n = i + 1, s = S.planned[i]?.start || plus(p.start, 7 * i), signed = S.signed.includes(n), reached = n <= S.reached;
      const kids = [h("b", {}, "W", h("span", { class: "lg" }, "eek "), n), h("span", { class: "wd" }, range(s, plus(s, 6))),
        h("span", { class: "ws" }, signed ? "Signed" : reached ? "Not signed" : `Starts ${short(s)}`)];
      return reached ? h("a", { class: "wk" + (signed ? " ok" : ""), href: `/review.html?pilot=${encodeURIComponent(PID)}&week=${n}` }, kids)
        : h("span", { class: "wk future", "aria-disabled": "true" }, kids);
    }),
    h("span", { class: "wk now dday" + (closed() ? " ok" : ""), "aria-current": "page" }, h("b", {}, "Decision"), h("span", { class: "wd" }, short(p.ends)),
      h("span", { class: "ws", id: "ddstate" }, closed() ? (S.closed.record.decision === "Extend the pilot" ? "Extended" : "Closed") : open() ? "Deciding now" : "Not open yet")));
  $("#head").replaceChildren(
    h("a", { class: "back", href: "/pilots.html" }, "All pilots"),
    h("div", { class: "hrow" },
      h("div", {},
        h("p", { class: "ind" }, p.what),
        h("h1", {}, `${p.startup} `, h("span", {}, `at ${p.partner}`)),
        h("p", { class: "when" }, h("b", {}, `Decision day, ${dayLong(p.ends)}. `),
          `The pilot ran ${S.reached} week${S.reached > 1 ? "s" : ""}, ${range(p.start, p.end)}` + (S.signed.length === S.reached ? ", and every week is signed." : "."))),
      h("div", { class: "verdict" }, h("span", { class: `stamp big ${tone}-t` }, word), h("p", {}, mean))),
    strip);
}

/* ---------- what you agreed, and what happened ---------- */
const SR = { good: "on track", warn: "unclear", bad: "at risk", none: "no evidence" };
function scorecard() {
  const n = S.signed.length;
  const head = h("div", { class: "sc-row sc-head", "aria-hidden": "true" }, h("span", {}, "What you agreed"),
    h("span", { class: "sc-weeks", style: `--cols:${n}` }, Array.from({ length: n }, (_, i) => h("span", {}, `W${i + 1}`))), h("span", {}, "At the end"));
  const rows = S.criteria.map((c, i) => h("div", { class: "sc-row", id: `c${i + 1}` },
    h("div", { class: "sc-crit" }, h("span", { class: "area" }, c.area), h("p", {}, c.text)),
    h("div", { class: "sc-weeks", style: `--cols:${n}` }, c.cells.map(([t, v], w) => h("span", { class: "sc-cell", "data-w": `W${w + 1}` },
      h("i", { class: `c ${t}` }), h("small", {}, v), h("span", { class: "sr" }, `Week ${w + 1}: ${SR[t]}${v ? ", " + v : ""}.`)))),
    h("div", { class: "sc-end" }, h("b", { class: `${c.tone}-t` }, c.word), h("p", {}, c.line),
      c.claim ? h("blockquote", {}, h("p", { class: "q" }, `“${c.claim.quote}”`),
        h("button", { class: "src", type: "button", onclick: () => openSource(c.claim) }, `${c.claim.who}, ${c.claim.where}`)) : null)));
  return h("section", { class: "card", "aria-labelledby": "sctitle" },
    h("div", { class: "ctop" }, h("h2", { id: "sctitle" }, "What you agreed, and what happened"), h("span", { class: "decide" }, `Agreed ${short(S.pilot.locked.date)}`)),
    h("p", { class: "cnote" }, "One square per signed week, from the exports, calls and emails. The numbers under the squares are that week's result."),
    h("div", { class: "sc" }, head, rows),
    h("div", { class: "key" }, [["good", "On track"], ["warn", "Unclear, data missing"], ["bad", "At risk"], ["none", "No evidence"]]
      .map(([c, t]) => h("span", {}, h("i", { class: "c " + c }), t))));
}

function weeklyCalls() {
  if (!S.weekly.length) return null;
  const ov = S.weekly.reduce((a, w) => a + w.overrides, 0);
  return h("details", { class: "card past" },
    h("summary", {}, h("h2", {}, "Your weekly decisions"), h("span", { class: "cnote" }, `${S.weekly.length} signed` + (ov ? `, ${ov} override${ov > 1 ? "s" : ""}` : ""))),
    h("ol", {}, S.weekly.map(w => h("li", {}, h("a", { href: `/review.html?pilot=${encodeURIComponent(PID)}&week=${w.n}` }, `Week ${w.n}`), h("span", {}, w.decision), h("span", { class: "why" }, w.reason)))));
}

/* ---------- the final call ---------- */
function decision() {
  const rec = S.recommendation, c = S.closed && S.closed.record;
  return h("section", { class: "card decision" + (closed() ? " closed" : ""), id: "decision", "aria-labelledby": "dtitle" },
    h("h2", { id: "dtitle" }, "Your final decision"),
    rec ? h("div", { class: "agent rec" }, h("span", { class: "byagent" }, "Agent recommends"),
      h("div", {}, h("p", {}, rec.text), h("p", { class: "weak" }, h("b", {}, "Weakest point: "), rec.weak))) : null,
    h("div", { class: "choices", role: "radiogroup", "aria-label": "Final decision" }, S.choices.map(v =>
      h("label", { class: "choice" },
        h("input", { type: "radio", name: "dec", value: v, checked: c && c.decision === v, disabled: !open(), onchange: () => { state.choice = v; update(); } }),
        h("span", {}, v),
        v === "Extend the pilot" ? h("select", { class: "ext", "aria-label": "Extend by", disabled: !open(), onchange: e => { state.extend = +e.target.value; update(); } },
          [2, 3, 4].map(n => h("option", { value: n, selected: c && c.extend === n }, `by ${n} weeks`))) : null,
        rec && v === rec.value ? h("small", {}, "Agent's pick") : null))),
    h("label", { class: "lbl", for: "why" }, `Your reason, sent to ${champ()} and ${owner()} as written`),
    h("textarea", { id: "why", rows: 2, disabled: !open(), placeholder: "Why this decision, in your own words.", oninput: e => { state.reason = e.target.value.trim(); update(); } }, c ? c.reason : ""),
    h("div", { class: "witness" },
      h("div", { id: "sign" },
        closed() ? null : h("form", { class: "signrow", id: "signform", onsubmit: sign },
          h("label", { for: "name", class: "lbl" }, "Sign with your full name"),
          h("div", { class: "row" }, h("input", { type: "text", id: "name", autocomplete: "name", disabled: !open(), oninput: e => { state.name = e.target.value.trim(); update(); } }),
            h("button", { class: "btn", type: "submit", id: "signbtn", disabled: true }, "Sign and close"))),
        h("p", { class: "blocker" + (S.blocker ? " block" : ""), id: "blocker" }, S.blocker || ""),
        closed() ? null : h("p", { class: "cnote", id: "closenote" }, "Closing locks the pilot and all its weeks. It moves to Ended in your pilots. Extending adds the weeks instead."),
        h("div", { class: "signed-as", id: "signedas" }, c ? [h("span", { class: "sig" }, c.name), h("span", { class: "sub" }, `Signed ${stamp(S.closed.signed_at)}. ${outcome(c)}.`)] : null)),
      h("div", { class: "draft", "aria-live": "polite" },
        h("div", { class: "dhead" }, h("span", {}, `Closing note to ${champ()} and ${owner()}`), h("span", { class: "dstate", id: "lock" }, closed() ? (S.closed.sent ? "Marked as sent" : "Ready to send") : "Preview")),
        h("div", { class: "body", id: "draftbody" }, closed() ? S.closed.draft : ""),
        h("div", { class: "acts" }, h("button", { class: "ghost sm", type: "button", id: "send", disabled: !closed() || S.closed.sent, onclick: send }, "Mark as sent"),
          h("button", { class: "ghost sm", type: "button", id: "copy", disabled: !closed(), onclick: copy }, "Copy text")),
        h("p", { class: "sent", id: "sentnote" }, closed() && S.closed.sent ? "Recorded as sent. PilotProof never emails anyone." : ""))));
}
const outcome = r => r.decision === "Extend the pilot" ? `Extend the pilot by ${r.extend} weeks` : r.decision;

/* ---------- rail ---------- */
function rail() {
  const items = [["t-dec", "decision", "Choose the outcome"], ["t-why", "why", "Write your reason"], ["t-sign", "sign", "Sign and close"]];
  $("#rail").replaceChildren(
    h("section", { class: "card todo" },
      h("button", { class: "sheet-toggle", type: "button", "aria-expanded": "false", onclick: e => { const o = $("#rail").classList.toggle("open"); e.currentTarget.setAttribute("aria-expanded", o); } },
        h("span", { class: "ctop" }, h("h2", { id: "todotitle" }, closed() ? (S.closed.record.decision === "Extend the pilot" ? "Extension signed" : "Pilot closed") : "To close the pilot"), h("span", { class: "count", id: "todocount" })),
        h("span", { class: "bar" }, h("i", { id: "todobar" }))),
      h("ol", {}, items.map(([id, go, t]) => h("li", { id }, h("button", { type: "button", onclick: () => { $("#rail").classList.remove("open"); document.getElementById(go).scrollIntoView({ behavior: "smooth", block: "center" }); } },
        h("span", { class: "tick", "aria-hidden": "true" }), h("span", { class: "tt" }, t))))),
      h("p", { class: "cnote", id: "todonote" }, closed() ? `Next: send the closing note to ${champ()} and ${owner()}.` : S.blocker || "Nothing reaches your customer until you sign.")),
    h("section", { class: "card agreed" },
      h("h2", {}, "The pilot"),
      h("dl", { class: "people" },
        h("dt", {}, "Champion"), h("dd", {}, `${S.pilot.champion.name}, ${S.pilot.champion.role}`),
        h("dt", {}, "Budget owner"), h("dd", {}, `${S.pilot.budget_owner.name}, ${S.pilot.budget_owner.role}`),
        h("dt", {}, "Agreed"), h("dd", {}, `${short(S.pilot.locked.date)} by ${S.pilot.locked.by.join(" and ")}`),
        S.extended ? [h("dt", {}, "Extended"), h("dd", {}, `By ${S.extended.weeks} weeks, ${stamp(S.extended.signed_at).split(",")[0]}`)] : null),
      h("ol", { class: "tally" }, S.criteria.map((c, i) => h("li", {}, h("a", { href: `#c${i + 1}` }, c.short), h("b", { class: `${c.tone}-t` }, c.word))))));
}

/* ---------- live state: the server builds the note and re-checks everything ---------- */
let pt = null, ver = 0;
function update() {
  const done = { "t-dec": closed() || !!state.choice, "t-why": closed() || state.reason.length >= 8, "t-sign": closed() };
  const n = Object.values(done).filter(Boolean).length;
  for (const [id, ok] of Object.entries(done)) document.getElementById(id).classList.toggle("ok", ok);
  $("#todocount").textContent = closed() ? "Done" : `${n} of 3 done`;
  $("#todobar").style.width = `${Math.round(n / 3 * 100)}%`;
  if (!open()) return;
  if ($("#closenote")) $("#closenote").textContent = state.choice === "Extend the pilot"
    ? `The ${state.extend} extra weeks run ${range(S.extend_from, plus(S.extend_from, 7 * state.extend - 1))}. Decision day moves to ${dayLong(plus(S.extend_from, 7 * state.extend + 4))}.`
    : "Closing locks the pilot and all its weeks. It moves to Ended in your pilots. Extending adds the weeks instead.";
  const v = ++ver;
  $("#signbtn").disabled = true;
  clearTimeout(pt);
  pt = setTimeout(async () => {
    try {
      const r = await api(`/pilots/${encodeURIComponent(PID)}/close/draft`, body());
      if (v !== ver) return;
      $("#draftbody").textContent = r.draft;
      $("#signbtn").disabled = r.missing.length > 0;
      $("#blocker").textContent = r.missing.length ? `Before closing: ${r.missing.map(m => m[0].toLowerCase() + m.slice(1)).join(", ")}.` : "";
    } catch (e) { $("#blocker").textContent = e.message; }
  }, 200);
}
const body = () => ({ decision: state.choice, extend: state.choice === "Extend the pilot" ? state.extend : null, reason: state.reason, name: state.name });
async function sign(e) {
  e.preventDefault();
  if ($("#signbtn").disabled) return;
  $("#signbtn").disabled = true;
  try {
    const r = await api(`/pilots/${encodeURIComponent(PID)}/close`, body());
    if (r.record.decision === "Extend the pilot" && !S.pilot.sample) {
      location.replace(`/pilots.html?show=${encodeURIComponent(PID)}`);
      return;
    }
    S = r.summary; render();
    $("#decision").scrollIntoView({ block: "start" });
  } catch (err) {
    $("#blocker").textContent = err.message; $("#signbtn").disabled = false;
  }
}
async function send() {
  await api(`/pilots/${encodeURIComponent(PID)}/close/send`, {});
  S.closed.sent = true;
  $("#send").disabled = true; $("#lock").textContent = "Marked as sent";
  $("#sentnote").textContent = "Recorded as sent. PilotProof never emails anyone.";
}
async function copy() {
  await navigator.clipboard.writeText($("#draftbody").textContent).catch(() => {});
  $("#copy").textContent = "Copied";
}

/* ---------- the source behind a quote ---------- */
async function openSource(q) {
  const r = await api(`/pilots/${encodeURIComponent(PID)}/sources/sources/${encodeURIComponent(q.source)}`);
  const lines = r.text.split("\n").map((t, i) => h("div", { class: i + 1 === q.line ? "hit" : null }, h("span", { class: "ln" }, i + 1), h("span", {}, t)));
  $("#dtitle2").textContent = `${q.who}, ${q.where}`;
  $("#dcontent").replaceChildren(h("div", { class: "transcript" }, lines));
  document.body.classList.add("drawer-open");
  $("#dclose").focus();
}

function render() {
  renderHead();
  $("#main").replaceChildren(...[scorecard(), weeklyCalls(), decision()].filter(Boolean));
  rail();
  update();
}

(async function boot() {
  document.body.append(h("div", { class: "scrim", onclick: () => document.body.classList.remove("drawer-open") }),
    h("aside", { class: "drawer", "aria-labelledby": "dtitle2" }, h("header", {}, h("h3", { id: "dtitle2" }),
      h("button", { class: "ghost sm", type: "button", id: "dclose", onclick: () => document.body.classList.remove("drawer-open") }, "Close")), h("div", { class: "content", id: "dcontent" })));
  document.addEventListener("keydown", e => { if (e.key === "Escape") document.body.classList.remove("drawer-open"); });
  try {
    S = await api(`/pilots/${encodeURIComponent(PID || "")}/close`);
  } catch (e) {
    $("#loading").textContent = e.status === 404 ? "No such pilot. " : "This pilot could not be loaded. ";
    $("#loading").append(h("a", { href: "/pilots.html" }, "Back to your pilots"));
    return;
  }
  if (!S.criteria.length) { location.replace(`/pilots.html?show=${encodeURIComponent(PID)}`); return; }
  document.title = `${S.pilot.partner}, decision day – PilotProof`;
  $("#loading").hidden = true; $("#close").hidden = false;
  if (S.pilot.practice) $(".foot span").textContent = "Practice pilot, started from the sample notes. “Mark as sent” only records the note. PilotProof never emails anyone.";
  if (S.pilot.sample) $(".foot").replaceChildren(h("span", {}, "Sample pilot, made-up data. “Mark as sent” only records the note. PilotProof never emails anyone."),
    h("button", { class: "linkbtn", type: "button", onclick: async () => { await api(`/pilots/${encodeURIComponent(PID)}/reset`, {}); location.reload(); } }, "Start this sample over"));
  render();
})();
