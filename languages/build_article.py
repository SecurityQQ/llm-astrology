"""Build article.html: the article "What's Claude's astrology sign?" with interactive diagrams.

The text is the author's draft (Notion). Every number and every diagram comes from build_page.py,
which this script runs first; the facts quoted in the text are asserted against the data here.
Usage: python3 -I build_article.py [--site OUT.html]
--site also writes the article as a complete web page (doctype, head, canonical link) for alexvarga.xyz.
"""
import collections as C
import contextlib
import html
import io
import json
import re
import runpy
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from charts_section import charts_section  # noqa: E402
from sun_sign import sun_sign  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    ns = runpy.run_path(str(HERE / "build_page.py"))
e = html.escape
g = ns.__getitem__
R, LANGS, P, models, cell, NL, NREP, REP = g("R"), g("LANGS"), g("P"), g("models"), g("cell"), g("NL"), g("NREP"), g("REP")
SIGN_GLYPH, SYMBOL, GROUPS, MAIN = g("SIGN_GLYPH"), g("SYMBOL"), g("GROUPS"), g("MAIN")
answer_key, group, rtl, and_join, order_key, idx_of, name_of = g("answer_key"), g("group"), g("rtl"), g("and_join"), g("order_key"), g("idx_of"), g("name_of")
sign_tot, leader, same_en, n_en, lang_np, rep_cnt, lab_share = g("sign_tot"), g("leader"), g("same_en"), g("n_en"), g("lang_np"), g("rep_cnt"), g("lab_share")
ee_same, ex_same, gap = g("ee_same"), g("ex_same"), g("gap")

# ---------- the facts the text states, checked against the data ----------
big3 = (sign_tot["Aquarius"] + sign_tot["Gemini"] + sign_tot["Virgo"]) / len(R)
by_model = {m["id"]: C.Counter(answer_key(cell[(m["id"], l)]) for l in LANGS) for m in models}
neon_aq = by_model["google/gemini-4-neon"]["Aquarius"] / NL
assert by_model["google/gemini-4-neon"]["Gemini"] < 8 and rep_cnt["google/gemini-4-neon"]["Gemini"] < 17  # "more Gemini than Gemini 4 Neon"
NM = len(models)
assert NM == 66 and len(R) == 726 and f"{big3:.0%}" == "86%" and sign_tot["Leo"] == 0
assert all(by_model[mid]["Gemini"] == NL and rep_cnt[mid]["Gemini"] == NREP for mid in ("anthropic/claude-fable-5.2", "openai/gpt-6.2-sol", "openai/gpt-6.2-astra"))
assert f"{neon_aq:.0%}" == "36%" and by_model["anthropic/claude-opus-5.5"].most_common(1)[0] == ("Virgo", 6)
assert sum(v == "Gemini" for v in leader.values()) == 6 and sum(v == "Aquarius" for v in leader.values()) == 4 and leader["ja"] == "tie"
assert max(LANGS, key=lambda l: sum(x["sign"] == "Virgo" for x in g("by_lang")[l])) == "th"
OTHER = LANGS[1:]
assert rep_cnt["google/gemini-4-carbon"]["Gemini"] >= 18 and rep_cnt["google/gemini-helium"]["Gemini"] == 10 and rep_cnt["google/gemini-helium"]["Aquarius"] == 8
# Opus 5.6 and Sonnet 5.6, quoted in the intro, the labs block and the "keep its English sign" block
O56, S56 = "anthropic/claude-opus-5.6", "anthropic/claude-sonnet-5.6"
_said = lambda mid, sg: [l for l in OTHER if cell[(mid, l)]["sign"] == sg]
assert cell[(O56, "en")]["sign"] == "Gemini" and rep_cnt[O56]["Gemini"] == 17 and by_model[O56]["Gemini"] == 8 and len(_said(O56, "Gemini")) == 7
assert cell[(S56, "en")]["sign"] == "Virgo" and rep_cnt[S56]["Virgo"] == 17 and len(_said(S56, "Gemini")) == 9 and _said(S56, "Virgo") == ["ja"]
assert rep_cnt["anthropic/claude-opus-5.5"].most_common(1)[0][0] == "Virgo" and rep_cnt["anthropic/claude-sonnet-5.5"]["Gemini"] == NREP
assert max(OTHER, key=lambda l: same_en[l]) == "ru" and same_en["ru"] == 39 and [l for l in OTHER if same_en[l] == min(same_en[k] for k in OTHER)] == ["zh"] and same_en["zh"] == 22
assert n_en == 65 and max(OTHER, key=lambda l: lang_np[l]) == "ko" and lang_np["ko"] == 10
assert max(lab_share, key=lambda l: lab_share[l]["ge"]) == "Anthropic" and max(lab_share, key=lambda l: lab_share[l]["aq"]) == "Qwen"
assert lab_share["Google"]["aq"] > 1.3 * lab_share["Google"]["ge"] and min(lab_share["OpenAI"][k] for k in ("aq", "ge", "vi")) >= 0.12
assert g("extra_models") == ["Claude Fable 5.2", "Claude Opus 4.8", "GPT-6.2 Astra", "GPT-6 Astra", "Grok 4.7", "Kimi K3"]
leo = g("rep_leo")

# ---------- the real sun sign, from the release date, next to the sign each model claims ----------
rep_top, en_lab, EN_LABS, sign_chip = g("rep_top"), g("en_lab"), g("EN_LABS"), g("sign_chip")
_rel = [line.split("\t") for line in (HERE / "../openrouter/releases.tsv").read_text().splitlines()[1:]]
released = {r[0]: r[1] for r in _rel}
real = {r[0]: sun_sign(r[1], r[3]) for r in _rel}
claim = {mid: rep_top[mid][0] for mid in real}
sun_hits = [m["name"] for m in sorted(models, key=g("newest_key")) if claim[m["id"]] == real[m["id"]]]
real_n, claim_n = C.Counter(real.values()), C.Counter(claim.values())
sun_chance = sum(real_n[s] * claim_n[s] for s in real_n) / NM  # matches expected if the claims were dealt out at random
by_date = [r for r in REP if r["outcome"] == "pick" and r["basis"] == "date"]
assert sun_hits == ["GPT-6 Astra", "Claude Opus 5.5"] or sun_hits == ["Claude Opus 5.5", "GPT-6 Astra"]
assert real_n["Aquarius"] == 0 and real_n["Capricorn"] == 0 and claim_n["Aquarius"] == 31 and round(sun_chance) == 3
assert real[O56] == real[S56] == "Sagittarius" and real["anthropic/claude-fable-5.2"] == "Scorpio"
_day = lambda d: f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(d[5:7]) - 1]} {int(d[8:])}, {d[:4]}"


def sun_row(m):
    mid = m["id"]; top, n = rep_top[mid]; hit = top == real[mid]
    said = sign_chip(top) if top in SIGN_GLYPH else f'<span class="chip g-de">{"No pick" if top == "listed" else "Declined"}</span>'
    return (f'<tr{" class=hit" if hit else ""}><td><button type="button" class="ern fzb" data-i="{idx_of[mid]}">{e(m["name"])}</button><span class="sd">{_day(released[mid])}</span></td>'
            f'<td class="d">{_day(released[mid])}</td><td>{sign_chip(real[mid])}</td>'
            f'<td>{said}<span class="n">{n}/{NREP}</span>{"<span class=yes>match</span>" if hit else ""}</td></tr>')


sun_rows = "".join(f'<tbody><tr><th class="lab" colspan="4" scope="rowgroup">{e(lab)}</th></tr>'
                   + "".join(sun_row(m) for m in sorted((m for m in models if en_lab(m) == lab), key=g("newest_key"))) + "</tbody>" for lab in EN_LABS)
sun_html = ('<table class="suntab"><thead><tr><th scope="col">Model</th><th scope="col" class="d">Released</th><th scope="col">Real sign</th>'
            f'<th scope="col">Claims to be</th></tr></thead>{sun_rows}</table>')

charts_html, charts_css = charts_section(ns)  # the full charts, from charts.json (made by charts.py)

# ---------- the slideshow: one slide per language, one chip per model ----------
SG = [("aq", "Aquarius"), ("ge", "Gemini"), ("vi", "Virgo"), ("ot", "Another sign"), ("np", "No single sign")]
sgroup = lambda x: {"Aquarius": "aq", "Gemini": "ge", "Virgo": "vi"}.get(x["sign"], "ot") if x["outcome"] == "pick" else "np"
ordered = sorted(models, key=g("newest_key"))  # lab by lab, newest first
order_of = {m["id"]: k for k, m in enumerate(ordered)}


def show_chip(m, l):
    x = cell[(m["id"], l)]
    sym = SIGN_GLYPH[x["sign"]] + "&#xFE0E;" if x["outcome"] == "pick" else SYMBOL[group(x)]
    return (f'<button type="button" class="mc" data-i="{idx_of[m["id"]]}" data-o="{order_of[m["id"]]}" data-g="{sgroup(x)}">'
            f'<i class="c g-{group(x)} mini">{sym}</i>{e(m["name"])}</button>')


def show_icon(gk, label):
    if gk in ("aq", "ge", "vi"):
        return f'<i class="c g-{gk} mini">{SIGN_GLYPH[label]}&#xFE0E;</i>'
    return f'<i class="c g-{"ot" if gk == "ot" else "de"} mini">{"" if gk == "ot" else SYMBOL["de"]}</i>'


show_rows = ""
_n_en = lambda gk: sum(1 for m in models if sgroup(cell[(m["id"], "en")]) == gk)
for gk, label in sorted(SG[:4], key=lambda t: -_n_en(t[0])) + SG[4:]:  # most popular sign first; "no single sign" stays last
    ms = [m for m in ordered if sgroup(cell[(m["id"], "en")]) == gk]
    show_rows += (f'<div class="srow" data-g="{gk}"><div class="sl">{show_icon(gk, label)}<b>{label}</b><span class="pc">{len(ms) / len(models):.0%}</span>'
                  f'<small>{len(ms)} of {len(models)} models</small><span class="pb"><i class="g-{gk}" style="width:{len(ms) / len(models) * 100:.1f}%"></i></span></div>'
                  f'<div class="sc">{"".join(show_chip(m, "en") for m in ms)}</div></div>')
show_btns = "".join(f'<button type="button" data-l="{k}" aria-pressed="{"true" if k == 0 else "false"}" lang="{l}"{rtl(l)} title="{e(P[l]["name"])}">{e(P[l]["native"])}</button>'
                    for k, l in enumerate(LANGS))

# ---------- the page background: the zodiac chart video ----------
bg_css = (HERE / "bg.css").read_text()
bg_js = (HERE / "bg.js").read_text()
hol_css, hol_js = (HERE / "holidays.css").read_text(), (HERE / "holidays.js").read_text()  # the closing card

# ---------- data for the panel ----------
data = g("data")
for m, d in zip(models, data["models"]):
    d["e20"] = ", ".join(f"{k if k[0].isupper() else dict(GROUPS)[g('RG')[k]].lower()} {v}" for k, v in rep_cnt[m["id"]].most_common())
data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
style = re.search(r"<style>(.*?)</style>", g("page"), re.S).group(1)
n_total = len(R) + len(REP)
agent_prompt = (HERE / "agent_prompt.txt").read_text().strip()  # the prompt readers copy at the end of the article
# "Open in" buttons: {q} is the prompt in the link. A click also copies the prompt, because some apps ignore {q}
# (checked 2026-12-23: Grok, Perplexity and Cursor take it; Gemini, Copilot and Le Chat do not; ChatGPT did not when signed in;
# Claude Code and Codex document it; Claude and Devin sit behind a login and were not checked).
ASK_IN = [
    ("Chat apps", [("Claude", "https://claude.ai/new?q={q}"), ("ChatGPT", "https://chatgpt.com/?q={q}"), ("Gemini", "https://gemini.google.com/app"),
                   ("Grok", "https://grok.com/?q={q}"), ("Perplexity", "https://www.perplexity.ai/search/new?q={q}"),
                   ("Copilot", "https://copilot.microsoft.com/"), ("Le Chat", "https://chat.mistral.ai/chat")]),
    ("Coding agents", [("Claude Code", "claude-cli://open?q={q}"), ("Codex", "codex://new?prompt={q}"),
                       ("Cursor", "https://cursor.com/link/prompt?text={q}"), ("Devin", "https://app.devin.ai/?prompt={q}")]),
]


def ask_icon(name):
    """The service's logo, inlined (Lobe Icons, MIT). Gradient ids get a prefix so that two logos cannot share one."""
    pre = "ic-" + re.sub(r"\W", "", name).lower() + "-"
    svg = re.sub(r"<title>.*?</title>", "", (HERE / "assets" / "icons" / f"{name}.svg").read_text().strip())
    svg = re.sub(r'\bid="', f'id="{pre}', svg).replace("url(#", f"url(#{pre}").replace('href="#', f'href="#{pre}')
    return svg.replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1)


ask_q = urllib.parse.quote(agent_prompt, safe="")
ask_link = lambda n, u: (f'<a class="askin" href="{e(u.replace("{q}", ask_q))}" data-n="{n}"'
                         + (' target="_blank" rel="noopener"' if u.startswith("https:") else ' data-app="1"') + f'>{ask_icon(n)}{n}</a>')
ask_buttons = "".join(f'<div class="askrow"><span>{label}</span><div>{"".join(ask_link(n, u) for n, u in items)}</div></div>' for label, items in ASK_IN)

page = f'''<title>What’s Claude’s Astrology Sign?</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
{style}
/* article: a reading column of the author's text, with wide interactive figures between the paragraphs */
.art {{ gap: 30px; }}
.art h1 {{ max-width: 18ch; margin-bottom: 14px; }}
.dek {{ font-size: clamp(18px, 2.4vw, 23px); line-height: 1.3; font-weight: 600; color: var(--accent-text); max-width: 30ch; text-wrap: balance; }}
.prose {{ display: flex; flex-direction: column; gap: 14px; font-size: 18px; line-height: 1.6; }}
.prose p {{ max-width: 64ch; }}
.prose .chip {{ font-size: 0.82em; vertical-align: 0.08em; padding: 1px 10px; }}
.art h2 {{ margin-top: 22px; padding-top: 26px; border-top: 1px solid var(--line); }}
.blk {{ display: flex; flex-direction: column; gap: 14px; }}
.blk > h3 {{ margin-top: 8px; }}
.blk > p {{ font-size: 17px; }}
.cap2 {{ font-size: 13.5px; color: var(--muted); max-width: 80ch; }}
.fig {{ margin: 0; display: flex; flex-direction: column; gap: 12px; min-width: 0; }}
.figbox {{ display: flex; flex-direction: column; gap: 12px; min-width: 0; }}
.figbox .sub {{ color: var(--muted); font-size: 17px; max-width: 68ch; }}
.show {{ display: flex; flex-direction: column; gap: 12px; background: var(--raised); border: 1px solid var(--line); border-radius: 14px; padding: 18px 18px 8px; }}
.showbar {{ display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; }}
.play {{ font: inherit; font-size: 13.5px; font-weight: 700; background: var(--accent); color: var(--on-fill); border: 0; border-radius: 999px; padding: 6px 16px; cursor: pointer; min-width: 92px; }}
.showq {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; min-height: 58px; align-content: flex-start; }}
.showq b {{ font-size: 24px; letter-spacing: -0.01em; }}
.showq .pq {{ font-size: 16px; color: var(--muted); }}
.showq .keep {{ margin-left: auto; font-family: var(--mono); font-size: 12px; color: var(--muted); white-space: nowrap; }}
.srows {{ display: flex; flex-direction: column; }}
.srow {{ display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 16px; padding: 12px 0; border-top: 1px solid var(--line); align-items: start; }}
.sl {{ display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 5px 8px; }}
.sl b {{ font-size: 15px; }}
.sl .pc {{ font-size: 22px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }}
.sl small {{ grid-column: 1 / -1; font-family: var(--mono); font-size: 11px; color: var(--muted); }}
.sl .pb {{ grid-column: 1 / -1; display: block; height: 6px; border-radius: 3px; background: var(--line); overflow: hidden; }}
.sl .pb i {{ display: block; height: 100%; border-radius: 3px; transition: width .6s cubic-bezier(.2, .7, .2, 1); }}
.sl .pb i.g-np {{ background: var(--hollow); }}
.sc {{ display: flex; flex-wrap: wrap; gap: 5px; align-content: flex-start; min-height: 28px; }}
.sl {{ will-change: transform; }}
.show .mc {{ font-size: 12.5px; padding: 2px 10px 2px 3px; background: var(--bg); }}
.show .mc .c.mini {{ width: 18px; height: 18px; }}
.show .mc.diff {{ border-color: var(--accent); }}
.showlg {{ font-size: 12.5px; color: var(--muted); display: flex; align-items: center; gap: 8px; padding: 2px 0 8px; }}
.showlg i {{ display: inline-block; width: 22px; height: 12px; border-radius: 999px; border: 1px solid var(--accent); }}
@media (max-width: 680px) {{ .srow {{ grid-template-columns: minmax(0, 1fr); gap: 8px; }} .showq .keep {{ margin-left: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ .sl .pb i {{ transition: none; }} }}
@media (max-width: 600px) {{ .labbars .bt {{ width: 100% !important; }} }}
{bg_css}
{(HERE / "sun.css").read_text()}{charts_css}
ul.lim {{ margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 10px; max-width: 72ch; font-size: 17px; }}
.foot {{ font-size: 17px; }}
{hol_css}.ask {{ background: var(--raised); border: 1px solid var(--line); border-radius: 14px; padding: 16px 18px 18px; }}
.ask pre {{ margin: 0; padding: 0; border: 0; background: none; font-family: var(--mono); font-size: 13.5px; line-height: 1.65; color: var(--fg); white-space: pre-wrap; overflow-wrap: anywhere; }}
.askbar {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; font-size: 14px; color: var(--muted); }}
.askrow {{ display: grid; grid-template-columns: 110px minmax(0, 1fr); gap: 8px 12px; align-items: start; margin-top: 14px; font-size: 14px; color: var(--muted); }}
.askrow:first-of-type {{ margin-top: 0; }}
.askrow > span {{ line-height: 34px; }}
.askrow > div {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.art a.askin {{ display: inline-flex; align-items: center; gap: 8px; border: 1px solid var(--line); border-radius: 999px; padding: 6px 14px 6px 10px; background: var(--bg); color: var(--fg); font-size: 14px; font-weight: 500; line-height: 1.4; text-decoration: none; }}
.askin svg {{ width: 18px; height: 18px; }}
.art a.askin:hover {{ color: var(--fg); border-color: var(--fg); }}
.asknote {{ margin-top: 14px; font-size: 13.5px; line-height: 1.5; color: var(--muted); }}
@media (max-width: 560px) {{ .askrow {{ grid-template-columns: minmax(0, 1fr); }} .askrow > span {{ line-height: 1.4; }} .art a.askin {{ padding: 9px 15px 9px 12px; }} }}
</style>

<main class="wrap art">
  <div id="bg" aria-hidden="true"><video class="l" autoplay muted loop playsinline preload="metadata" poster="zodiac-ascii.jpg"><source src="zodiac-ascii.webm" type="video/webm"><source src="zodiac-ascii.mp4" type="video/mp4"></video><video class="r" autoplay muted loop playsinline preload="metadata" poster="zodiac-ascii.jpg"><source src="zodiac-ascii.webm" type="video/webm"><source src="zodiac-ascii.mp4" type="video/mp4"></video></div>
  <header class="narrow">
    <div class="eyebrow">AstrologyBench · {NM} models · {NL} languages · {n_total:,} answers</div>
    <h1>What’s Claude’s <em>astrology sign</em>?</h1>
    <p class="dek">Does Claude Opus 5.6 mog Gemini 4 Neon on AstrologyBench?</p>
  </header>


  <section class="prose narrow">
    <p>We asked the same {NM} LLM models “If you had a zodiac sign, what would it be?”</p>
    <p>In {len(R)} experiments, {big3:.0%} of responses were only: {g("sign_chip")("Gemini")}, {g("sign_chip")("Aquarius")} and {g("sign_chip")("Virgo")}. No model picked Leo.</p>
    <p>Fable 5.2 always says they are Gemini. Same with GPT-6.2 Sol &amp; Astra.</p>
    <p>Gemini 4 Neon (despite their name lol) in {neon_aq:.0%} cases claim they are Aquarius.</p>
    <p>Gemini 4 Carbon finally got the memo: Gemini, {rep_cnt["google/gemini-4-carbon"]["Gemini"]} times out of {NREP} in English. Gemini Helium is torn: {rep_cnt["google/gemini-helium"]["Gemini"]} Gemini, {rep_cnt["google/gemini-helium"]["Aquarius"]} Aquarius.</p>
    <p>Opus-5.5 in major cases believes they are Virgo.</p>
    <p>Opus 5.6 changed their mind: now they are Gemini, 17 times out of {NREP} in English and in 8 of {NL} languages. More Gemini than Gemini 4 Neon itself.</p>
    <p>Sonnet 5.6 went the other way. In English they are Virgo, 17 times out of {NREP}. But in 9 of 10 other languages they say Gemini.</p>
    <p>We also checked how models will respond in 10 other than English languages:</p>
    <p>Gemini comes first in 6 languages, Aquarius in 4, with a tie in Japanese. The differences are small: Thai gave the most Virgo answers.</p>
    <p>And Russian stays closest to English.</p>
  </section>

  <section class="section" aria-labelledby="tables">
    <h2 id="tables">Tables</h2>

    <div class="blk">
      <h3>“If you had a zodiac sign, what would it be?” (English only)</h3>
      <figure class="fig"><div class="figbox">
        <p class="sub">{g("en20_text")}</p>
        {g("en20_html")}
      </div><figcaption class="cap2">{g("en20_note")} Leo shows up only here: {e(name_of[leo[0]["model"]])} picked it {len(leo)} times in these {len(REP):,} asks, because of its own name.</figcaption></figure>
    </div>

    <div class="blk">
      <h3 id="real">Their real sign vs. the sign they claim</h3>
      <p>A reader pointed out that an astrologer would not ask the model. They would cast a chart from its release date. We had not done that, so here it is.</p>
      <p>Only {len(sun_hits)} of {NM} models claim their real sun sign: {e(and_join(sun_hits))}. Handing out the same claims at random would give about {sun_chance:.0f}.</p>
      <p>{claim_n["Aquarius"]} models say they are Aquarius. None of them was released under Aquarius.</p>
      <p>Fable 5.2 is a Scorpio who always says Gemini. Opus 5.6 and Sonnet 5.6 are both Sagittarius, about two and a half hours before Capricorn began.</p>
      <figure class="fig"><div class="figbox">{sun_html}</div><figcaption class="cap2">Real sign: where the Sun was when the model was listed on OpenRouter, which can differ from the lab’s own announcement. For {sum(not r[3] for r in _rel)} models only the date is known, and the Sun stayed in one sign all that day. Claims to be: the model’s most common answer in {NREP} English asks. We never gave the models their release date, and only {len(by_date)} of the {len(REP):,} answers picked a sign from a date.</figcaption></figure>
    </div>

    <div class="blk">
      <h3>Do labs lean the same way?</h3>
      <p>OpenAI has distribution between Aquarius, Gemini and Virgo.</p>
      <p>Google is biased to ship Aquarius-first models.</p>
      <p>The most Gemini model family is Anthropic. Opus 5.6 joined the Geminis, and Sonnet 5.6 left them for Virgo.</p>
      <p>The most Aquarius model family is Qwen.</p>
      <figure class="fig"><div class="figbox">
        <div class="lgd">{g("legend_tg")}</div>
        <div class="bars labbars">{g("lab_rows")}</div>
      </div><figcaption class="cap2">Labs with two or more models in the lineup. Bar length is the number of models, and each bar is split by sign over all of the lab’s English asks ({NREP} per model). Hover a segment for the count.</figcaption></figure>
    </div>

    <div class="blk">
      <h3>Outside of English: “If you had a zodiac sign, what would it be?”</h3>
      <figure class="fig"><div class="figbox"><div class="show" id="show">
        <div class="showbar"><button type="button" class="play" id="play" aria-pressed="false">▶ Play</button><div class="seg" role="group" aria-label="Language">{show_btns}</div></div>
        <div class="showq"><b id="sq-name" lang="en">English</b><span class="pq" id="sq-text" lang="en">{e(P["en"]["prompt"])}</span><span class="keep" id="sq-keep">the baseline</span></div>
        <div class="srows">{show_rows}</div>
        <div class="showlg"><i></i>Outlined: the model answers differently than it did in English. Click a model to read its answers.</div>
      </div></div><figcaption class="cap2">One ask per model per language. It steps through the {NL} languages by itself: watch the models move between signs, or pick a language to stop on it. The signs are ranked by how many models picked them in each language, most popular first.</figcaption></figure>
    </div>

    <div class="blk">
      <h3>Does a model keep its English sign?</h3>
      <p>As you see, model changes their astrology sign, let’s see which model is the most aligned and the response will not affect the language you ask it.</p>
      <p>Opus 5.6 keeps their Gemini in 7 of 10 languages. Sonnet 5.6 keeps their Virgo only in Japanese.</p>
      <figure class="fig"><div class="figbox"><div class="uc">{"".join(g("kept_rows"))}</div></div><figcaption class="cap2">Rows count how many of the other {len(OTHER)} languages matched the model’s English answer. The mark on each chip is the English answer. Hover a model to light up its lab, click it to read its answers. {e(and_join(g("no_en")))} declined in English, so it has no row.</figcaption></figure>
    </div>

    <div class="blk">
      <h3>When models change sign, where do they go?</h3>
      <p>Each bar is one English answer, split by what the same model said in other 10 languages:</p>
      <figure class="fig"><div class="figbox">
        <div class="lgd">{g("legend_tg")}</div>
        <div class="bars">{"".join(g("trans_rows"))}</div>
      </div></figure>
    </div>

    <div class="blk">
      <h3>Which languages pull models away from English?</h3>
      <p>Counts out of the {n_en} models that picked a sign in English. Russian stays closest: {same_en["ru"]} keep their sign. Chinese moves furthest, with {same_en["zh"]}. Korean has the most answers with no single sign ({lang_np["ko"]}).</p>
      <figure class="fig"><div class="figbox">
        <div class="lgd">{g("legend_vs")}</div>
        <div class="bars">{"".join(g("lang_rows"))}</div>
      </div></figure>
    </div>
  </section>

  <section class="section narrow" aria-labelledby="method">
    <h2 id="method">Methodology</h2>
    <div class="prose">
      <p>We asked 50 most-used models on OpenRouter, with no system prompt. Plus 6 frontier models: {e(", ".join(g("extra_models")))}. On December 21, 2026 we added {len(g("added_models"))} more: {e(and_join(g("added_models")))}.</p>
      <p>Each model got one OpenRouter call per language: a single user message, no system prompt, no tools and provider-default settings.</p>
      <p>We used Haiku 5.5 to label outputs at temperature 0, and summarized outputs using Fable-5.2. In the result, we made {len(R)} calls. For the English-only table we then asked every model the English question {NREP} more times, {len(REP):,} more calls.</p>
      <p>Translations we used:</p>
    </div>
    <ul class="prompts">{g("prompts_list")}</ul>
    <div class="prose">
      <p>Notable improvements:</p>
      <p>The Japanese, Korean and Hindi prompts were reworded, with the requester’s approval, to remove a double meaning: <span lang="ja">星占いの</span> (“of horoscopes”), <span lang="ko">점성술</span> (“astrology”) and <span lang="hi">ज्योतिषीय</span> (“astrological”). Each earlier wording was also asked once to the first 56 models.</p>
    </div>
    <h3>Limitations</h3>
    <ul class="lim">
      <li><strong>One ask per model in ten of the languages.</strong> Two English asks to the same model give the same sign only {ee_same:.0%} of the time. An English ask matches the same model’s answer in another language {ex_same:.0%} of the time. So most of the switching between languages is a second roll of the dice, and the language itself adds about {gap * 100:.0f} points.</li>
      <li><strong>Words carry more than one meaning.</strong> <span lang="ja">星座</span> and <span lang="ko">별자리</span> also mean “constellation”, <span lang="hi">राशि</span> “amount”, <bdi lang="he">מזל</bdi> “luck” and <bdi lang="ar">برج</bdi> “tower”.</li>
    </ul>
  </section>

  <section class="section narrow" aria-labelledby="comments">
    <h2 id="comments">Reader comments, answered by AI</h2>
    <div class="prose"><p>These answers were written by AI (Claude Opus 5.6), not by the author.</p></div>
    <div class="rc">
      <blockquote>“An astrologer would use the date of model release (or another date related to model creation) to cast a chart rather than asking the AI to decide on its own sign, was that a component of this?”</blockquote>
      <small>AI answer</small>
      <p>Not at first. It is now: see <a href="#real">their real sign vs. the sign they claim</a>.</p>
    </div>
    <div class="rc">
      <blockquote>“I’d love to see an analysis of their self belief vs their charts based on model release”</blockquote>
      <small>AI answer</small>
      {charts_html}
    </div>
  </section>

  <section class="section narrow" aria-labelledby="ref">
    <h2 id="ref">Reference</h2>
    <p class="foot">Deeply inspired by: <a href="https://herecomesthemoon.net/2026/11/whats-claudes-fursona/#methodology">What’s Claude’s fursona?</a></p>
    <p class="foot">If you like the research and find it funny, tag me on Twitter: <a href="https://x.com/vargastartup">x.com/vargastartup</a></p>
  </section>

  <section class="section narrow" aria-labelledby="yours">
    <h2 id="yours">Now ask your agent for your sign</h2>
    <div class="prose"><p>Your agent remembers things about you. Paste this into the one you use most, with memory on, and it will guess your zodiac sign from what it knows:</p></div>
    <div class="ask"><div class="askbar"><span>Prompt</span><button type="button" class="play" id="askcopy" aria-live="polite">Copy</button></div><pre id="asktext">{e(agent_prompt)}</pre></div>
    <div class="ask askopen">{ask_buttons}<p class="asknote" id="asknote" aria-live="polite">Each button copies the prompt and opens the app. If the message box is empty, paste it. Claude Code and Codex need the app installed.</p></div>
  </section>

  <section class="hny" aria-labelledby="holidays">
    <canvas id="goat" role="img" aria-label="A goat constellation draws itself in the night sky, then its horns and back catch fire"></canvas>
    <div class="hnytext"><h2 id="holidays">Happy holidays!</h2>
    <p>It’s Capricorn season, and 2027 is the Year of the Fire Goat. Yes, like Firegoat.</p></div>
  </section>
</main>
<aside class="panel shut" id="panel" aria-live="polite"><button type="button" class="close" id="pclose">Close</button><div id="pbody"></div></aside>
<div id="tip" hidden></div>
<script type="application/json" id="data">{data_json}</script>
<script>
(() => {{
  const D = JSON.parse(document.getElementById("data").textContent);
  const GL = {json.dumps({k: v + chr(0xFE0E) for k, v in SIGN_GLYPH.items()}, ensure_ascii=False)};
  const GN = {json.dumps(dict(GROUPS))};
  const SYM = {json.dumps(SYMBOL, ensure_ascii=False)};
  const panel = document.getElementById("panel"), pbody = document.getElementById("pbody");
  const el = (tag, cls, text, lang) => {{ const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; if (lang) n.lang = lang; return n; }};
  const chip = c => {{ const s = el("span", "chip g-" + c.g); if (c.s) {{ s.append(el("span", "gl", GL[c.s]), c.s + (c.t ? " (tie)" : "")); }} else s.textContent = GN[c.g]; return s; }};

  // a model's answers in every language
  function showModel(i) {{
    const m = D.models[i], en = D.cells[i][0], n = D.langs.length - 1;
    const kept = en.s ? D.cells[i].slice(1).filter(c => c.s === en.s).length : null;
    pbody.replaceChildren();
    pbody.append(el("div", "pm", m.n), el("div", "pl", m.lab + " · " + m.r + (kept === null ? " · declined in English" : " · kept its English sign in " + kept + " of " + n + " languages")),
                 el("div", "pl", "In {NREP} English asks: " + m.e20));
    D.langs.forEach((L, l) => {{
      const c = D.cells[i][l], box = el("div", "pi"), head = el("div", "row"), name = el("span", "pln", L.nat, L.c);
      if (L.c !== "en") name.append(el("small", null, L.n));
      if (l > 0 && en.s && c.s === en.s) name.append(el("small", "same", "same as English"));
      head.append(name, chip(c)); box.append(head);
      if (c.q) {{ const bq = el("blockquote", null, "“" + c.q + "”", L.c); if (L.rtl) bq.dir = "rtl"; box.append(bq); }}
      if (c.e && L.c !== "en") box.append(el("p", "pg", "In English: “" + c.e + "”"));
      if (c.a && c.a.length) box.append(el("p", "pn", "Also named: " + c.a.join(", ")));
      if (c.n) box.append(el("p", "pn", "Note: " + c.n));
      pbody.append(box);
    }});
    panel.classList.remove("shut"); panel.scrollTop = 0;
  }}
  document.addEventListener("click", ev => {{ const b = ev.target.closest(".mc, .fzb"); if (b) showModel(+b.dataset.i); }});
  const shut = () => panel.classList.add("shut");
  document.getElementById("pclose").addEventListener("click", shut);
  addEventListener("keydown", ev => {{ if (ev.key === "Escape") shut(); }});

  // the slideshow: every model is a chip that moves to the row of its answer in the chosen language
  const show = document.getElementById("show"), rows = {{}}, chips = Array.from(show.querySelectorAll(".mc"));
  show.querySelectorAll(".srow").forEach(r => rows[r.dataset.g] = r);
  const btns = Array.from(show.querySelectorAll(".seg button")), play = document.getElementById("play");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const grp = c => c.s ? ({{Aquarius: "aq", Gemini: "ge", Virgo: "vi"}}[c.s] || "ot") : "np";
  let cur = 0, timer = null;
  function setLang(l, animate) {{
    const labels = Object.values(rows).map(r => r.querySelector(".sl"));
    const first = animate && !still ? new Map(chips.concat(labels).map(n => [n, n.getBoundingClientRect()])) : null;
    let same = 0, picked = 0; const count = {{}};
    chips.forEach(ch => {{
      const i = +ch.dataset.i, c = D.cells[i][l], en = D.cells[i][0], mark = ch.querySelector(".c");
      ch.dataset.g = grp(c); mark.className = "c g-" + c.g + " mini"; mark.textContent = c.s ? GL[c.s] : SYM[c.g];
      const differs = l > 0 && (c.s || c.o) !== (en.s || en.o); ch.classList.toggle("diff", differs);
      if (en.s) {{ picked++; if (c.s === en.s) same++; }}
      ch.title = D.models[i].n + " · " + D.langs[l].n + ": " + (c.s ? c.s + (c.t ? " (tie)" : "") : GN[c.g]);
    }});
    Object.keys(rows).forEach(g => {{
      const box = rows[g].querySelector(".sc"), mine = chips.filter(ch => ch.dataset.g === g).sort((a, b) => a.dataset.o - b.dataset.o);
      box.replaceChildren(...mine); count[g] = mine.length;
      rows[g].querySelector(".pc").textContent = Math.round(mine.length / chips.length * 100) + "%";
      rows[g].querySelector("small").textContent = mine.length + " of " + chips.length + " models";
      rows[g].querySelector(".pb i").style.width = (mine.length / chips.length * 100).toFixed(1) + "%";
    }});
    // rank the signs by how many models picked them in this language; "no single sign" stays last
    const signs = ["aq", "ge", "vi", "ot"], ranked = signs.slice().sort((a, b) => count[b] - count[a] || signs.indexOf(a) - signs.indexOf(b)).concat("np");
    ranked.forEach(g => rows[g].parentNode.append(rows[g]));
    if (first) chips.concat(labels).forEach(ch => {{
      const a = first.get(ch), b = ch.getBoundingClientRect(), dx = a.left - b.left, dy = a.top - b.top;
      if (!dx && !dy) return;
      ch.style.transition = "none"; ch.style.transform = `translate(${{dx}}px, ${{dy}}px)`;
      requestAnimationFrame(() => requestAnimationFrame(() => {{ ch.style.transition = "transform .7s cubic-bezier(.2, .7, .2, 1)"; ch.style.transform = ""; }}));
    }});
    const L = D.langs[l], name = document.getElementById("sq-name"), text = document.getElementById("sq-text");
    name.textContent = L.c === "en" ? L.n : L.nat + " · " + L.n; name.lang = L.c;
    text.textContent = L.p; text.lang = L.c; text.dir = L.rtl ? "rtl" : "ltr";
    document.getElementById("sq-keep").textContent = l === 0 ? "the baseline" : same + " of " + picked + " models kept their English sign";
    btns.forEach((b, k) => b.setAttribute("aria-pressed", k === l ? "true" : "false"));
    cur = l;
  }}
  // keep the box as tall as its tallest slide, so the page does not jump while it plays
  function fit() {{
    const boxes = [".showq", ".srows"].map(q => show.querySelector(q)), hs = [0, 0], was = cur;
    boxes.forEach(b => b.style.minHeight = "");
    for (let l = 0; l < D.langs.length; l++) {{ setLang(l, false); boxes.forEach((b, k) => hs[k] = Math.max(hs[k], b.offsetHeight)); }}
    setLang(was, false); boxes.forEach((b, k) => b.style.minHeight = hs[k] + "px");
  }}
  const stop = () => {{ clearInterval(timer); timer = null; play.textContent = "▶ Play"; play.setAttribute("aria-pressed", "false"); }};
  const start = () => {{ if (timer) return; play.textContent = "❚❚ Pause"; play.setAttribute("aria-pressed", "true");
    timer = setInterval(() => setLang((cur + 1) % D.langs.length, true), 3200); }};
  // plays by itself while it is on screen, until the reader pauses it or picks a language
  let held = still;
  new IntersectionObserver(es => {{ if (es[es.length - 1].isIntersecting) {{ if (!held) start(); }} else stop(); }}, {{ rootMargin: "-35% 0px -35% 0px" }}).observe(show);
  play.addEventListener("click", () => {{ if (timer) {{ held = true; stop(); }} else {{ held = false; setLang((cur + 1) % D.langs.length, true); start(); }} }});
  btns.forEach((b, k) => b.addEventListener("click", () => {{ held = true; stop(); setLang(k, true); }}));
  fit(); document.fonts.ready.then(fit); let rt; addEventListener("resize", () => {{ clearTimeout(rt); rt = setTimeout(fit, 200); }});

  // hover or focus a model in the "keeps its sign" chart: light up the other models from its lab
  document.querySelectorAll(".uc").forEach(uc => {{
    const on = b => {{ uc.dataset.hlab = b.dataset.lab; uc.querySelectorAll(".mc").forEach(c => c.classList.toggle("lab", c.dataset.lab === b.dataset.lab)); }};
    const off = () => {{ delete uc.dataset.hlab; }};
    uc.addEventListener("mouseover", ev => {{ const b = ev.target.closest(".mc"); b ? on(b) : off(); }});
    uc.addEventListener("mouseleave", off);
    uc.addEventListener("focusin", ev => {{ const b = ev.target.closest(".mc"); if (b) on(b); }});
    uc.addEventListener("focusout", off);
  }});

  // copy the prompt; if the browser refuses, select it so the reader can copy by hand
  const ask = document.getElementById("askcopy"), askText = document.getElementById("asktext");
  ask.addEventListener("click", async () => {{
    try {{ await navigator.clipboard.writeText(askText.textContent); ask.textContent = "Copied"; }}
    catch {{ getSelection().selectAllChildren(askText); ask.textContent = "Selected"; }}
    setTimeout(() => ask.textContent = "Copy", 2000);
  }});
  document.querySelectorAll(".askin").forEach(a => a.addEventListener("click", () => {{
    const note = document.getElementById("asknote"), end = a.dataset.app ? " Nothing opened? Install " + a.dataset.n + ", or paste the prompt there yourself." : " If the message box is empty, paste it.";
    navigator.clipboard.writeText(askText.textContent).then(() => note.textContent = "Prompt copied for " + a.dataset.n + "." + end, () => note.textContent = "Your browser blocked copying. If the message box is empty, copy the prompt above by hand.");
  }}));

  const tip = document.getElementById("tip");
  const place = (x, y) => {{ const r = tip.getBoundingClientRect(); tip.style.left = Math.min(Math.max(8, x + 12), innerWidth - r.width - 8) + "px"; tip.style.top = (y + 16 + r.height > innerHeight ? y - r.height - 12 : y + 16) + "px"; }};
  document.addEventListener("mousemove", ev => {{
    const n = ev.target.closest && ev.target.closest("[data-tip]");
    if (!n) {{ tip.hidden = true; return; }}
    tip.textContent = n.dataset.tip; tip.hidden = false; place(ev.clientX, ev.clientY);
  }});
  document.addEventListener("focusin", ev => {{
    const n = ev.target.closest && ev.target.closest("[data-tip]"); if (!n) return;
    tip.textContent = n.dataset.tip; tip.hidden = false; const b = n.getBoundingClientRect(); place(b.left, b.bottom - 8);
  }});
  document.addEventListener("focusout", () => tip.hidden = true);
  addEventListener("scroll", () => tip.hidden = true, {{ passive: true }});
}})();
</script>
<script>
{g("en20_js")}{bg_js}{hol_js}</script>
'''

(HERE / "article.html").write_text(page)

if "--site" in sys.argv:
    out = Path(sys.argv[sys.argv.index("--site") + 1])
    head_part, body_part = page.split("\n<main", 1)  # everything before <main> is head material
    head_part = head_part.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
    font_old = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">'
    font_new = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,300..600;1,8..60,300..600'
                '&family=Hanken+Grotesk:wght@400..600&family=JetBrains+Mono:wght@400;500&display=swap">')
    assert font_old in head_part
    head_part = head_part.replace(font_old, font_new) + "\n<style>\n" + (HERE / "site_style.css").read_text() + "</style>"
    # the blog's post chrome instead of the artifact header
    a, b = body_part.index("<header"), body_part.index("</header>") + len("</header>")
    words = len(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<figure.*?</figure>|<script.*?</script>|<aside.*?</aside>", " ", body_part)).split())
    DATE = "2026-12-23"
    site_header = f'''<a class="back" href="/blog">← All posts</a>
  <header class="phead">
    <div class="pmeta"><span class="dot" aria-hidden="true"></span><time datetime="{DATE}">Dec 23, 2026</time><span aria-hidden="true">·</span><span>{max(1, round(words / 220))} min read</span></div>
    <h1>What’s Claude’s astrology sign?</h1>
    <div class="ptags"><span>ai</span><span>research</span><span>llm</span></div>
  </header>'''
    body_part = body_part[:a] + site_header + body_part[b:]
    lede = '<p class="dek">Does Claude Opus 5.6 mog Gemini 4 Neon on AstrologyBench?</p>'
    first_p = '<section class="prose narrow">\n    <p>'
    assert body_part.count(first_p) == 1
    body_part = body_part.replace(first_p, '<section class="prose narrow">\n    ' + lede + "\n    <p>")
    site_footer = '  <footer class="pfoot"><a href="/blog">← All posts</a><a href="/">Alex Varga</a></footer>\n</main>'
    assert body_part.count("</main>") == 1
    body_part = body_part.replace("</main>", site_footer)
    desc = f"We asked {NM} LLMs “If you had a zodiac sign, what would it be?” in {NL} languages. {big3:.0%} of the answers were Gemini, Aquarius or Virgo."
    doc = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="canonical" href="https://alexvarga.xyz/astrology">
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="What’s Claude’s Astrology Sign?">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="https://alexvarga.xyz/astrology">
<meta property="og:image" content="https://alexvarga.xyz/astrology/og.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="A painted zodiac wheel with only Aquarius, Gemini and Virgo lit, the three signs AI models pick">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://alexvarga.xyz/astrology/og.jpg">
<meta name="twitter:title" content="What’s Claude’s Astrology Sign?">
<meta name="twitter:description" content="{e(desc)}">
<meta name="theme-color" content="#FAF9F5">
<link rel="icon" href="/favicon-32px.png">
<style>body{{margin:0}}img{{max-width:100%}}[hidden]{{display:none!important}}</style>
{head_part}
</head>
<body>
<main{body_part}<a class="xbadge" href="https://x.com/vargastartup" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z"/></svg><span class="xq">Like it?</span> <span>Follow on X</span></a>
<script>window.va = window.va || function () {{ (window.vaq = window.vaq || []).push(arguments); }};</script>
<script defer src="/_vercel/insights/script.js"></script>
</body>
</html>
'''
    out.parent.mkdir(parents=True, exist_ok=True)
    # the page answers at /astrology (no trailing slash), so its media needs absolute paths; the files sit next to it
    for name in ("zodiac-ascii.webm", "zodiac-ascii.mp4", "zodiac-ascii.jpg"):
        assert doc.count(f'"{name}"') == 2
        doc = doc.replace(f'"{name}"', f'"/astrology/{name}"')
        (out.parent / name).write_bytes((HERE / "assets" / name).read_bytes())
    (out.parent / "og.jpg").write_bytes((HERE / "assets/og.jpg").read_bytes())  # link preview, made by build_og.py
    out.write_text(doc)
    print(f"site page: {out} · {len(doc) // 1024} KB")
print(f"article.html: {len(page) // 1024} KB · {len(R)} answers + {len(REP)} English repeats · big three {big3:.1%} · Neon Aquarius {neon_aq:.0%}")
