const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

/* 1. the three questions take turns */
(() => {
  const qs = $$("#q span"); let i = 0;
  const on = () => qs.forEach((q, j) => q.classList.toggle("on", j === i));
  on(); if (!still) setInterval(() => { i = (i + 1) % qs.length; on(); }, 2200);
})();

/* evidence tilts and drifts with the pointer */
(() => {
  const hero = $("#hero"), objs = $$(".obj");
  if (still) return;
  hero.addEventListener("pointermove", e => {
    const r = hero.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    objs.forEach(o => {
      const d = +o.dataset.depth;
      o.style.setProperty("--px", `${-x * 34 * d}px`); o.style.setProperty("--py", `${-y * 26 * d}px`);
      o.style.setProperty("--ty", `${x * 14}deg`); o.style.setProperty("--tx", `${-y * 12}deg`);
    });
  });
})();


/* the problem strip deals itself out once it is on screen */
(() => {
  const strip = $("#strip");
  new IntersectionObserver((es, o) => { if (es[0].isIntersecting) { strip.classList.add("in"); o.disconnect(); } }, { threshold: .25 }).observe(strip);
})();

/* the real review screen on a laptop: overview, then the camera visits each part in turn.
   Pins and steps are visible from the start, so a fast scroller still gets all three. */
(() => {
  const sec = $("#week"), screen = $("#screen"), rig = $("#rig"), steps = $$("#tour li"), pins = $$(".pin");
  const PAGE_W = 1440, RATIO = 900 / 1440;
  const CAMS = [ { x: 10, y: 300, w: 1030 }, { x: 10, y: 640, w: 1030 }, { x: 10, y: 1880, w: 1030 } ];   // page coordinates
  const CAMS_NARROW = [ { x: 12, y: 316, w: 560 }, { x: 12, y: 660, w: 560 }, { x: 12, y: 1886, w: 560 } ];
  const OVERVIEW = { x: 0, y: 0, w: PAGE_W };
  const DWELL = 4200, tour = $("#tour");
  let cur = -1, timer = null, visible = false, hovering = false;
  function aim(cam) {
    const k = screen.clientWidth / cam.w;
    rig.style.setProperty("--k", k);
    rig.style.transform = `scale(${k}) translate(${-cam.x}px, ${-cam.y}px)`;
  }
  function go(i, dwell = DWELL) {
    cur = i;
    const cams = screen.clientWidth < 560 ? CAMS_NARROW : CAMS;   // on a phone, crop tighter so the text stays readable
    aim(i < 0 ? OVERVIEW : cams[i]);
    steps.forEach((s, j) => { s.classList.remove("on"); s.setAttribute("aria-pressed", j === i); });
    if (i >= 0) { void steps[i].offsetWidth; steps[i].style.setProperty("--dwell", `${dwell}ms`); steps[i].classList.add("on"); }   // restart the progress line
    pins.forEach((p, j) => p.classList.toggle("on", j === i));
  }
  /* loops 1, 2, 3, 1, ... while on screen; a click jumps and the loop carries on from there.
     Only pointing at the steps pauses it: a cursor resting on the laptop while scrolling must not stop the tour.
     With reduced motion it still steps through, but the camera cuts instead of gliding. */
  function schedule(delay = DWELL) {
    clearTimeout(timer); timer = null;
    tour.classList.toggle("paused", hovering);
    if (hovering || !visible) return;
    timer = setTimeout(() => { go((cur + 1) % CAMS.length); schedule(); }, delay);
  }
  const pick = j => { go(j, DWELL * 2); schedule(DWELL * 2); };
  steps.forEach((s, j) => {
    s.tabIndex = 0; s.setAttribute("role", "button");
    s.addEventListener("click", () => pick(j));
    s.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(j); } });
  });
  tour.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") { hovering = true; schedule(); } });
  tour.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") { hovering = false; if (cur >= 0) go(cur); schedule(); } });
  new IntersectionObserver(es => { visible = es[0].isIntersecting; schedule(cur < 0 ? 1800 : DWELL); }, { threshold: .4 }).observe(screen);
  addEventListener("resize", () => go(cur));
  go(-1);

  /* the iframe is the real app; keep it still and quiet inside the frame */
  $("#app").addEventListener("load", e => { try { e.target.contentDocument.documentElement.style.overflow = "hidden"; } catch {} });

})();

/* 4. every pilot on the rail, filled from the real reviews */
(async () => {
  const TONE = { Contradicted: "bad", Unproven: "warn", Confirmed: "good" };
  const CALL = { Contradicted: "Extend", Unproven: "Hold", Confirmed: "Go" };
  const list = await fetch("/api/pilots").then(r => r.json()).catch(() => []);
  const glances = await Promise.all(list.map(p => p.status === "starting" ? null : fetch(`/api/pilots/${p.id}/glance`).then(r => r.ok ? r.json() : null).catch(() => null)));
  const cards = glances.filter(Boolean).map((g, i) => {
    const a = document.createElement("a");
    a.className = "tag"; a.href = `/review.html?pilot=${g.id}`;
    a.setAttribute("aria-label", `${g.startup} at ${g.partner}: ${g.verdict}. Open the review.`);
    a.innerHTML = `<span class="hook"></span><div class="hang"></div><div class="ticket">
      <div class="tno"><span>P-${String(i + 1).padStart(3, "0")}</span><span></span></div>
      <h3></h3><p class="partner"></p><p class="ind"></p><p class="quote"></p>
      <div class="row"><span class="wk"></span><span class="mini-stamp"></span></div></div>`;
    a.querySelector(".tno span:last-child").textContent = `Decision ${new Date(g.timeline.ends + "T12:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`;
    a.querySelector("h3").textContent = g.startup;
    a.querySelector(".partner").textContent = g.partner;
    a.querySelector(".ind").textContent = g.label.split("·").pop().trim() || g.industry;
    a.querySelector(".quote").textContent = g.claim ? `“${g.claim.quote}”, ${g.claim.speaker.split(" ")[0]}` : "";
    a.querySelector(".wk").textContent = `Week ${g.week} of ${g.timeline.total}`;
    const st = a.querySelector(".mini-stamp"); st.textContent = g.verdict; st.classList.add(TONE[g.verdict]);
    return a;
  });
  const tags = $("#tags");
  for (let k = 0; k < 4; k++) cards.forEach((c, j) => { const n = c.cloneNode(true); if (k) { n.setAttribute("aria-hidden", "true"); n.tabIndex = -1; } tags.append(n); });
})();
