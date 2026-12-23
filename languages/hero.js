// The zodiac wheel: twelve signs orbit a centre. Click a sign to stop the wheel and read its numbers.
(() => {
  const hero = document.getElementById("orbit");
  if (!hero) return;
  const H = JSON.parse(document.getElementById("hero-data").textContent);
  const nodes = Array.from(hero.querySelectorAll(".on")), N = nodes.length;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  let rot = 270, auto = !still, active = -1, R = 200, tween = null, visible = true;

  // ---------- the orbit ----------
  const radius = () => Math.round(Math.max(104, Math.min(200, hero.clientWidth / 2 - 58, hero.clientHeight / 2 - 74)));
  function layout() {
    nodes.forEach((n, i) => {
      const rad = (i / N * 360 + rot) * Math.PI / 180;
      n.style.transform = `translate(${(R * Math.cos(rad)).toFixed(1)}px, ${(R * Math.sin(rad)).toFixed(1)}px)`;
      n.style.zIndex = i === active ? 200 : Math.round(100 + 50 * Math.cos(rad));
      n.style.opacity = i === active ? 1 : Math.max(0.5, Math.min(1, 0.5 + 0.5 * ((1 + Math.sin(rad)) / 2))).toFixed(2);
    });
  }
  function spinTo(target) {  // the short way round, eased
    const from = rot, d = ((target - from) % 360 + 540) % 360 - 180, t0 = performance.now();
    if (still) { rot = from + d; layout(); return; }
    tween = now => { const p = Math.min(1, (now - t0) / 700), e = 1 - Math.pow(1 - p, 3); rot = from + d * e; layout(); if (p >= 1) tween = null; };
  }
  function card(i) {
    const s = H.signs[i], c = el("div", "ocard");
    const row = el("div", "orow"); row.append(el("span", "obadge s-" + s.st, s.badge), el("span", "odate", s.dates));
    const stat = el("div", "ostat");
    [[H.n + " answers", s.n], [H.rep + " English repeats", s.rep]].forEach(([k, v]) => { const d = el("div"); d.append(el("span", null, k), el("b", null, String(v))); stat.append(d); });
    const en = el("div", "oen"), head = el("div"), track = el("i"), fill = el("i");
    head.append(el("span", null, "Share of all picks"), el("b", null, s.pct)); fill.style.width = Math.max(1, s.share * 100).toFixed(1) + "%"; track.append(fill); en.append(head, track);
    c.append(row, el("div", "otitle", s.glyph + " " + s.name), el("p", null, s.text), stat, en);
    if (s.rel.length) {
      const rel = el("div", "orel"), list = el("div");
      s.rel.forEach(k => { const b = el("button", null, H.signs[k].name + " →"); b.type = "button"; b.dataset.k = k; list.append(b); });
      rel.append(el("h4", null, "Named together with"), list); c.append(rel);
    }
    return c;
  }
  function close(resume) {
    if (active < 0) return;
    const c = hero.querySelector(".ocard"); if (c) c.remove();
    nodes.forEach(n => n.classList.remove("act", "rel")); hero.classList.remove("open");
    nodes[active].querySelector(".ob").setAttribute("aria-expanded", "false");
    active = -1; if (resume) auto = !still; layout();
  }
  function open(i) {
    close(false);
    active = i; auto = false;
    nodes[i].classList.add("act"); nodes[i].querySelector(".ob").setAttribute("aria-expanded", "true");
    H.signs[i].rel.forEach(k => nodes[k].classList.add("rel"));
    // on a phone the card docks to the bottom of the figure instead of hanging from the sign
    const c = card(i), dock = hero.clientWidth < 600;
    c.classList.toggle("dock", dock); (dock ? hero.querySelector(".ostage") : nodes[i]).append(c); hero.classList.add("open");
    spinTo(270 - i / N * 360);  // bring it to the top, its card opens underneath
  }
  hero.addEventListener("click", ev => {
    const jump = ev.target.closest(".orel button"); if (jump) { open(+jump.dataset.k); return; }
    if (ev.target.closest(".ocard")) return;
    const b = ev.target.closest(".ob");
    if (b) { const i = nodes.indexOf(b.parentNode); if (i === active) close(true); else open(i); return; }
    close(true);
  });
  addEventListener("keydown", ev => { if (ev.key === "Escape") close(true); });

  // ---------- run ----------
  function fit() { R = radius(); hero.style.setProperty("--R", R + "px"); layout(); }
  fit();
  let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(fit, 200); });
  if (still) return;
  if ("IntersectionObserver" in window) new IntersectionObserver(es => { visible = es[0].isIntersecting; }, { threshold: 0.05 }).observe(hero);
  let last = performance.now();
  (function tick(now) {
    requestAnimationFrame(tick);
    const dt = Math.min(100, now - last); last = now;
    if (!visible || document.hidden) return;
    if (tween) tween(now); else if (auto) { rot = (rot + dt * 0.006) % 360; layout(); }  // 6 degrees a second
  })(last);
})();
