"""Self-belief against the birth chart: the statistics and the answer to one reader comment. The charts come from charts.py (charts.json).

A model's claimed sign is its most common answer in the 20 English asks (rep_top in build_page.py, hand corrections included).
Bodies whose sign is uncertain (only the release date is known) never count as a match.
charts_section(ns) takes the namespace of build_page.py and returns (html, css).
"""
import collections as C
import html
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
e = html.escape
PERSONAL = ("Sun", "Moon", "Mercury", "Venus", "Mars")
SLOW = ("Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
TESTS = {"Sun": ("Sun",), "Moon": ("Moon",), "personal": PERSONAL, "any": PERSONAL + SLOW}
SHUFFLES, SEED = 20000, 1


def analysis(ns):
    charts = json.loads((HERE / "charts.json").read_text())
    models = [m for m in ns["models"] if ns["rep_top"][m["id"]][0] in ns["SIGN_GLYPH"]]  # only models that usually name a sign
    claims = [ns["rep_top"][m["id"]][0] for m in models]
    has = lambda m, bodies: {charts[m["id"]]["bodies"][b]["sign"] for b in bodies if not charts[m["id"]]["bodies"][b]["uncertain"]}
    rng, out = random.Random(SEED), {}
    sets = {k: [has(m, bs) for m in models] for k, bs in TESTS.items()}
    hits = lambda k, cl: sum(c in s for c, s in zip(cl, sets[k]))
    runs = {k: [] for k in TESTS}
    for _ in range(SHUFFLES):
        cl = rng.sample(claims, len(claims))
        for k in TESTS:
            runs[k].append(hits(k, cl))
    for k in TESTS:
        seen = hits(k, claims)
        out[k] = {"seen": seen, "chance": sum(runs[k]) / SHUFFLES, "p": (1 + sum(r >= seen for r in runs[k])) / (SHUFFLES + 1)}
    where = {m["id"]: [b for b in TESTS["any"] if charts[m["id"]]["bodies"][b]["sign"] == c and not charts[m["id"]]["bodies"][b]["uncertain"]]
             for m, c in zip(models, claims)}
    return {"n": len(models), "tests": out, "where": where, "claim": dict(zip((m["id"] for m in models), claims)), "charts": charts}


CSS = """/* reader comments at the end of the article */
.art .rc { max-width: 680px; margin-top: 1.8em; }
.art .section > .rc { margin-left: auto; margin-right: auto; }
.rc blockquote { margin: 0; padding: 0 0 0 16px; border-left: 2px solid var(--line); color: var(--muted); font-size: 16px; line-height: 1.55; }
.art #comments + .prose p { margin-top: .8em; }
.rc small { display: block; margin-top: 16px; font-size: 13px; color: var(--muted); }
.rc p { font-size: 16px; line-height: 1.6; margin-top: 8px; }
.rcd { margin-top: 12px; }
.rcd summary { cursor: pointer; font-size: 14px; color: var(--muted); }
.rcd summary:hover { color: var(--fg); }
.art .rcd figure.fig { margin: 14px 0 0; }
/* the rest of the birth chart: matches against chance, and who has them */
.chx { display: flex; flex-direction: column; }
.chxr { display: grid; grid-template-columns: 170px minmax(0, 1fr) 118px; gap: 4px 16px; align-items: center; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 14px; }
.chxr b { color: var(--fg); font-weight: 600; }
.chxb { position: relative; height: 12px; border-radius: 3px; background: var(--line); }
.chxb i { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
.chxb u { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--fg); }
.chxn { color: var(--muted); font-variant-numeric: tabular-nums; }
.chxl { display: flex; flex-wrap: wrap; gap: 8px 18px; padding-top: 12px; font-size: 13.5px; color: var(--muted); }
.chxl > span { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.chxl b { color: var(--fg); font-weight: 600; }
@media (max-width: 600px) { .chxr { grid-template-columns: minmax(0, 1fr) auto; } .chxb { grid-column: 1 / -1; order: 3; } }
"""


def charts_section(ns):
    a = analysis(ns)
    n, T, where, claim, charts = a["n"], a["tests"], a["where"], a["claim"], a["charts"]
    name_of, chip = ns["name_of"], ns["sign_chip"]
    sign_of = lambda mid, b: charts[mid]["bodies"][b]["sign"]
    aq = [mid for mid in claim if claim[mid] == "Aquarius"]
    # what the text states
    assert all(sign_of(mid, "Pluto") == "Aquarius" for mid in charts) and all("Pluto" in where[mid] for mid in aq)
    assert all(T[k]["p"] > 0.05 for k in T) and all(T[k]["seen"] < T[k]["chance"] for k in ("Sun", "Moon", "personal"))
    rows = "".join(
        f'<div class="chxr"><b>{label}</b><div class="chxb" aria-hidden="true"><i style="width:{T[k]["seen"] / n * 100:.1f}%"></i>'
        f'<u style="left:{T[k]["chance"] / n * 100:.1f}%"></u></div><span class="chxn"><b>{T[k]["seen"]}</b> · chance {T[k]["chance"]:.0f}</span></div>'
        for k, label in (("Sun", "Sun"), ("Moon", "Moon"), ("personal", "Sun, Moon, Mercury, Venus or Mars"), ("any", "Anything, out to Pluto")))
    near = [(mid, [b for b in where[mid] if b in PERSONAL]) for mid in claim]
    near = sorted(((mid, bs) for mid, bs in near if bs), key=lambda t: (PERSONAL.index(t[1][0]), name_of[t[0]]))
    assert len(near) == T["personal"]["seen"]
    names = "".join(f'<span><b>{e(name_of[mid])}</b>{chip(claim[mid])}{e(" + ".join(bs))}</span>' for mid, bs in near)
    return f'''<p>The two do not line up. The claimed sign is in the Sun, Moon, Mercury, Venus or Mars for {T["personal"]["seen"]} of {n} models. Shuffle the claims between models and you get about {T["personal"]["chance"]:.0f}. We took the positions from NASA JPL’s ephemeris; the models did not consult one.</p>
      <p>One coincidence: Pluto was in Aquarius for every release here, so all {len(aq)} Aquarius models have it. Pluto stays in a sign for many years, so this says nothing about any one model.</p>
      <details class="rcd"><summary>Show the numbers</summary>
      <figure class="fig"><div class="figbox">
        <p class="sub">Models whose claimed sign appears in their own chart, out of {n}. The thin line is chance.</p>
        <div class="chx">{rows}</div>
        <div class="chxl">{names}</div>
      </div><figcaption class="cap2">Claimed sign: the model’s most common answer in {ns["NREP"]} English asks; {len(charts) - n} models that usually name no sign are left out. The list shows every match in the Sun, Moon, Mercury, Venus or Mars. Birth time is when the model was listed on OpenRouter. For {sum(c["precision"] == "date" for c in charts.values())} models only the date is known, and a body that changed sign that day does not count. Chance: {SHUFFLES:,} shuffles. No rising sign, because a model has no birthplace.</figcaption></figure>
      </details>''', CSS


if __name__ == "__main__":
    import contextlib
    import io
    import runpy
    with contextlib.redirect_stdout(io.StringIO()):
        ns = runpy.run_path(str(HERE / "build_page.py"))
    a = analysis(ns)
    print(a["n"], json.dumps(a["tests"], indent=1))
    for mid, bs in a["where"].items():
        print(f'{mid}\t{a["claim"][mid]}\t{", ".join(bs) or "-"}')
    charts_section(ns)
    print(C.Counter(b for bs in a["where"].values() for b in bs))
