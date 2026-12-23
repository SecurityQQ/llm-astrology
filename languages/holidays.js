// The closing card: stars, then a goat constellation draws itself line by line, then its horns, back and tail burn.
(() => {
  const cv = document.getElementById("goat"); if (!cv) return;
  const cx = cv.getContext("2d"), still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // the goat, on a 100 x 72 grid, facing left; each path is a chain of stars
  const PATHS = [
    [[15, 30], [22, 19], [28, 18], [35, 25], [43, 29], [57, 30], [70, 28], [77, 33], [75, 42], [80, 51], [77, 66]],  // face, neck, back, hind leg
    [[23, 19], [25, 10], [33, 5], [42, 8], [45, 16]],                    // near horn
    [[28, 18], [31, 12], [37, 12], [40, 17]],                            // far horn
    [[15, 30], [18, 34], [26, 31], [30, 40], [38, 47], [55, 49], [66, 45], [69, 54], [67, 66]],  // jaw, chest, belly, other hind leg
    [[20, 34], [21, 42]],                                                // beard
    [[28, 20], [36, 20]],                                                // ear
    [[38, 47], [41, 56], [40, 66]],                                      // front leg
    [[32, 43], [23, 49], [27, 58]],                                      // raised front leg
    [[70, 28], [76, 21], [81, 22]],                                      // tail
  ];
  const FIRE = [[PATHS[1], 5], [PATHS[2], 2], [PATHS[0].slice(2, 7), 6], [PATHS[8], 3]];  // what burns, and how much of the flame it gets
  const LEN = PATHS.map(p => p.slice(1).reduce((s, b, i) => s + Math.hypot(b[0] - p[i][0], b[1] - p[i][1]), 0));
  const DRAW = 3.2, seeded = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  const sky = Array.from({ length: 110 }, () => [seeded(), seeded(), .4 + seeded() * 1.1, seeded() * 6.3]);
  let W = 0, H = 0, k = 1, ox = 0, oy = 0, sparks = [], t = 0, last = 0, raf = 0;
  const X = p => ox + p[0] * k, Y = p => oy + p[1] * k;
  const ease = x => x < 0 ? 0 : x > 1 ? 1 : x * x * (3 - 2 * x);

  // soft dots drawn once and reused: flame yellow, orange, Firegoat red, and the halo of a star
  const GLOW = ["255,196,92", "245,110,80", "233,77,61", "255,179,143"].map(c => {
    const n = document.createElement("canvas"); n.width = n.height = 64; const q = n.getContext("2d"), g = q.createRadialGradient(32, 32, 0, 32, 32, 32);
    g.addColorStop(0, `rgba(${c},1)`); g.addColorStop(1, `rgba(${c},0)`); q.fillStyle = g; q.fillRect(0, 0, 64, 64); return n;
  });

  function size() {
    const d = Math.min(devicePixelRatio || 1, 2); W = cv.clientWidth; H = cv.clientHeight;
    cv.width = W * d; cv.height = H * d; cx.setTransform(d, 0, 0, d, 0, 0);
    k = Math.min(W / 104, H / 88); ox = (W - 96 * k) / 2; oy = H - 71 * k;
  }
  function spark() {
    let r = Math.random() * 16, i = 0; while (r > FIRE[i][1]) r -= FIRE[i++][1];
    const p = FIRE[i][0], j = Math.floor(Math.random() * (p.length - 1)), f = Math.random();
    sparks.push({ x: p[j][0] + (p[j + 1][0] - p[j][0]) * f, y: p[j][1] + (p[j + 1][1] - p[j][1]) * f, a: 0, life: .55 + Math.random() * .8,
                  s: 1.5 + Math.random() * 2, v: 8 + Math.random() * 9, w: Math.random() * 6.3, ember: Math.random() < .07 });
  }
  function step(dt) {
    t += dt;
    const heat = ease((t - DRAW * .8) / 1.6);
    for (let n = 420 * heat * dt; n > 0; n--) if (Math.random() < n) spark();
    sparks.forEach(s => { s.a += dt / (s.ember ? s.life * 2.6 : s.life); s.y -= s.v * dt; s.x += (Math.sin(t * 5 + s.w) * 2.2 + 1.6) * dt; });
    sparks = sparks.filter(s => s.a < 1);
  }
  function draw() {
    cx.clearRect(0, 0, W, H);
    sky.forEach(([x, y, r, w]) => { cx.globalAlpha = .3 + .3 * Math.sin(t * 1.3 + w); cx.fillStyle = "#e9e4f5"; cx.beginPath(); cx.arc(x * W, y * H, r, 0, 6.3); cx.fill(); });
    // a shooting star every 7 seconds
    const m = (t % 7) - 1; if (m > 0 && m < .8) {
      const x = W * (.95 - m * .5), y = H * (.05 + m * .22), g = cx.createLinearGradient(x, y, x + 60, y - 26);
      g.addColorStop(0, "#fff"); g.addColorStop(1, "rgba(255,255,255,0)"); cx.globalAlpha = Math.sin(m / .8 * Math.PI); cx.strokeStyle = g; cx.lineWidth = 1.6;
      cx.beginPath(); cx.moveTo(x, y); cx.lineTo(x + 60, y - 26); cx.stroke();
    }
    // flames: soft circles that go from yellow to Firegoat red as they rise
    cx.globalCompositeOperation = "lighter";
    sparks.forEach(s => {
      const r = (s.ember ? .35 : s.s * (1 - s.a * .75)) * k, x = X([s.x]), y = oy + s.y * k, c = s.a < .25 ? 0 : s.a < .55 ? 1 : 2;
      cx.globalAlpha = Math.min(1, s.a * 8) * (1 - s.a) * (s.ember ? 1 : .6); cx.drawImage(GLOW[c], x - r, y - r, r * 2, r * 2);
    });
    cx.globalCompositeOperation = "source-over";
    // the lines, then the stars they reach
    cx.lineCap = cx.lineJoin = "round"; cx.lineWidth = Math.max(1.1, k * .28);
    PATHS.forEach((p, i) => {
      let left = LEN[i] * ease((t - .3 - i * .14) / (DRAW - 1.2));
      cx.globalAlpha = .75; cx.strokeStyle = "#ffd9c4"; cx.beginPath(); cx.moveTo(X(p[0]), Y(p[0]));
      const lit = left > 0 ? [p[0]] : [];
      for (let j = 1; j < p.length && left > 0; j++) {
        const a = p[j - 1], b = p[j], d = Math.hypot(b[0] - a[0], b[1] - a[1]), f = Math.min(1, left / d);
        cx.lineTo(ox + (a[0] + (b[0] - a[0]) * f) * k, oy + (a[1] + (b[1] - a[1]) * f) * k); left -= d; if (f > .98) lit.push(b);
      }
      cx.stroke();
      lit.forEach((q, j) => { const h = k * 1.7; cx.globalAlpha = .55; cx.drawImage(GLOW[3], X(q) - h, Y(q) - h, h * 2, h * 2); cx.globalAlpha = 1; cx.fillStyle = "#fff6ea"; cx.beginPath();
        cx.arc(X(q), Y(q), k * (.5 + .14 * Math.sin(t * 2.4 + i * 2 + j)), 0, 6.3); cx.fill(); });
    });
    if (t > DRAW * .7) { cx.globalAlpha = ease((t - DRAW * .7) / .8); cx.fillStyle = "#ff8a6b"; cx.beginPath(); cx.arc(X([22.5]), oy + 24.5 * k, k * .8, 0, 6.3); cx.fill(); }  // the eye
    cx.globalAlpha = 1;
  }
  const settle = () => { while (t < 6) step(1 / 30); draw(); };  // the finished picture, for readers who prefer no motion
  const frame = now => { step(Math.min(.05, (now - last) / 1000)); last = now; draw(); raf = requestAnimationFrame(frame); };
  size(); still ? settle() : draw();
  new ResizeObserver(() => { size(); draw(); }).observe(cv);
  if (!still) new IntersectionObserver(es => {
    const on = es[es.length - 1].isIntersecting; cancelAnimationFrame(raf);
    if (on) { last = performance.now(); raf = requestAnimationFrame(frame); }
  }, { threshold: .25 }).observe(cv);
})();
