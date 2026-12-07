/* First page: the Said / Shown stage, filled from the real reviews of the three sample pilots. */
const $ = s => document.querySelector(s);
const ORDER = ["maison-lumiere", "quillnote-riverside", "shipcheck-northwind"];
const TONE = { Contradicted: "bad", Unproven: "warn", Confirmed: "good" };
const cache = {};
let current = 0, timer = null;

function quoteNodes(c) {
  const i = c.said.indexOf(c.quote), frag = document.createDocumentFragment(), mark = document.createElement("mark");
  mark.textContent = c.quote;
  if (i < 0) { frag.append("“", mark, "”"); return frag; }
  frag.append("“" + c.said.slice(0, i), mark, c.said.slice(i + c.quote.length) + "”");
  return frag;
}

async function load(id) {
  if (!cache[id]) cache[id] = fetch(`/api/pilots/${id}/glance`).then(r => { if (!r.ok) throw new Error(); return r.json(); });
  return cache[id];
}

async function show(i, focus) {
  current = i;
  [...$("#tabs").children].forEach((t, j) => { t.setAttribute("aria-selected", j === i); t.tabIndex = j === i ? 0 : -1; if (j === i && focus) t.focus(); });
  const stage = $("#stage"); stage.classList.add("swap");
  try {
    const g = await load(ORDER[i]);
    if (current !== i) return;
    const c = g.claim;
    $("#g-quote").replaceChildren(c ? quoteNodes(c) : "No claim about usage this week.");
    $("#g-cite").textContent = c ? `${c.speaker}${c.role ? ", " + c.role : ""}, ${g.partner}` : "";
    const v = $("#g-verdict"); v.textContent = g.verdict; v.className = "verdict " + TONE[g.verdict];
    stage.dataset.tone = TONE[g.verdict];
    $("#g-cap").textContent = `Active ${g.people} per week, ${g.startup} at ${g.partner}`;
    $("#g-chart").replaceChildren(usageChart(g.usage, { threshold: g.threshold, total: g.usage[0] && g.usage[0].total, people: g.people, dark: true }));
    $("#g-rec").textContent = g.recommendation;
    $("#g-open").href = `/notebook.html?pilot=${g.id}`;
    if (i === 0 && !$("#tl").firstChild) {
      $("#tl").append(pilotTimeline(g.timeline, { current: g.week }));
      $("#tl-cap").textContent = `The pilot so far: ${g.startup} at ${g.partner}, week ${g.week}`;
    }
  } catch {
    $("#g-quote").textContent = "Couldn't load the sample pilots. Check that the server is running.";
  }
  stage.classList.remove("swap");
}

function cycle() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  timer = setInterval(() => show((current + 1) % ORDER.length), 7000);
}
function stop() { clearInterval(timer); timer = null; }

(async function init() {
  const tabs = $("#tabs");
  const meta = await fetch("/api/pilots").then(r => r.json()).catch(() => []);
  ORDER.forEach((id, i) => {
    const p = meta.find(x => x.id === id) || { industry: id, startup: "" };
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "tab"); b.className = "tab";
    b.innerHTML = `<span class="ind"></span><span class="nm"></span>`;
    b.querySelector(".ind").textContent = p.industry; b.querySelector(".nm").textContent = p.startup;
    b.addEventListener("click", () => { stop(); show(i); });
    b.addEventListener("keydown", e => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      stop(); show((i + (e.key === "ArrowRight" ? 1 : ORDER.length - 1)) % ORDER.length, true);
    });
    tabs.append(b);
  });
  ORDER.forEach(load);
  await show(0);
  cycle();
  $("#stage").addEventListener("pointerenter", stop);
  $("#stage").addEventListener("focusin", stop);
})();
