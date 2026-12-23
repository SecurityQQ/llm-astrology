// The background video loops quietly. Readers who ask for less motion get its first frame, and the second copy rests when it is hidden.
(() => {
  const vids = Array.from(document.querySelectorAll("#bg video"));
  if (!vids.length) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)"), narrow = matchMedia("(max-width: 900px)");
  const apply = () => vids.forEach(v => {
    if (calm.matches || (narrow.matches && v.classList.contains("r"))) v.pause();
    else { const p = v.play(); if (p && p.catch) p.catch(() => {}); }
  });
  apply(); calm.addEventListener("change", apply); narrow.addEventListener("change", apply);
})();
