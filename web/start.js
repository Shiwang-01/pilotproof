/* Start a pilot: four steps, each one ends in a decision by the founder.
   Step 2 asks the free-model router to draft criteria from the notes (POST /api/setup/criteria); step 4 saves the pilot (POST /api/pilots). */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const day = (iso, opts = { weekday: "short", day: "numeric", month: "short" }) => new Date(iso + "T12:00").toLocaleDateString("en-GB", opts);
const add = (iso, n) => { const d = new Date(iso + "T12:00"); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };

const d = {};            // the pilot being set up
let step = 1, reached = 1, crits = [], sources = {};

/* ---------- sample ---------- */
const SAMPLE = { startup: "Gapscan", product: "Out-of-stock alerts", partner: "Pembury Foods", n: 12, people: "store managers",
  champ: "Nadia Brooks", champRole: "Head of store operations", buyer: "Owen Hale", buyerRole: "Finance director", start: "2026-12-14", weeks: "6" };
const SAMPLE_NOTES = `# Kickoff call, Gapscan pilot at Pembury Foods
# Wednesday 9 December 2026, 14:00 to 14:40
# Participants: Tom Okafor (Gapscan), Nadia Brooks (Pembury Foods)
Tom: Before we start, can we agree what success looks like?
Nadia: Our twelve stores lose sales every week to empty shelves nobody spots.
Tom: How many store managers need to act on the alerts each week?
Nadia: Nine of twelve would be a win. Some stores are short-staffed.
Tom: And the result you care about?
Nadia: Honestly, it should pay for itself.
Tom: What does the empty-shelf rate look like today?
Nadia: Our November audit said about 8% of lines were empty at any time.
Tom: Who signs off a rollout?
Nadia: Owen Hale, our finance director. I'd bring him in near the end.`;
function sampleUsage() {
  const rows = ["date,store,manager,alerts_sent,alerts_done"];
  for (let day = 1; day <= 6; day++) for (let s = 1; s <= 12; s++) {
    const sent = 3 + ((s * 7 + day * 3) % 6), done = s % 4 === 0 ? 0 : Math.max(0, sent - ((s + day) % 3));
    rows.push(`2026-12-0${day},PF-${String(s).padStart(2, "0")},m-${String(s).padStart(2, "0")},${sent},${done}`);
  }
  return rows.join("\n");
}
function sampleAudit() {
  const rows = ["week_start,store,lines_checked,lines_empty"];
  ["2026-11-23", "2026-11-30"].forEach(w => { for (let s = 1; s <= 12; s++) { const c = 900 + s * 37; rows.push(`${w},PF-${String(s).padStart(2, "0")},${c},${Math.round(c * (.07 + (s % 3) * .01))}`); } });
  return rows.join("\n");
}

/* ---------- steps ---------- */
function go(n) {
  step = n; reached = Math.max(reached, n);
  $$(".pane").forEach(p => p.hidden = +p.dataset.s !== n);
  $$("#steps li").forEach(li => {
    const s = +li.dataset.s;
    li.toggleAttribute("aria-current", s === n); if (s === n) li.setAttribute("aria-current", "step");
    li.classList.toggle("ok", s < reached || (s < n));
  });
  $("#sample").hidden = n !== 1;
  if (n === 3) renderSources();
  if (n === 4) renderSheet();
  scrollTo({ top: 0, behavior: "smooth" });
}
$$("#steps li").forEach(li => li.addEventListener("click", () => { const s = +li.dataset.s; if (s < reached || s < step) go(s); }));
$$("[data-next]").forEach(b => b.addEventListener("click", () => {
  const to = +b.dataset.next;
  if (to > step && !check(step)) return;
  go(to);
}));
function err(n, msg) { $(`#e${n}`).textContent = msg || ""; return !msg; }

/* ---------- 1. the pilot ---------- */
const f1 = $("#f1");
function read1() {
  const fd = new FormData(f1);
  for (const [k, v] of fd.entries()) d[k] = String(v).trim();
  d.n = +d.n || 0;
  if (d.start) { d.end = add(d.start, +d.weeks * 7 - 1); d.decide = add(d.end, 5); }
}
function showDecide() {
  read1();
  $("#decide").innerHTML = d.start ? `Reviews every ${day(d.start, { weekday: "long" })} from ${day(add(d.start, 7))}. Decision day: <b>${day(d.decide, { weekday: "long", day: "numeric", month: "long" })}</b>.` : "Pick a first day to see the decision day.";
}
f1.addEventListener("input", e => { e.target.classList.remove("bad"); showDecide(); });
function check(n) {
  if (n === 1) {
    read1();
    const missing = [...f1.querySelectorAll("[required]")].filter(i => !i.value.trim() || (i.type === "number" && +i.value < 1));
    missing.forEach(i => i.classList.add("bad"));
    return err(1, missing.length ? `Fill in ${missing.length === 1 ? "the highlighted field" : `the ${missing.length} highlighted fields`}.` : "");
  }
  if (n === 2) {
    if (!crits.length) return err(2, "Draft the criteria first.");
    const open = crits.filter(c => c.flag && !c.resolved).length;
    if (open) return err(2, `Answer the agent's question on ${open === 1 ? "the flagged criterion" : `${open} flagged criteria`} first.`);
    if (!crits.some(c => !c.gone)) return err(2, "Keep at least one criterion.");
    const unconfirmed = crits.filter(c => !c.gone && openParts(c).length && !c.meaning_ok).length;
    if (unconfirmed) return err(2, `Tick the box on ${unconfirmed === 1 ? "the criterion" : `${unconfirmed} criteria`} where the quote doesn't cover everything, once ${first(d.champ || "the champion")} has agreed.`);
    return err(2, "");
  }
  if (n === 3) {
    const open = Object.values(sources).filter(s => s.csv && !s.ok);
    return err(3, open.length ? `Add and check ${open.map(s => s.title.toLowerCase()).join(" and ")}.` : "");
  }
  return true;
}
$("#sample").addEventListener("click", () => {
  Object.entries(SAMPLE).forEach(([k, v]) => { const el = f1.elements[k]; if (!el) return; if (el.length && el[0] && el[0].type === "radio") [...el].forEach(r => r.checked = r.value === v); else el.value = v; el.classList && el.classList.remove("bad"); });
  $("#notes").value = SAMPLE_NOTES; showDecide(); err(1, "");
  if (step !== 1) go(1);
});

/* ---------- 2. success criteria ---------- */
function lines() { return $("#notes").value.split(/\r?\n/); }
function renderLines(hits) {
  $("#lines").innerHTML = lines().map((l, i) => `<li class="${l.startsWith("#") ? "head" : ""} ${hits.includes(i + 1) ? "hit" : ""}" data-l="${i + 1}">${esc(l.replace(/^#\s?/, "")) || "&nbsp;"}</li>`).join("");
}
function flash(n) {
  const li = $(`#lines li[data-l="${n}"]`); if (!li) return;
  li.scrollIntoView({ block: "nearest", behavior: "smooth" }); li.classList.add("flash"); setTimeout(() => li.classList.remove("flash"), 1200);
}
/* What the quote backs: the target, what counts and how often, each in the quote or not.
   The server works this out and re-checks it at lock; anything not in the quote needs the founder's confirmation. */
function openParts(c) {
  const edited = c.text.find(t => typeof t !== "string").v !== c.num0;
  return (c.parts || []).filter((p, i) => !p.ok || (edited && i !== 1 && /^(Target|By when)$/.test(p.k)));
}
function partsHTML(c) {
  if (!c.parts) return "";
  const open = openParts(c), champ = first(d.champ || "The champion");
  const rows = c.parts.map(p => {
    const ok = !open.includes(p);
    return `<span class="k">${p.k}</span><span>${esc(p.k === "Target" || p.k === "By when" ? targetText(c, p) : p.v)}</span>`
      + `<span class="${ok ? "in" : "out"}">${ok ? "In the quote" : "Not in the quote"}</span>`;
  }).join("");
  const box = open.length ? `<label class="conf"><input type="checkbox" data-ok="${c.id}" ${c.meaning_ok ? "checked" : ""}> ${esc(champ)} agreed to the ${esc(joinAnd(open.map(p => p.k.toLowerCase())))}, not just the quoted words.</label>` : "";
  return `<div class="parts">${rows}</div>${box}`;
}
function targetText(c, p) {
  const v = c.text.find(t => typeof t !== "string").v;
  return c.num0 === v ? p.v : p.v.replace(String(c.num0), String(v));
}
function joinAnd(a) { return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; }
function first(s) { return String(s).split(" ")[0]; }
function critHTML(c) {
  const txt = c.text.map(t => typeof t === "string" ? esc(t) : `<input class="num" type="number" min="0" value="${t.v}" data-c="${c.id}" aria-label="Number">`).join("");
  const src = `<button class="src" type="button" data-line="${c.line}"><q>${esc(c.quote)}</q> <em>Kickoff call, line ${c.line}</em></button>`
    + (c.gone ? "" : partsHTML(c));
  if (c.flag && !c.resolved) return `
    <div class="cr flag" data-id="${c.id}">
      <p class="why"><b>Flag</b><span>“${esc(c.flagged.quote)}” (line ${c.flagged.line}). ${esc(c.flag)} The agent suggests:</span></p>
      <p class="txt">${txt}</p>${src}<p class="meta">${esc(c.meta)}</p>
      <div class="row-act"><button class="btn" type="button" data-act="use">Use this criterion</button><button class="ghost" type="button" data-act="drop">Drop it</button></div>
    </div>`;
  return `
    <div class="cr ${c.flag ? "flag resolved" : ""} ${c.note ? "note" : ""} ${c.gone ? "gone" : ""}" data-id="${c.id}">
      <p class="txt">${txt}</p>${src}<p class="meta">${esc(c.meta)}</p>
      <div class="row-act">${c.gone ? `<button class="ghost sm" type="button" data-act="restore">Put it back</button>` : `<button class="ghost sm" type="button" data-act="remove">Remove</button>`}</div>
    </div>`;
}
let byline = "";
function renderCrit() {
  const groups = [["Used", "Are enough people using it?"], ["Worked", "Did it change the number you care about?"], ["Buyer", "Will the budget owner sign?"]];
  $("#crit").innerHTML = groups.map(([g, q]) => {
    const list = crits.filter(c => c.proof === g);
    return `<div class="group"><h3>${g} <span>${q}</span></h3>${list.length ? list.map(critHTML).join("") : `<div class="cr note"><p class="meta">Nothing on the call covers this. Add a criterion before you lock, or the agent will show it as missing every week.</p></div>`}</div>`;
  }).join("");
  if (byline) $("#crit").insertAdjacentHTML("afterbegin", byline);
}
$("#crit").addEventListener("click", e => {
  const s = e.target.closest(".src"); if (s) return flash(+s.dataset.line);
  const b = e.target.closest("[data-act]"); if (!b) return;
  const c = crits.find(x => x.id === b.closest(".cr").dataset.id), act = b.dataset.act;
  if (act === "use") c.resolved = true;
  if (act === "drop") { c.resolved = true; c.gone = true; }
  if (act === "remove") c.gone = true;
  if (act === "restore") c.gone = false;
  renderCrit(); err(2, "");
});
$("#crit").addEventListener("input", e => {
  if (!e.target.matches(".num")) return;
  const c = crits.find(x => x.id === e.target.dataset.c);
  const token = c.text.find(t => typeof t !== "string");
  if (token.v !== +e.target.value) c.meaning_ok = false;
  token.v = +e.target.value;
  const box = e.target.closest(".cr");
  const old = box.querySelector(".parts"), oldBox = box.querySelector(".conf");
  if (oldBox) oldBox.remove();
  if (old) old.outerHTML = partsHTML(c);
});
$("#crit").addEventListener("change", e => {
  if (!e.target.matches("[data-ok]")) return;
  crits.find(x => x.id === e.target.dataset.ok).meaning_ok = e.target.checked; err(2, "");
});
$("#draft").addEventListener("click", async () => {
  const notes = $("#notes").value.trim();
  if (!notes) return err(2, "Paste the call notes first.");
  read1(); err(2, "");
  $("#draft").disabled = true; byline = "";
  $("#crit").innerHTML = `<p class="reading"><i></i>Reading ${lines().length} lines of the kickoff call…</p>`;
  try {
    const r = await fetch("/api/setup/criteria", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ notes, pilot: d }) });
    const out = await r.json();
    if (!r.ok) throw new Error(out.detail || "The draft failed.");
    crits = out.criteria.map(c => ({ ...c, num0: c.text.find(t => typeof t !== "string").v }));
    const m = out.trace.filter(e => e.provider && e.provider !== "code" && e.provider !== "offline" && !e.warn).pop();
    const replay = m && String(m.provider).startsWith("replay");
    byline = `<p class="byline">${out.offline
      ? "No model could be reached, so these were drafted by plain rules. Check every word."
      : `Drafted by ${esc((m && m.model) || "the agent")}${replay ? " (saved answer, replayed)" : m && m.ms ? ` in ${Math.max(1, Math.round(m.ms / 1000))} s` : ""}. Every criterion quotes a line of your notes.`}</p>`;
    renderLines(crits.flatMap(c => [c.line, c.flagged && c.flagged.line]).filter(Boolean));
    $("#notes").hidden = true; $("#lines").hidden = false; $("#draft").hidden = true; $("#editNotes").hidden = false;
    renderCrit();
  } catch (e) {
    $("#crit").innerHTML = ""; err(2, `${e.message} Try again, or edit the notes.`);
  } finally { $("#draft").disabled = false; }
});
$("#editNotes").addEventListener("click", () => {
  $("#notes").hidden = false; $("#lines").hidden = true; $("#draft").hidden = false; $("#editNotes").hidden = true;
  $("#draft").textContent = "Draft again"; crits = []; byline = ""; renderCrit(); $("#crit").innerHTML = ""; $("#notes").focus();
});

/* ---------- 3. evidence ---------- */
function parse(text) {
  const rows = text.trim().split(/\r?\n/).map(r => r.split(",").map(x => x.trim()));
  return { head: rows[0], rows: rows.slice(1).filter(r => r.length === rows[0].length) };
}
const guess = (head, re, not) => head.find(h => re.test(h) && h !== not) || head[0];
function renderSources() {
  for (const [k, source] of Object.entries(sources)) {
    if (source.generated && !isPractice()) delete sources[k];
  }
  const kept = crits.filter(c => !c.gone);
  const pick = k => { const l = kept.filter(c => c.src === k); return l.length ? l : null; };
  const want = { usage: pick("usage"), results: pick("results"), talk: true };
  const defs = {
    usage: { title: "Usage export", csv: true, file: "usage.csv", sample: sampleUsage },
    results: { title: "Results export", csv: true, file: "shelf_audit.csv", sample: sampleAudit },
    talk: { title: "Calls and emails", csv: false },
  };
  Object.keys(defs).forEach(k => { if (!want[k]) delete sources[k]; else sources[k] = Object.assign({ ...defs[k] }, sources[k] || {}, { crit: want[k] }); });
  $("#sources").innerHTML = Object.entries(sources).map(([k, s]) => srcHTML(k, s)).join("");
}
function isPractice() { return $("#notes").value.trim() === SAMPLE_NOTES.trim(); }
function srcHTML(k, s) {
  const proves = s.crit === true ? "What the customer and the budget owner say" : s.crit.map(critLine).join("; ");
  if (!s.csv) return `<div class="srcbox" data-k="${k}"><div class="st"><h3>${s.title}</h3><span class="tag ok">Kickoff call added</span>
      </div>
      <p class="for">Proves: ${esc(proves)}. Add each new call and email when you run the weekly review.</p></div>`;
  const tag = s.ok ? `<span class="tag ok">Checked</span>` : s.data ? `<span class="tag">Check the columns</span>` : `<span class="tag">Needs a file</span>`;
  let body = "";
  if (s.data) {
    const { head, rows } = s.data, opt = sel => head.map(h => `<option ${h === sel ? "selected" : ""}>${esc(h)}</option>`).join("");
    const used = k === "usage" ? [s.m.who, s.m.when, s.m.use] : [s.m.when, s.m.top, s.m.bottom];
    const fields = k === "usage"
      ? `<label>Person <select data-f="who">${opt(s.m.who)}</select></label><label>Date <select data-f="when">${opt(s.m.when)}</select></label><label>Counts as use when <select data-f="use">${opt(s.m.use)}</select> is above 0</label>`
      : `<label>Week <select data-f="when">${opt(s.m.when)}</select></label><label>Result = <select data-f="top">${opt(s.m.top)}</select> ÷ <select data-f="bottom"><option value="" ${s.m.bottom ? "" : "selected"}>nothing (use as is)</option>${opt(s.m.bottom)}</select></label>`;
    const ix = head.indexOf(s.m.when), dates = rows.map(r => r[ix]).sort();
    const found = k === "usage"
      ? `Found <b>${new Set(rows.map(r => r[head.indexOf(s.m.who)])).size} people</b> in ${rows.length} rows, ${day(dates[0], { day: "numeric", month: "short" })} to ${day(dates[dates.length - 1], { day: "numeric", month: "short" })}.`
      : `Found <b>${new Set(dates).size} weeks</b> of audits in ${rows.length} rows.`;
    body = `<div class="map"><p class="found">The agent matched these columns. ${s.ok ? "You checked them." : "Check them."} ${found}</p>
      <div class="fields">${fields}</div>
      <table><tr>${head.map(h => `<th class="${used.includes(h) ? "use" : ""}">${esc(h)}</th>`).join("")}</tr>${rows.slice(0, 3).map(r => `<tr>${r.map(x => `<td>${esc(x)}</td>`).join("")}</tr>`).join("")}</table>
      ${s.ok ? "" : `<div><button class="btn" type="button" data-ok>The columns are right</button></div>`}</div>`;
  }
  return `<div class="srcbox" data-k="${k}"><div class="st"><h3>${s.title}</h3>${tag}
      <label class="ghost sm" style="margin-left:auto">${s.data ? "Replace file" : "Upload CSV"}<input type="file" accept=".csv,text/csv" data-csv></label>
      ${s.data || !isPractice() ? "" : `<button class="ghost sm" type="button" data-sample>Use the sample file</button>`}</div>
      <p class="for">Proves: ${esc(proves)}</p>${body}</div>`;
}
function load(k, text, name, generated = false) {
  const s = sources[k], data = parse(text), h = data.head;
  s.generated = generated;
  s.data = data; s.name = name; s.text = text; s.ok = false;
  s.m = k === "usage" ? { who: guess(h, /manager|user|person|name|email|doctor|engineer|staff/i), when: guess(h, /date|day|week/i), use: guess(h, /done|built|completed|sessions|actions|count/i) }
    : { when: guess(h, /week|date|day/i), top: guess(h, /empty|miss|out|fail|error/i), bottom: guess(h, /checked|total|lines|count/i) };
  renderSources(); err(3, "");
}
$("#sources").addEventListener("click", e => {
  const box = e.target.closest(".srcbox"); if (!box) return; const k = box.dataset.k;
  if (e.target.closest("[data-sample]")) load(k, sources[k].sample(), sources[k].file, true);
  if (e.target.closest("[data-ok]")) { sources[k].ok = true; renderSources(); err(3, ""); }
});
$("#sources").addEventListener("change", e => {
  const box = e.target.closest(".srcbox"); if (!box) return; const k = box.dataset.k;
  if (e.target.matches("[data-f]")) { sources[k].m[e.target.dataset.f] = e.target.value; sources[k].ok = false; renderSources(); return; }
  const files = [...(e.target.files || [])]; if (!files.length) return;
  const r = new FileReader(); r.onload = () => load(k, String(r.result), files[0].name); r.readAsText(files[0]);
});

/* ---------- 4. agree and lock ---------- */
function critLine(c) { return c.text.map(t => typeof t === "string" ? t : t.v).join(""); }
function summary() {
  const kept = crits.filter(c => !c.gone);
  return `Pilot: ${d.startup} at ${d.partner}\n${d.product} for ${d.n} ${d.people}, ${day(d.start, { day: "numeric", month: "short", year: "numeric" })} to ${day(d.end, { day: "numeric", month: "short", year: "numeric" })}. Decision day: ${day(d.decide)}.\n\nSuccess criteria:\n${kept.map((c, i) => `${i + 1}. ${critLine(c)}`).join("\n")}\n\nPlease reply to confirm you agree.`;
}
function renderSheet() {
  const kept = crits.filter(c => !c.gone), from = { usage: "usage export", results: "results export", talk: "calls and emails" };
  $("#sheet").innerHTML = `<h3>${esc(d.startup)} at ${esc(d.partner)}</h3>
    <p class="sub2">${esc(d.product)} for ${d.n} ${esc(d.people)}. ${day(d.start)} to ${day(d.end)}, decision day ${day(d.decide)}. Champion ${esc(d.champ)}, budget owner ${esc(d.buyer)}.</p>
    <ol>${kept.map(c => `<li>${esc(critLine(c))}<span>${c.proof}, from the ${from[c.src]}</span></li>`).join("")}</ol>`;
  $("#champOkText").textContent = `${d.champ} agreed to these criteria, on a call or by email.`;
}
$("#copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(summary()); $("#copy").textContent = "Copied. PilotProof never sends it for you."; }
  catch { $("#copy").textContent = "Copy failed. Select the summary and copy it."; }
});
$("#lock").addEventListener("click", async () => {
  if (!isPractice() && Object.values(sources).some(s => s.generated)) {
    go(3);
    return err(3, "Upload your own exports for a real pilot.");
  }
  if (!$("#champOk").checked) return err(4, `Tick the box once ${d.champ.split(" ")[0]} has agreed. Criteria nobody agreed can't settle a decision later.`);
  const sig = $("#sig").value.trim();
  if (sig.length < 3) { $("#sig").focus(); return err(4, "Sign with your full name to lock the criteria."); }
  err(4, "");
  const kept = crits.filter(c => !c.gone), csvs = Object.entries(sources).filter(([, s]) => s.csv && s.text);
  const body = { pilot: { ...d, founder: sig }, criteria: kept, notes: $("#notes").value, champion_agreed: true, signature: sig,
    practice: isPractice(),
    columns: Object.fromEntries(csvs.map(([k, s]) => [k, { file: s.name, ...s.m }])), files: csvs.map(([, s]) => ({ name: s.name, text: s.text })) };
  $("#lock").disabled = true;
  try {
    const r = await fetch("/api/pilots", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const out = await r.json();
    if (!r.ok) throw new Error(out.detail || "Saving failed.");
    $(".done .btn").href = `/pilots.html?show=${encodeURIComponent(out.id)}`;
    $("#doneH").textContent = `${out.title} is locked.`;
    $("#doneP").textContent = `Signed by ${sig} on ${day(new Date().toISOString().slice(0, 10), { day: "numeric", month: "long" })}. Week 1 starts ${day(out.start)}. Your first review is ready on ${day(out.first_review, { weekday: "long", day: "numeric", month: "long" })}, once you add that week's exports.`;
    $$("#steps li").forEach(li => { li.classList.add("ok"); li.removeAttribute("aria-current"); });
    $$(".pane").forEach(p => p.hidden = p.dataset.s !== "5");
  } catch (e) { err(4, `${e.message} Nothing was saved.`); }
  finally { $("#lock").disabled = false; }
});

showDecide();
