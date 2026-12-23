// English only: regroup the model rows by lab or by the sign each model gives most often.
(() => {
  document.querySelectorAll(".en20").forEach(box => {
    const list = box.querySelector(".erl"), rows = Array.from(list.querySelectorAll(".er")), btns = Array.from(box.querySelectorAll(".byseg button"));
    const G = JSON.parse(box.dataset.groups);
    const group = by => {
      list.replaceChildren();
      G[by].forEach(name => {
        const mine = rows.filter(r => r.dataset[by] === name).sort((a, b) => by === "top" ? b.dataset.n - a.dataset.n || a.dataset.o - b.dataset.o : a.dataset.o - b.dataset.o);
        if (!mine.length) return;
        const h = document.createElement("div"); h.className = "erh"; h.textContent = name + " · " + mine.length;
        list.append(h, ...mine);
      });
      btns.forEach(b => b.setAttribute("aria-pressed", b.dataset.by === by ? "true" : "false"));
    };
    btns.forEach(b => b.addEventListener("click", () => group(b.dataset.by)));
  });
})();
