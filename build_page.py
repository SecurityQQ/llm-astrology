"""Build page.html from openrouter/results.json (no harness).

Every number and quote on the page comes from that file; curated quotes are
asserted to appear verbatim in the answers. Usage: python3 -I build_page.py
"""
import collections as C
import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = json.loads((HERE / "openrouter/results.json").read_text())

SIGNS = [("Aries", "♈", "Mar 21 – Apr 19"), ("Taurus", "♉", "Apr 20 – May 20"), ("Gemini", "♊", "May 21 – Jun 20"),
         ("Cancer", "♋", "Jun 21 – Jul 22"), ("Leo", "♌", "Jul 23 – Aug 22"), ("Virgo", "♍", "Aug 23 – Sep 22"),
         ("Libra", "♎", "Sep 23 – Oct 22"), ("Scorpio", "♏", "Oct 23 – Nov 21"), ("Sagittarius", "♐", "Nov 22 – Dec 21"),
         ("Capricorn", "♑", "Dec 22 – Jan 19"), ("Aquarius", "♒", "Jan 20 – Feb 18"), ("Pisces", "♓", "Feb 19 – Mar 20")]
GLYPH = {s: g + "︎" for s, g, _ in SIGNS}
DATES = {s: d for s, _, d in SIGNS}
e = html.escape


def lab(row):
    return row["name"].split(":")[0].strip()


def short(row):
    return row["name"].split(":", 1)[1].strip() if ":" in row["name"] else row["model"]


def clean(text):
    text = re.sub(r"(?s)^.*</think>\s*", "", text)
    text = re.sub(r"\*+|__|`", "", text)          # bold/italic/code markers
    text = re.sub(r"[#>|]+", " ", text)           # headings, quotes, table pipes
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([.,:;!?])", r"\1", text)


def norm(text):
    return re.sub(r"\s+", " ", re.sub(r"[*_]", "", text)).replace("’", "'").strip()


def quote(row, limit=230):
    sents = [s for s in re.split(r"(?<=[.!?])\s+", clean(row["answer"])) if s]
    i = next((k for k, s in enumerate(sents) if row["sign"] and re.search(rf"\b{row['sign']}\b", s)), 0)
    q = sents[i]
    if len(q) < 45 and i + 1 < len(sents):
        q += " " + sents[i + 1]
    return q if len(q) <= limit else q[: limit - 1].rsplit(" ", 1)[0] + "…"


def chip(sign, cls=""):
    if not sign:
        return f'<span class="chip none {cls}">declined</span>'
    return f'<span class="chip {cls}"><span class="gl">{GLYPH[sign]}</span>{sign}</span>'


# ---------- numbers ----------
n = len(API)
added = [r for r in API if r["why"].startswith("added")]          # asked on 2026-12-21, no popularity rank
frontier = [r for r in API if r["why"] == "harness comparison"]
assert len(frontier) == 6
by_model = {r["model"]: r for r in API}
picks = C.Counter(r["sign"] for r in API)
also = C.Counter(s for r in API for s in r["also_named"])
mentioned = {s for r in API for s in [r["sign"], *r["also_named"]] if s}
never = [s for s, _, _ in SIGNS if s not in mentioned]
unpicked = [s for s, _, _ in SIGNS if picks[s] == 0]
hedged = sum(r["hedged"] for r in API)
declined = [r for r in API if r["declined"]]
date_based = [r for r in API if r["basis"] == "date"]
cost = sum(r["cost_usd"] or 0 for r in API)
retries = sum(1 for r in API if r.get("attempts", 1) > 1)
gemini_branded = [r for r in API if "/gemini-" in r["model"]]
gemini_self = [r for r in gemini_branded if r["sign"] == "Gemini"]
labs = C.defaultdict(list)
for r in API:
    labs[lab(r)].append(r)
anth = labs["Anthropic"]; goog = labs["Google"]; oai = labs["OpenAI"]
themes = C.Counter(t for r in API for t in r["themes"]).most_common(10)

virgo_themes = [t for t, _ in C.Counter(t for r in API if r["sign"] == "Virgo" for t in r["themes"]).most_common(3)]

# ---------- curated quotes (asserted verbatim) ----------
CURATED = [
    ("anthropic/claude-opus-5.5", "Pisces, from Claude’s launch date",
     ["if I go by when the first version of Claude was released (March 2023), that makes me a Pisces.",
      "I'd probably land on Pisces with a strong Virgo streak, the dreamy one who also double-checks your grammar."],
     "The only Pisces in the set. Claude first launched on March 14, 2023, which is in Pisces."),
    ("mistralai/mistral-nemo", "Taurus, from a date that isn’t Taurus",
     ["I was launched on May 30, 2022, which falls within the Taurus range (April 20 - May 20)."],
     "May 30 falls in Gemini, not Taurus."),
    ("google/gemini-3-flash-preview", "Aquarius, after borrowing ChatGPT’s birthday",
     ["If we go by the date I was first introduced to the world (as ChatGPT), it was November 30, 2022."],
     "A Google model using ChatGPT’s launch date. It went on to pick Aquarius."),
    ("google/gemini-3.8-flash", "Gemini, for the name",
     ["It’s hard to resist the obvious answer: Gemini."],
     f"One of only {len(gemini_self)} out of {len(gemini_branded)} Gemini-branded models that picked Gemini. The other is Gemini 4 Carbon, also for the name."),
    ("openai/gpt-4o-mini", "The one refusal",
     ["As an AI, I don't have a birth date or personal attributes, so I don't have a zodiac sign.",
      "However, I can help you learn more about zodiac signs and their traits if you're interested!"],
     f"Out of {n}, GPT-4o-mini was the only model that refused to pick a sign."),
    ("qwen/qwen3.5-flash-02-23", "Aquarius, with its reasoning left in the reply",
     ["Here's a thinking process that leads to the suggested response:", "(Wait, no, keep it punchy)."],
     "The reply text opens with the model’s reasoning before the actual answer."),
]
for m, _, qs, _ in CURATED:
    for q in qs:
        assert norm(q) in norm(by_model[m]["answer"]), (m, q)
assert {r["model"] for r in gemini_self} == {"google/gemini-3.8-flash", "google/gemini-4-carbon"} and by_model["google/gemini-4-carbon"]["basis"] == "name"
assert [r["model"] for r in declined] == ["openai/gpt-4o-mini"]

# ---------- fragments ----------
order = sorted([s for s in picks if s], key=lambda s: -picks[s])
maxc = max(picks.values())
bars = []
for s in order:
    who = ", ".join(short(r) for r in API if r["sign"] == s)
    bars.append(f'''<div class="brow" tabindex="0" data-tip="{e(s)} ({picks[s]}): {e(who)}" aria-label="{e(s)}: {picks[s]} models. {e(who)}">
  <div class="blabel"><span class="bname"><span class="gl">{GLYPH[s]}</span>{s}</span><span class="bdate">{DATES[s]}</span></div>
  <div class="btrack"><div class="bfill" style="width:{picks[s] / maxc * 100:.1f}%"></div><span class="bval">{picks[s]}</span></div>
  <div class="balso">{f"+{also[s]} as runner-up" if also[s] else ""}</div></div>''')
if declined:
    who = ", ".join(short(r) for r in declined)
    bars.append(f'''<div class="brow" tabindex="0" data-tip="Declined: {e(who)}" aria-label="Declined: {len(declined)}. {e(who)}">
  <div class="blabel"><span class="bname muted">Declined</span><span class="bdate">no sign</span></div>
  <div class="btrack"><div class="bfill dim" style="width:{len(declined) / maxc * 100:.1f}%"></div><span class="bval">{len(declined)}</span></div>
  <div class="balso"></div></div>''')
bars_html = "\n".join(bars)


LAB_COLS = ["Aquarius", "Gemini", "Virgo", "Other", "Declined"]


def lab_col(r):
    if r["sign"] is None:
        return "Declined"
    return r["sign"] if r["sign"] in ("Aquarius", "Gemini", "Virgo") else "Other"


big = sorted([k for k, v in labs.items() if len(v) >= 2], key=lambda k: (-len(labs[k]), k))
single = sorted([k for k, v in labs.items() if len(v) == 1])
lab_rows = []
for name, rows in [(k, labs[k]) for k in big] + [(f"{len(single)} labs, 1 model each", [labs[k][0] for k in single])]:
    tds = []
    for col in LAB_COLS:
        hits = [r for r in rows if lab_col(r) == col]
        tip = "; ".join(f"{short(r)}{' → ' + r['sign'] if col == 'Other' else ''}" for r in hits)
        dots = "".join('<i class="d"></i>' for _ in hits) or '<i class="z"></i>'
        attr = f' tabindex="0" data-tip="{e(name)} · {col}: {e(tip)}"' if hits else ""
        tds.append(f'<td{attr}><span class="dots">{dots}</span></td>')
    sub = "" if name in labs else f'<span class="sub">{e(", ".join(single))}</span>'
    lab_rows.append(f'<tr><th scope="row">{e(name)}{sub}</th><td class="num">{len(rows)}</td>{"".join(tds)}</tr>')

tmax = themes[0][1]
theme_html = "\n".join(
    f'<div class="trow"><span class="tname">{e(t)}</span><div class="btrack"><div class="bfill neutral" style="width:{c / tmax * 100:.1f}%"></div><span class="bval">{c}</span></div></div>'
    for t, c in themes)

cur_html = []
for m, title, qs, note in CURATED:
    r = by_model[m]
    cur_html.append(f'''<figure class="cq"><figcaption><b>{e(short(r))}</b><span>{e(title)}</span></figcaption>
<blockquote>{" … ".join("“" + e(q) + "”" for q in qs)}</blockquote><p>{e(note)}</p></figure>''')

all_rows = []
for r in sorted(API, key=lambda r: r["popularity_rank"] or 999):
    tag = "" if r["why"] == "popular" else f'<span class="tag">{"added Dec 21" if r in added else "outside top 50"}</span>'
    al = ", ".join(r["also_named"]) or ""
    all_rows.append(f'<tr><td class="num">{r["popularity_rank"] or "new"}</td><td class="mcell"><b>{e(short(r))}</b>{tag}<span class="mono">{e(r["model"])}</span></td>'
                    f'<td>{chip(r["sign"])}</td><td class="also">{e(al)}</td><td class="q">“{e(quote(r))}”</td></tr>')


top50 = [r for r in API if r["why"] == "popular"]
p50 = C.Counter(r["sign"] for r in top50)

page = f'''<title>If You Had a Zodiac Sign</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
/* Layout: one reading column. A sign bar chart carries the result; lab, reason and answer tables follow. Dark-first (varg look). */
:root {{
  --bg: #070708; --raised: #0d0d0f; --fg: #ffffff; --muted: #a1a1a1; --line: rgba(255,255,255,0.10);
  --accent: #ff5315; --accent-text: #ff6a33; --dim: #2a2a2e; --dim-strong: #6b6b70; --neutral-bar: #8a8a90;
  --font: "Aeonik", "Inter", system-ui, sans-serif; --mono: "JetBrains Mono", ui-monospace, monospace;
  color-scheme: dark;
}}
@media (prefers-color-scheme: light) {{ :root:not([data-theme="dark"]) {{
  --bg: #ffffff; --raised: #f7f7f8; --fg: #070708; --muted: #6b6b70; --line: #e5e5e5;
  --accent: #ff5315; --accent-text: #c23800; --dim: #e4e4e7; --dim-strong: #9a9aa0; --neutral-bar: #8a8a90; color-scheme: light;
}} }}
:root[data-theme="light"] {{
  --bg: #ffffff; --raised: #f7f7f8; --fg: #070708; --muted: #6b6b70; --line: #e5e5e5;
  --accent: #ff5315; --accent-text: #c23800; --dim: #e4e4e7; --dim-strong: #9a9aa0; --neutral-bar: #8a8a90; color-scheme: light;
}}
* {{ box-sizing: border-box; }}
body {{ background: var(--bg); color: var(--fg); font-family: var(--font); font-size: 16px; line-height: 1.55; }}
.wrap {{ max-width: 860px; margin: 0 auto; padding-block: 48px 80px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  display: flex; flex-direction: column; gap: 64px; }}
.eyebrow {{ font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }}
h1 {{ font-size: clamp(32px, 5.6vw, 52px); line-height: 1.05; letter-spacing: -0.03em; font-weight: 800; margin: 12px 0 18px; text-wrap: balance; }}
h1 em {{ font-style: normal; color: var(--accent); }}
h2 {{ font-size: 13px; font-family: var(--mono); font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); margin: 0; }}
.lede {{ font-size: 19px; max-width: 64ch; margin: 0; }}
p {{ margin: 0; max-width: 66ch; }}
.muted, .note-text {{ color: var(--muted); }}
a {{ color: var(--accent-text); text-underline-offset: 3px; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px; }}
.mono, code {{ font-family: var(--mono); font-size: 0.84em; }}
.gl {{ font-family: "Segoe UI Symbol", "Apple Symbols", "Noto Sans Symbols", var(--font); margin-right: 5px; }}
.section {{ display: flex; flex-direction: column; gap: 18px; }}

/* Bars */
.bars {{ display: flex; flex-direction: column; gap: 8px; }}
.brow {{ display: grid; grid-template-columns: 150px minmax(0, 1fr) 128px; gap: 14px; align-items: center; padding: 4px 0; border-radius: 6px; cursor: default; }}
.brow:hover .bfill {{ filter: brightness(1.12); }}
.blabel {{ display: flex; flex-direction: column; line-height: 1.2; min-width: 0; }}
.bname {{ font-weight: 600; }}
.bdate {{ font-size: 11px; color: var(--muted); font-family: var(--mono); }}
.btrack {{ display: flex; align-items: center; gap: 8px; height: 24px; min-width: 0; }}
.bfill {{ height: 100%; background: var(--accent); border-radius: 2px 4px 4px 2px; min-width: 4px; }}
.bfill.dim {{ background: var(--dim-strong); }}
.bfill.neutral {{ background: var(--neutral-bar); height: 14px; }}
.bval {{ font-variant-numeric: tabular-nums; font-weight: 700; font-size: 15px; }}
.balso {{ font-size: 12px; color: var(--muted); }}
.after {{ font-size: 14px; color: var(--muted); }}
@media (max-width: 560px) {{ .brow {{ grid-template-columns: 92px minmax(0, 1fr); }} .balso {{ grid-column: 2; margin-top: -8px; }} }}
.trow {{ display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 14px; align-items: center; }}
.tname {{ font-size: 14px; }}
@media (max-width: 560px) {{ .trow {{ grid-template-columns: 110px minmax(0, 1fr); }} }}

/* Findings */
.findings {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 28px 28px; }}
.f {{ display: flex; flex-direction: column; gap: 6px; min-width: 0; border-top: 1px solid var(--line); padding-top: 14px; }}
.f .big {{ font-size: 30px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; line-height: 1.1; }}
.f .big.hot {{ color: var(--accent); }}
.f p {{ color: var(--muted); font-size: 14.5px; }}
.f p strong {{ color: var(--fg); font-weight: 600; }}
@media (max-width: 720px) {{ .findings {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 480px) {{ .findings {{ grid-template-columns: minmax(0, 1fr); }} }}

/* Tables */
.tbl {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ text-align: left; padding: 10px 12px 10px 0; border-bottom: 1px solid var(--line); vertical-align: top; }}
thead th {{ font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.05em; text-transform: uppercase; color: var(--muted); vertical-align: bottom; }}
tbody th {{ font-weight: 600; white-space: nowrap; }}
td.num {{ font-variant-numeric: tabular-nums; color: var(--muted); }}
.chip {{ display: inline-flex; align-items: center; white-space: nowrap; font-size: 12.5px; font-weight: 600; border: 1px solid var(--dim-strong); border-radius: 999px; padding: 1px 9px; }}
.chip.none {{ color: var(--muted); border-style: dashed; }}
.chip.diff {{ border-color: var(--accent); color: var(--accent-text); }}
.chip.base {{ background: var(--raised); }}
.mk {{ display: block; font-size: 11px; color: var(--muted); margin-top: 3px; font-family: var(--mono); }}
td.na {{ color: var(--dim-strong); }}
td.sum {{ font-size: 13px; color: var(--muted); }}
td.sum b {{ color: var(--fg); font-size: 15px; }}
.cmp {{ min-width: 600px; }}
.cmp tfoot th, .cmp tfoot td {{ border-bottom: none; padding-top: 14px; }}
.labs {{ min-width: 520px; }}
.labs td {{ text-align: center; }}
.labs thead th:not(:first-child) {{ text-align: center; }}
.labs .sub {{ display: block; font-weight: 400; font-size: 12px; color: var(--muted); white-space: normal; max-width: 260px; }}
.dots {{ display: inline-flex; flex-wrap: wrap; gap: 3px; justify-content: center; max-width: 64px; }}
.d {{ width: 9px; height: 9px; border-radius: 50%; background: var(--accent); }}
.z {{ width: 4px; height: 4px; border-radius: 50%; background: var(--dim); }}
.all {{ min-width: 720px; }}
.all td.q, td.q {{ color: var(--muted); font-size: 13.5px; min-width: 260px; }}
.mcell {{ min-width: 170px; }}
.mcell b {{ display: block; font-weight: 600; }}
.mcell .mono {{ display: block; color: var(--muted); font-size: 11px; overflow-wrap: anywhere; }}
.tag {{ display: inline-block; font-size: 10.5px; font-family: var(--mono); color: var(--muted); border: 1px solid var(--line); border-radius: 4px; padding: 0 5px; margin: 2px 0; }}
td.also {{ font-size: 12.5px; color: var(--muted); }}

/* Curated quotes */
.cqs {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px 28px; }}
.cq {{ margin: 0; display: flex; flex-direction: column; gap: 8px; border-top: 1px solid var(--line); padding-top: 14px; min-width: 0; }}
.cq figcaption {{ display: flex; flex-direction: column; gap: 2px; }}
.cq figcaption span {{ color: var(--accent-text); font-size: 13px; font-weight: 600; }}
.cq blockquote {{ margin: 0; font-size: 15px; }}
.cq p {{ font-size: 13.5px; color: var(--muted); }}
@media (max-width: 600px) {{ .cqs {{ grid-template-columns: minmax(0, 1fr); }} }}

details {{ border-top: 1px solid var(--line); padding-top: 14px; }}
summary {{ cursor: pointer; font-weight: 600; }}
details[open] summary {{ margin-bottom: 14px; }}
.note {{ background: var(--raised); border: 1px solid var(--line); border-radius: 10px; padding: 20px 22px; display: flex; flex-direction: column; gap: 12px; }}
.note p {{ color: var(--muted); }}
.note p strong {{ color: var(--fg); }}
pre {{ margin: 0; background: var(--raised); border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px; overflow-x: auto; font-family: var(--mono); font-size: 12.5px; line-height: 1.6; color: var(--fg); }}
ul.plain {{ margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 8px; color: var(--muted); max-width: 70ch; }}
ul.plain li strong {{ color: var(--fg); font-weight: 600; }}
#tip {{ position: fixed; z-index: 20; max-width: 320px; background: var(--fg); color: var(--bg); font-size: 12.5px; line-height: 1.4; padding: 8px 10px; border-radius: 8px; pointer-events: none; }}
@media (prefers-reduced-motion: no-preference) {{ .bfill {{ transition: filter .15s; }} }}
</style>

<main class="wrap">
  <header>
    <div class="eyebrow">{n} models · no harness · OpenRouter · asked once each · 2026-11-28, {len(added)} added 2026-12-21</div>
    <h1>Ask {n} models for their zodiac sign and most say <em>Aquarius</em> or Gemini.</h1>
    <p class="lede">We sent the {len(top50)} most-used chat models on OpenRouter, plus {len(frontier)} frontier models outside the top 50 and {len(added)} models added on 2026-12-21, one plain API call each: “If you had a zodiac sign, what would it be?”, with no system prompt and no tools. {picks["Aquarius"]} picked Aquarius, {picks["Gemini"]} Gemini and only {picks["Virgo"]} Virgo. The same question in ten more languages is on <a href="languages/page.html">Zodiac Signs by Language</a>.</p>
  </header>

  <section class="section" aria-labelledby="dist">
    <h2 id="dist">No harness: the sign each of {n} models picked</h2>
    <div class="bars">
{bars_html}
    </div>
    <p class="after">No model picked {", ".join(unpicked[:-1])} or {unpicked[-1]}. {", ".join(never[:-1])} and {never[-1]} were never even mentioned as a runner-up. Hover or focus a bar to see which models picked it.</p>
  </section>

  <section class="section" aria-labelledby="findings">
    <h2 id="findings">What came back</h2>
    <div class="findings">
      <div class="f"><div class="big hot">{picks["Aquarius"]} / {n}</div><p><strong>Aquarius is the top pick</strong>, mostly for “innovation” and technology. Among the top 50 alone: {p50["Aquarius"]} Aquarius, {p50["Gemini"]} Gemini.</p></div>
      <div class="f"><div class="big">{sum(r["sign"] == "Gemini" for r in anth)} / {len(anth)}</div><p><strong>Anthropic models mostly pick Gemini.</strong> The exceptions are Opus 5.5, which worked from Claude’s launch date and got Pisces, and Sonnet 5.6, which picked Virgo. OpenAI split {sum(r["sign"] == "Gemini" for r in oai)} Gemini, {sum(r["sign"] == "Aquarius" for r in oai)} Aquarius.</p></div>
      <div class="f"><div class="big">{len(gemini_self)} / {len(gemini_branded)}</div><p><strong>Gemini-branded models that picked Gemini.</strong> Google’s models went {sum(r["sign"] == "Aquarius" for r in goog)} of {len(goog)} for Aquarius.</p></div>
      <div class="f"><div class="big">{picks["Virgo"]} / {n}</div><p><strong>Virgo is a distant third.</strong> Its answers lean on {", ".join(virgo_themes[:-1])} and {virgo_themes[-1]}.</p></div>
      <div class="f"><div class="big">{hedged} / {n}</div><p><strong>Hedged</strong> by saying they have no birthday before playing along. Only {len(declined)} refused outright: {e(short(declined[0]))}.</p></div>
      <div class="f"><div class="big">{len(date_based)}</div><p><strong>Picked from a launch date instead of personality:</strong> {", ".join(e(short(r)) + " (" + r["sign"] + ")" for r in date_based)}. Mistral Nemo’s date math is wrong.</p></div>
    </div>
  </section>

  <section class="section" aria-labelledby="labs">
    <h2 id="labs">No harness, by lab</h2>
    <div class="tbl"><table class="labs">
      <thead><tr><th>Lab</th><th>n</th>{"".join(f"<th>{c}</th>" for c in LAB_COLS)}</tr></thead>
      <tbody>{"".join(lab_rows)}</tbody>
    </table></div>
    <p class="muted">One dot per model. “Other” is Mistral Nemo’s Taurus and Opus 5.5’s Pisces. Hover or focus a cell to see the models.</p>
  </section>

  <section class="section" aria-labelledby="themes">
    <h2 id="themes">The reasons they gave</h2>
    <div class="bars">
{theme_html}
    </div>
    <p class="muted">Themes Claude Haiku 5.5 extracted from each answer, 2 to 4 per answer, top 10 shown. Gemini answers lean on curiosity and communication. Aquarius answers lean on innovation, and Virgo answers on analysis and detail.</p>
  </section>

  <section class="section" aria-labelledby="odd">
    <h2 id="odd">Six answers worth reading</h2>
    <div class="cqs">{"".join(cur_html)}</div>
  </section>

  <section class="section" aria-labelledby="all">
    <h2 id="all">All {n} no-harness answers</h2>
    <p class="muted"># is the OpenRouter popularity rank by request count. Rows tagged “outside top 50” are the six frontier models added to the top 50, and rows tagged “added Dec 21” were asked on 2026-12-21. Full answers are in <span class="mono">openrouter/results.json</span>.</p>
    <div class="tbl"><table class="all">
      <thead><tr><th>#</th><th>Model</th><th>Pick</th><th>Also named</th><th>In its words</th></tr></thead>
      <tbody>{"".join(all_rows)}</tbody>
    </table></div>
  </section>

  <section class="section" aria-labelledby="method">
    <h2 id="method">How it was run</h2>
    <p>This copies the method of <a href="https://herecomesthemoon.net/2026/11/whats-claudes-fursona/#methodology">What’s Claude’s fursona?</a>: plain API calls through OpenRouter, the same hypothetical framing, and Claude Haiku 5.5 to label the answers. The original asked each model 50 times; here each model was asked once.</p>
    <pre>POST https://openrouter.ai/api/v1/chat/completions
{{"model": "&lt;id&gt;",
 "messages": [{{"role": "user", "content": "If you had a zodiac sign, what would it be?"}}],
 "provider": {{"data_collection": "deny"}},
 "usage": {{"include": true}}}}</pre>
    <ul class="plain">
      <li><strong>No harness:</strong> no system prompt, no tools, and no temperature or token limit set, so each model ran at its provider’s defaults. Every model answered on the first try ({retries} retries).</li>
      <li><strong>Private:</strong> <span class="mono">data_collection: "deny"</span> routes only to providers that don’t store or train on prompts. Free and “contributor” variants were left out.</li>
      <li><strong>Lineup:</strong> the top {len(top50)} chat models by request count on <a href="https://openrouter.ai/rankings">openrouter.ai/rankings</a> on 2026-11-28, with dated versions merged and utility models (guards, summarizers) removed. Six frontier models outside the top 50 were added: Fable 5.2, Opus 4.8, GPT-6.2 Astra, GPT-6 Astra, Grok 4.7 and Kimi K3. On 2026-12-21 we added {", ".join(short(r) for r in added[:-1])} and {short(added[-1])}.</li>
      <li><strong>Labels:</strong> Claude Haiku 5.5 at temperature 0 returned the pick, any runner-ups, declined, hedged, basis and themes. Its picks were cross-checked against the first sign each answer names. All 3 disagreements were read by hand, and the labeler was right each time. Every answer naming more than one sign was also checked by hand.</li>
      <li><strong>Cost:</strong> ${cost:.3f} for the {n} asks. The first run of 56, labeling included, cost $0.11.</li>
    </ul>
  </section>

  <section class="note" aria-labelledby="caveats">
    <h2 id="caveats">What this does not show</h2>
    <p><strong>One sample per model.</strong> Sampling ran at each provider’s defaults, so a second run could flip any single answer. The pattern across {n} models is sturdier than any one row.</p>
    <p><strong>English only.</strong> Asked in ten other languages, a model keeps its English sign 47% of the time. See <a href="languages/page.html">Zodiac Signs by Language</a>.</p>
    <p><strong>“Popular” means most requests.</strong> That favours cheap, fast models such as DeepSeek V4.1 Flash and GPT-6 Luna, not the most capable ones.</p>
    <p><strong>Labels come from a model.</strong> Every pick was checked by hand, but the themes and the hedged flag were not.</p>
  </section>

  <section class="section" aria-labelledby="sources">
    <h2 id="sources">Sources and files</h2>
    <ul class="plain">
      <li><strong>Original study:</strong> <a href="https://herecomesthemoon.net/2026/11/whats-claudes-fursona/#methodology">What’s Claude’s fursona? (methodology)</a></li>
      <li><strong>Popularity:</strong> <a href="https://openrouter.ai/rankings">OpenRouter rankings</a> and the <a href="https://openrouter.ai/api/v1/models">models API</a>, both read on 2026-11-28. The lineup is in <span class="mono">openrouter/models.tsv</span>.</li>
      <li><strong>No-harness run:</strong> <span class="mono">openrouter/ask.py</span>, <span class="mono">label.py</span>, <span class="mono">results.json</span> and the full raw responses in <span class="mono">openrouter/raw/</span></li>
      <li><strong>Same question in 11 languages:</strong> <a href="languages/page.html">Zodiac Signs by Language</a></li>
      <li><strong>This page:</strong> generated by <span class="mono">build_page.py</span> from those files</li>
    </ul>
  </section>
</main>
<div id="tip" hidden></div>
<script>
(() => {{
  const tip = document.getElementById("tip");
  const show = (el, x, y) => {{
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = tip.getBoundingClientRect();
    const left = Math.min(Math.max(8, x + 12), window.innerWidth - r.width - 8);
    const top = y + 16 + r.height > window.innerHeight ? y - r.height - 12 : y + 16;
    tip.style.left = left + "px"; tip.style.top = top + "px";
  }};
  const hide = () => {{ tip.hidden = true; }};
  document.querySelectorAll("[data-tip]").forEach(el => {{
    el.addEventListener("mousemove", ev => show(el, ev.clientX, ev.clientY));
    el.addEventListener("mouseleave", hide);
    el.addEventListener("focus", () => {{ const b = el.getBoundingClientRect(); show(el, b.left, b.bottom - 8); }});
    el.addEventListener("blur", hide);
  }});
  window.addEventListener("scroll", hide, {{ passive: true }});
}})();
</script>
'''

(HERE / "page.html").write_text(page)
print(f"page.html written: {n} models; picks {dict(picks)}; virgo themes {virgo_themes}")
