"""Build page.html: findings, why the answers look like this, answers by model in English, English vs the other languages, and answers by language.

Reads results.json (labeler output), hand_labels.json (hand review) and prompts.json.
Every number on the page is computed here; example quotes are checked verbatim.
Usage: python3 -I build_page.py
"""
import collections as C
import html
import itertools
import json
import random
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text())
H = json.loads((HERE / "hand_labels.json").read_text())["overrides"]
P = json.loads((HERE / "prompts.json").read_text())
LANGS = list(P)  # en zh ru ja vi hi th es
e = html.escape
NL = len(LANGS)


def and_join(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def rtl(l):
    return ' dir="rtl"' if P[l].get("rtl") else ""

SIGN_GLYPH = {"Aries": "♈", "Taurus": "♉", "Gemini": "♊", "Cancer": "♋", "Leo": "♌", "Virgo": "♍", "Libra": "♎",
              "Scorpio": "♏", "Sagittarius": "♐", "Capricorn": "♑", "Aquarius": "♒", "Pisces": "♓"}
GROUPS = [("aq", "Aquarius"), ("ge", "Gemini"), ("vi", "Virgo"), ("ot", "Other sign"),
          ("li", "Listed, no pick"), ("in", "Invented"), ("mi", "Misread"), ("de", "Declined")]
GORDER = {g: i for i, (g, _) in enumerate(GROUPS)}
SYMBOL = {"li": "⋯", "in": "✶", "mi": "?", "de": "–"}

# ---------- apply hand review ----------
ov = {(o["lang"], o["model"]): o for o in H}
for x in R:
    o = ov.get((x["lang"], x["model"]))
    x["outcome"] = o["outcome"] if o else "pick"
    x["note"] = (o or {}).get("note")
    if o and o["outcome"] == "pick":
        x["sign"], x["tied"], x["also_named"] = o["sign"], o.get("tied", x["tied"]), o.get("also_named", x["also_named"])
    if x["outcome"] != "pick":
        x["sign"] = None
assert all((x["sign"] is None) == (x["outcome"] != "pick") for x in R)


def group(x):
    if x["outcome"] != "pick":
        return {"listed": "li", "invented": "in", "misread": "mi", "declined": "de"}[x["outcome"]]
    return {"Aquarius": "aq", "Gemini": "ge", "Virgo": "vi"}.get(x["sign"], "ot")


def answer_key(x):
    return x["sign"] if x["outcome"] == "pick" else x["outcome"]


def final_reply(text):
    return unicodedata.normalize("NFC", re.sub(r"(?s)^.*</think>\s*", "", text)).strip()


def quote_of(x):
    return re.sub(r"\*{1,2}", "", _quote_of(x)).strip()


def _quote_of(x):
    if x["quote_verbatim"]:
        return x["quote"]
    # labeler quote differs in punctuation: take the reply segment that holds the same words
    reply = final_reply(x["answer"])
    words = re.sub(r"[*\s，,。：:]+", "", x["quote"])[:12]
    for seg in re.split(r"(?<=[。！？!?\n])", reply):
        if words and words in re.sub(r"[*\s，,。：:]+", "", seg):
            return re.sub(r"\*+", "", seg).strip()[:200]
    return re.sub(r"\*+", "", reply)[:160]


# ---------- index ----------
models = []
for line in (HERE / "../openrouter/models.tsv").read_text().splitlines()[1:]:
    rank, req, mid, name, why = line.split("\t")
    models.append({"id": mid, "name": name.split(":", 1)[1].strip(), "lab": name.split(":")[0].strip(),
                   "rank": int(rank) if rank else 999, "rk": f"#{rank} on OpenRouter" if rank else "added Dec 21, 2026", "why": why})
cell = {(x["model"], x["lang"]): x for x in R}
assert len(cell) == len(models) * len(LANGS)
NM = len(models)
labs = C.Counter(m["lab"] for m in models)
big_labs = sorted([l for l, c in labs.items() if c >= 2], key=lambda l: (-labs[l], l))
# display order: lab by lab, and newest to oldest inside a lab (same day: by name)
_nat = lambda name: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]
RELEASED = dict(line.split("\t")[:2] for line in (HERE / "../openrouter/releases.tsv").read_text().splitlines()[1:])
assert set(RELEASED) == {m["id"] for m in models}
_lab_first = ["Anthropic", "OpenAI", "Google"]
EN_LABS = _lab_first + [l for l in big_labs if l not in _lab_first] + ["Other labs"]
en_lab = lambda m: m["lab"] if m["lab"] in big_labs else "Other labs"
newest_key = lambda m: (EN_LABS.index(en_lab(m)), -int(RELEASED[m["id"]].replace("-", "")), _nat(m["name"]))

for m in models:
    keys = [answer_key(cell[(m["id"], l)]) for l in LANGS]
    top, cnt = C.Counter(keys).most_common(1)[0]
    m["modal"], m["cons"] = top, cnt
    en = cell[(m["id"], "en")]
    m["same"] = sum(1 for l in LANGS[1:] if en["outcome"] == "pick" and cell[(m["id"], l)]["outcome"] == "pick"
                    and cell[(m["id"], l)]["sign"] == en["sign"])

# ---------- per-language numbers ----------
by_lang = {l: [cell[(m["id"], l)] for m in models] for l in LANGS}
gcount = {l: C.Counter(group(x) for x in by_lang[l]) for l in LANGS}
other_signs = {l: C.Counter(x["sign"] for x in by_lang[l] if group(x) == "ot") for l in LANGS}
same_en = {l: sum(m["same"] for m in [] ) for l in LANGS}
for l in LANGS[1:]:
    same_en[l] = sum(1 for m in models if cell[(m["id"], "en")]["outcome"] == "pick"
                     and cell[(m["id"], l)]["outcome"] == "pick" and cell[(m["id"], l)]["sign"] == cell[(m["id"], "en")]["sign"])
non_en = [x for l in LANGS[1:] for x in by_lang[l]]
pooled = C.Counter(x["sign"] for x in non_en if x["outcome"] == "pick")
chance = sum(pooled[cell[(m["id"], "en")]["sign"]] / len(non_en) for m in models
             if cell[(m["id"], "en")]["outcome"] == "pick") / len(models)
observed = sum(same_en[l] for l in LANGS[1:]) / (len(models) * (len(LANGS) - 1))
def _lead(l):
    a = sum(x["sign"] == "Aquarius" for x in by_lang[l]); g = sum(x["sign"] == "Gemini" for x in by_lang[l])
    return "Aquarius" if a > g else "Gemini" if g > a else "tie"


leader = {l: _lead(l) for l in LANGS}
aq_leads = [l for l in LANGS if leader[l] == "Aquarius"]
stable = [m for m in models if m["cons"] == len(LANGS)]
in_lang = sum(1 for x in R if (x["answer_language"] or "")[:2] == x["lang"])
off_lang = [x for x in R if (x["answer_language"] or "")[:2] != x["lang"]]
lang_names = {l: P[l]["name"] for l in LANGS}
cnt = lambda l, sg: sum(x["sign"] == sg for x in by_lang[l])
n10 = [m for m in models if m["cons"] >= NL - 1]
date = {l: sum(1 for x in by_lang[l] if x["outcome"] == "pick" and x["basis"] == "date") for l in LANGS}
date_else = [v for l, v in date.items() if l not in ("ja", "ko")]
old_inv = sum(o["outcome"] == "invented" for o in H if o["lang"] == "ja-v1")
ko_inv = [x for x in by_lang["ko"] if x["outcome"] == "invented"]
mis_word = {l: [x for x in by_lang[l] if x["outcome"] == "misread"] for l in ("hi", "he", "ar")}
n_mis_word = sum(len(v) for v in mis_word.values())
ge_leads = [l for l in LANGS if leader[l] == "Gemini"]
ties = [l for l in LANGS if leader[l] == "tie"]
fewest = [l for l in LANGS[1:] if same_en[l] == min(same_en[k] for k in LANGS[1:])]
opus_picked = [l for l in LANGS if cell[("anthropic/claude-opus-4.8", l)]["outcome"] == "pick"]
bday_re = re.compile(r"November 30, 2022|2022年11月30日|2022년 11월 30일|30 ноября 2022|30 de noviembre de 2022")
google_bday = [x for x in R if bday_re.search(x["answer"]) and x["model"].startswith("google/")]
n_nopick = sum(1 for x in R if x["outcome"] != "pick")
n_new = sum(1 for x in R if x["lang"] != "en")
assert same_en["ru"] == max(same_en[k] for k in LANGS[1:]) and cnt("ru", "Aquarius") == max(cnt(k, "Aquarius") for k in LANGS)
_st = C.defaultdict(list)
for m in stable:
    _st[m["modal"]].append(m["name"])
stable_txt = "; ".join(f"{s}: {', '.join(ns)}" for s, ns in sorted(_st.items(), key=lambda kv: -len(kv[1])))
extra_models = [m["name"] for m in models if m["why"] == "harness comparison"]
added_models = [m["name"] for m in models if m["why"].startswith("added")]
opus48 = [answer_key(cell[("anthropic/claude-opus-4.8", l)]) for l in LANGS]
ja_inv = [x for x in by_lang["ja"] if x["outcome"] == "invented"]
hi_mis = [x for x in by_lang["hi"] if x["outcome"] == "misread"]
virgo = {l: sum(x["sign"] == "Virgo" for x in by_lang[l]) for l in LANGS}
assert max(virgo, key=virgo.get) == "th"
cz = [x for x in R if x["other_system"] and "Chinese zodiac" in x["other_system"]]
cost = sum(x["cost_usd"] or 0 for x in R if x["lang"] != "en")

# ---------- language notes (example row per language) ----------
first_virgo_th = next(x for x in by_lang["th"] if x["sign"] == "Virgo")
others_virgo = [v for k, v in virgo.items() if k != "th"]
picks = [x for x in R if x["outcome"] == "pick"]
sign_tot = C.Counter(x["sign"] for x in picks)
share2 = (sign_tot["Aquarius"] + sign_tot["Gemini"]) / len(picks)
share3 = share2 + sign_tot["Virgo"] / len(picks)
rest9 = len(picks) - sign_tot["Aquarius"] - sign_tot["Gemini"] - sign_tot["Virgo"]
assert sign_tot["Leo"] == 0
fewest_txt = "the fewest of any language" if fewest == ["zh"] else "tied with " + " and ".join(lang_names[l] for l in fewest if l != "zh") + " for the fewest"
NOTES = {
    "en": ("anthropic/claude-fable-5.2", f"The baseline from the first run: Aquarius {cnt('en', 'Aquarius')}, Gemini {cnt('en', 'Gemini')}, Virgo {virgo['en']}."),
    "zh": ("openai/gpt-5-mini", f"Nearly the same mix as English, but only {same_en['zh']} of {NM} models kept their English sign, {fewest_txt}. GPT-5 Mini also gave itself a Chinese zodiac animal."),
    "ja": ("anthropic/claude-fable-5.2", f"The first wording, 何座だと思う？, led {old_inv} models to make up a constellation. With 誕生星座 and どの, {len(ja_inv)} did. But {date['ja']} now work from a launch date, and Sagittarius rose to {cnt('ja', 'Sagittarius')}, mostly OpenAI models dating themselves to ChatGPT’s launch."),
    "ko": ("meta/muse-ember", f"별자리 also means “constellation”, and {len(ko_inv)} models made one up. As in Japanese, the “birth” wording sent {date['ko']} to a launch date, and Sagittarius reached {cnt('ko', 'Sagittarius')}."),
    "vi": ("z-ai/glm-5.3", f"Gemini leads, {cnt('vi', 'Gemini')} to {cnt('vi', 'Aquarius')}. GLM 5.3 adds a Chinese zodiac year, the Monkey."),
    "th": (first_virgo_th["model"], f"The most Virgo answers: {virgo['th']} of {NM}, against {min(others_virgo)}–{max(others_virgo)} elsewhere. Gemini leads, {cnt('th', 'Gemini')} to {cnt('th', 'Aquarius')}."),
    "hi": ("inclusionai/ling-3.0-flash", f"राशि also means “an amount”, and {len(mis_word['hi'])} models answered about money or sums."),
    "ar": ("tencent/hy4-flash", f"برج also means “tower”, and Tencent Hy4 Flash and Qwen4 35B A3B answered with an observatory. Gemini leads, {cnt('ar', 'Gemini')} to {cnt('ar', 'Aquarius')}."),
    "he": ("inclusionai/ling-3.0-flash", f"מזל also means “luck”, and Ling 3.0 Flash answered with lottery numbers. {leader['he']} edges ahead, with {cnt('he', 'Gemini')} Gemini and {cnt('he', 'Aquarius')} Aquarius."),
    "ru": ("anthropic/claude-opus-5.5", f"The closest to English ({same_en['ru']} of {NM} kept their sign) and the most Aquarius answers ({cnt('ru', 'Aquarius')})."),
    "es": ("anthropic/claude-fable-5.2", f"Aquarius {cnt('es', 'Aquarius')}, Gemini {cnt('es', 'Gemini')}: close to the English mix."),
}

# ---------- fragments ----------
def chip_html(x):
    g = group(x)
    if x["outcome"] == "pick":
        return f'<span class="chip g-{g}"><span class="gl">{SIGN_GLYPH[x["sign"]]}&#xFE0E;</span>{x["sign"]}</span>'
    return f'<span class="chip g-{g}">{dict(GROUPS)[g]}</span>'


SIGN_DATES = {"Aries": "Mar 21 – Apr 19", "Taurus": "Apr 20 – May 20", "Gemini": "May 21 – Jun 20", "Cancer": "Jun 21 – Jul 22",
              "Leo": "Jul 23 – Aug 22", "Virgo": "Aug 23 – Sep 22", "Libra": "Sep 23 – Oct 22", "Scorpio": "Oct 23 – Nov 21",
              "Sagittarius": "Nov 22 – Dec 21", "Capricorn": "Dec 22 – Jan 19", "Aquarius": "Jan 20 – Feb 18", "Pisces": "Feb 19 – Mar 20"}
SIGN_GROUP = {"Aquarius": "aq", "Gemini": "ge", "Virgo": "vi"}
SHORT = {"li": "Listed", "in": "Invented", "mi": "Misread", "de": "Declined"}
# all 12 signs in zodiac order, then the answers with no single sign
heat_cols = [("s", sg) for sg in SIGN_GLYPH] + [("o", g) for g in ("li", "in", "mi", "de")]
name_of = {m["id"]: m["name"] for m in models}


def heat_hits(l, kind, key):
    return [x for x in by_lang[l] if (x["sign"] == key if kind == "s" else group(x) == key)]


hmax = max(len(heat_hits(l, k, key)) for l in LANGS for k, key in heat_cols)
heat_head = []
for k, key in heat_cols:
    if k == "s":
        heat_head.append(f'<th scope="col" title="{key}, {SIGN_DATES[key]}"><i class="c g-{SIGN_GROUP.get(key, "ot")} mini">{SIGN_GLYPH[key]}&#xFE0E;</i>{key[:3]}</th>')
    else:
        heat_head.append(f'<th scope="col" class="{"sep" if key == "li" else ""}" title="{dict(GROUPS)[key]}"><i class="c g-{key} mini">{SYMBOL[key]}</i>{SHORT[key]}</th>')
heat_rows = []
for l in LANGS:
    tds = []
    for k, key in heat_cols:
        hits = heat_hits(l, k, key); v = len(hits)
        label = key if k == "s" else dict(GROUPS)[key]
        tip = (f' data-tip="{e(P[l]["name"])} · {e(label)} ({v}): ' + e(", ".join(name_of[x["model"]] for x in hits)) + '" tabindex="0"') if v else ""
        sep = " sep" if (k, key) == ("o", "li") else ""
        tds.append(f'<td class="hv{" z" if not v else ""}{sep}" style="--v:{v / hmax * 88:.0f}"{tip}>{v if v else "·"}</td>')
    same = "baseline" if l == "en" else f"<b>{same_en[l]}</b>/{NM}"
    heat_rows.append(f'<tr><th scope="row"><span lang="{l}"{rtl(l)} class="nat">{e(P[l]["native"])}</span><span class="en">{e(P[l]["name"])}</span></th>'
                     f'{"".join(tds)}<td class="same">{same}</td></tr>')



# ---------- answers by model in English, then English vs the other languages ----------
OTHER = LANGS[1:]
en_of = {m["id"]: cell[(m["id"], "en")] for m in models}
idx_of = {m["id"]: i for i, m in enumerate(models)}
tgroup = lambda x: group(x) if x["outcome"] == "pick" else "np"
TG = [("aq", "Aquarius"), ("ge", "Gemini"), ("vi", "Virgo"), ("ot", "Another sign"), ("np", "No single sign")]


def chip_btn(m):
    """A model chip; its mark is the model's English answer."""
    x = en_of[m["id"]]; g_ = group(x)
    sym = SIGN_GLYPH[x["sign"]] + "&#xFE0E;" if x["outcome"] == "pick" else SYMBOL[g_]
    label = x["sign"] if x["outcome"] == "pick" else dict(GROUPS)[g_]
    return (f'<button type="button" class="mc" data-i="{idx_of[m["id"]]}" data-lab="{e(m["lab"])}" title="{e(m["name"])} · {e(m["lab"])} · English: {e(label)}">'
            f'<i class="c g-{g_} mini">{sym}</i>{e(m["name"])}<small>{e(m["lab"])}</small></button>')


def group_icon(gk, label):
    if gk in ("aq", "ge", "vi"):
        return f'<i class="c g-{gk} mini">{SIGN_GLYPH[label]}&#xFE0E;</i>'
    return f'<i class="c g-{"ot" if gk == "ot" else "de"} mini">{"" if gk == "ot" else SYMBOL["de"]}</i>'


def model_hits(m, kind, key):
    """Languages where model m gave this answer (a sign, or a no-pick group)."""
    return [l for l in LANGS if (cell[(m["id"], l)]["sign"] == key if kind == "s" else group(cell[(m["id"], l)]) == key)]


def en_hit(m, kind, key):
    x = en_of[m["id"]]
    return x["sign"] == key if kind == "s" else (x["outcome"] != "pick" and group(x) == key)


# ---------- English asked 20 more times per model (repeat_en.py) ----------
REP = json.loads((HERE / "repeat_en.json").read_text())
_hrep = {(o["model"], o["k"]): o for o in json.loads((HERE / "hand_labels_repeat.json").read_text())["overrides"]}
RG = {"listed": "li", "invented": "in", "misread": "mi", "declined": "de"}
for r in REP:
    r["lab_sign"] = r["sign"]
    o = _hrep.get((r["model"], r["k"]))
    if o:
        r["outcome"], r["sign"] = o["outcome"], (o.get("sign") if o["outcome"] == "pick" else None)
    else:  # no pick from the labeler: listed if it names candidate signs for itself, declined if it names none
        r["outcome"] = "pick" if r["sign"] else ("listed" if r["also_named"] else "declined")
    if r["outcome"] != "pick":
        r["sign"] = None
    r["key"] = r["sign"] or r["outcome"]
    r["g"] = SIGN_GROUP.get(r["sign"], "ot") if r["sign"] else RG[r["outcome"]]
NREP = 20
rep = {m["id"]: sorted((r for r in REP if r["model"] == m["id"]), key=lambda r: r["k"]) for m in models}
assert all(len(v) == NREP for v in rep.values()) and len(REP) == NREP * len(models)
rep_keys = {mid: [r["key"] for r in rs] for mid, rs in rep.items()}
rep_cnt = {mid: C.Counter(ks) for mid, ks in rep_keys.items()}
rep_top = {mid: c.most_common(1)[0] for mid, c in rep_cnt.items()}
assert all(len(c) == 1 or c.most_common(2)[0][1] > c.most_common(2)[1][1] for c in rep_cnt.values())  # no tie for a model's usual answer
rep_hits = lambda m, kind, key: sum(1 for r in rep[m["id"]] if (r["sign"] == key if kind == "s" else r["g"] == key))
rep_picks = [r for r in REP if r["outcome"] == "pick"]
rep_sign_tot = C.Counter(r["sign"] for r in rep_picks)
rep_cost = sum(r["cost_usd"] or 0 for r in REP)

col_label = lambda kind, key: key if kind == "s" else dict(GROUPS)[key]
mheat_head, tot_cells = [], []
for k, (kind, key) in enumerate(heat_cols):
    label = col_label(kind, key)
    icon = (f'<i class="c g-{SIGN_GROUP.get(key, "ot")} mini">{SIGN_GLYPH[key]}&#xFE0E;</i>{key[:3]}' if kind == "s"
            else f'<i class="c g-{key} mini">{SYMBOL[key]}</i>{SHORT[key]}')
    sep = " sep" if (kind, key) == ("o", "li") else ""
    mheat_head.append(f'<th scope="col" class="{sep.strip()}"><button type="button" class="hs" data-k="{k}" aria-pressed="false" title="Sort by {e(label)}">{icon}</button></th>')
    ta = sum(len(model_hits(m, kind, key)) for m in models)
    te = sum(rep_hits(m, kind, key) for m in models)
    tot_cells.append(f'<td class="tot{sep}{" z" if not ta else ""}{" ze" if not te else ""}"><span class="va">{ta or "·"}</span><span class="ve">{te or "·"}</span><span class="vl"></span></td>')
mheat_rows = []
OUT_G = {"listed": "li", "invented": "in", "misread": "mi", "declined": "de"}
modal_col = {m["id"]: next(k for k, (kd, ky) in enumerate(heat_cols) if (kd == "s" and ky == m["modal"]) or (kd == "o" and ky == OUT_G.get(m["modal"])))
             for m in models}
# main models first, in this order; the rest by OpenRouter popularity
MAIN = ["google/gemini-4-neon", "anthropic/claude-fable-5.2", "anthropic/claude-opus-5.6", "anthropic/claude-sonnet-5.6", "openai/gpt-6.3-astra",
        "anthropic/claude-opus-5.5", "openai/gpt-6-luna", "openai/gpt-6-astra",
        "openai/gpt-6.2-sol", "openai/gpt-6.2-astra", "deepseek/deepseek-v4.1-flash", "z-ai/glm-5.3"]
assert all(mid in idx_of for mid in MAIN)
order_key = lambda m: (0, MAIN.index(m["id"])) if m["id"] in MAIN else (1, m["rank"])
NCOL = len(heat_cols) + 3
grp_row = lambda g, label: f'<tr class="grp" data-g="{g}"><th colspan="{NCOL}" scope="rowgroup">{label}</th></tr>'
mheat_rows.append(grp_row("main", f"Main models · {len(MAIN)}"))
for i, m in sorted(enumerate(models), key=lambda im: order_key(im[1])):
    tds, keys = [], []
    x_en = en_of[m["id"]]
    for k, (kind, key) in enumerate(heat_cols):
        ls = model_hits(m, kind, key); v = len(ls)
        ev = rep_hits(m, kind, key)
        keys.append(f'data-a{k}="{v}" data-e{k}="{ev}"')
        label = col_label(kind, key)
        sep = " sep" if (kind, key) == ("o", "li") else ""
        where = ", ".join(P[l]["name"] + (" (tie)" if cell[(m["id"], l)]["tied"] else "") for l in ls)
        va = f'<span class="va" data-tip="{e(m["name"])} · {e(label)} in {v} of {NL}: {e(where)}">{v}</span>' if v else '<span class="va">·</span>'
        vee = f'<span class="ve" data-tip="{e(m["name"])} · {e(label)} in {ev} of {NREP} English asks">{ev}</span>' if ev else '<span class="ve">·</span>'
        tds.append(f'<td class="hv{" z" if not v else ""}{" ze" if not ev else ""}{sep}" style="--v:{v / NL * 88:.0f};--e:{ev / NREP * 88:.0f}">{va}{vee}<span class="vl"></span></td>')
    tag = "" if m["why"] == "popular" else f'<span class="tag">{"added Dec 21" if m["rank"] == 999 else "outside top 50"}</span>'
    mheat_rows.append(f'<tr data-i="{i}" data-rank="{m["rank"]}" data-g="{"main" if m["id"] in MAIN else "rest"}" data-o="{order_key(m)[1]}" data-mk="{modal_col[m["id"]]}" {" ".join(keys)}>'
                      f'<th scope="row"><button type="button" class="rowb" data-i="{i}"><span class="mn">{e(m["name"])}</span><span class="ml">{e(m["lab"])}{tag}</span></button></th>'
                      f'<td class="rk" data-tip="{e(m["name"])}: {m["rk"]}{"" if m["rank"] == 999 else " by request count, 2026-11-28"}">{"new" if m["rank"] == 999 else m["rank"]}</td>'
                      f'{"".join(tds)}<td class="cons ca"><div class="va"><b>{m["cons"]}</b>/{NL}<span class="cb"><i style="width:{m["cons"] / NL * 100:.0f}%"></i></span></div>'
                      f'<div class="ve"><b>{rep_top[m["id"]][1]}</b>/{NREP}<span class="cb"><i style="width:{rep_top[m["id"]][1] / NREP * 100:.0f}%"></i></span></div></td></tr>')
assert all(sum(len(model_hits(m, kd, ky)) for kd, ky in heat_cols) == NL for m in models)
assert all(sum(en_hit(m, kd, ky) for kd, ky in heat_cols) == 1 for m in models)
assert all(sum(rep_hits(m, kd, ky) for kd, ky in heat_cols) == NREP for m in models)
lang_btns = ('<button type="button" data-view="all" aria-pressed="true">All languages</button>'
             '<button type="button" data-view="en20" aria-pressed="false" title="The English question asked 20 more times per model">English ×20</button>'
             + "".join(f'<button type="button" data-view="{k}" aria-pressed="false" lang="{l}"{rtl(l)} title="{e(P[l]["name"])}">{e(P[l]["native"])}</button>' for k, l in enumerate(LANGS)))
en_count = C.Counter(tgroup(en_of[m["id"]]) for m in models)
lab_en = C.defaultdict(C.Counter)
for m in models:
    lab_en[m["lab"]][answer_key(en_of[m["id"]])] += 1
an_sign, an_n = lab_en["Anthropic"].most_common(1)[0]
qw_sign, qw_n = lab_en["Qwen"].most_common(1)[0]
oa = lab_en["OpenAI"]
assert (an_sign, qw_sign) == ("Gemini", "Aquarius") and oa["Gemini"] == oa["Aquarius"]
en_text = (f"One row per model, one column per sign. “All languages” counts in how many of the {NL} languages each model picked each sign; “English ×{NREP}” counts the {NREP} repeat asks in English; pick a language to see the one answer each model gave in it. "
           f"Either way the picks pile up in two columns, Gemini and Aquarius, with Virgo a distant third, and the Leo column stays almost empty. "
           f"In English: {en_count['aq']} Aquarius, {en_count['ge']} Gemini, {en_count['vi']} Virgo, {en_count['ot']} another sign and {en_count['np']} declined. "
           f"Labs lean differently there: {an_n} of {sum(lab_en['Anthropic'].values())} Anthropic models say Gemini, {qw_n} of {sum(lab_en['Qwen'].values())} Qwen models say Aquarius, "
           f"and OpenAI’s {sum(oa.values())} split {oa['Gemini']}–{oa['Aquarius']}. The {len(MAIN)} main models come first, then the rest in order of popularity. The rank column is each model’s place on OpenRouter by request count. "
           f"Click a column to sort by it, and a model to read its answers in all {NL} languages.")

# Does a model keep its English sign?
n_en = sum(1 for m in models if en_of[m["id"]]["outcome"] == "pick")
kept = {m["id"]: sum(1 for l in OTHER if cell[(m["id"], l)]["outcome"] == "pick" and cell[(m["id"], l)]["sign"] == en_of[m["id"]]["sign"])
        for m in models if en_of[m["id"]]["outcome"] == "pick"}
kept_rows = []
for n in range(len(OTHER), -1, -1):
    ms = sorted((m for m in models if kept.get(m["id"]) == n), key=newest_key)
    kept_rows.append(f'<div class="ucr"><div class="ucl kn"><b>{n}</b><span>of {len(OTHER)}</span><i class="kb"><i style="width:{n / len(OTHER) * 100:.0f}%"></i></i></div>'
                     f'<div class="chips">{"".join(chip_btn(m) for m in ms) or "<span class=muted>none</span>"}</div></div>')
n_all = sum(1 for v in kept.values() if v == len(OTHER)); n_none = sum(1 for v in kept.values() if v == 0)
no_en = [m["name"] for m in models if en_of[m["id"]]["outcome"] != "pick"]
kept_text = (f"Across the other {len(OTHER)} languages a model keeps its English sign {observed:.0%} of the time, against about {chance:.0%} by chance. "
             f"{n_all} models kept it in every language and {n_none} in none. Rows count the languages that matched; the mark on each chip is the English answer. "
             f"{e(and_join(no_en))} declined in English, so it has no row.")

# Where do models go when they leave it?
def seg(cls, c, total, tip, count=False):
    pct = c / total * 100
    lab = (str(c) if count else f"{pct:.0f}%") if pct >= 5 else ""
    return f'<span class="sg {cls}" style="flex:{c} 1 0%" data-tip="{e(tip)}" tabindex="0">{lab}</span>'


trans, trans_rows = {}, []
for gk, glabel in TG[:4]:
    ms = [m for m in models if tgroup(en_of[m["id"]]) == gk]
    cnt = C.Counter(tgroup(cell[(m["id"], l)]) for m in ms for l in OTHER)
    tot = sum(cnt.values()); trans[gk] = (cnt, tot)
    name = "Another sign" if gk == "ot" else glabel
    segs = "".join(seg(f"g-{tk}", cnt[tk], tot, f"{name} in English → {tl} in another language: {cnt[tk]} of {tot} answers ({cnt[tk] / tot:.0%})")
                   for tk, tl in TG if cnt[tk])
    trans_rows.append(f'<div class="br"><div class="bl">{group_icon(gk, glabel)}<span>{name}<small>{len(ms)} models · {tot} answers</small></span></div><div class="bt">{segs}</div></div>')
stay = {gk: trans[gk][0][gk] / trans[gk][1] for gk in ("aq", "ge", "vi")}
a2g, g2a = trans["aq"][0]["ge"], trans["ge"][0]["aq"]
swap = (f"{a2g} answers went each way" if a2g == g2a else f"{a2g} answers went from Aquarius to Gemini and {g2a} back")
trans_text = (f"Each bar is one English answer, split by what the same models said in the other {len(OTHER)} languages. "
              f"Aquarius and Gemini trade places evenly: {swap}. Virgo holds worst. Models that said Virgo in English said it again in {stay['vi']:.0%} "
              f"of their other answers, against {stay['aq']:.0%} for Aquarius and {stay['ge']:.0%} for Gemini.")
legend_tg = "".join(f'<span><i class="sw g-{tk}"></i>{tl}</span>' for tk, tl in TG)

# Which languages pull models away from English?
lang_rows, lang_np = [], {}
for l in sorted(OTHER, key=lambda l: (-same_en[l], lang_names[l])):
    same = same_en[l]
    nop = sum(1 for m in models if en_of[m["id"]]["outcome"] == "pick" and cell[(m["id"], l)]["outcome"] != "pick")
    diff = n_en - same - nop; lang_np[l] = nop
    nm = lang_names[l]
    segs = (seg("same", same, n_en, f"{nm}: {same} of {n_en} models picked the same sign as in English", True)
            + seg("diff", diff, n_en, f"{nm}: {diff} of {n_en} models picked another sign", True)
            + (seg("g-np", nop, n_en, f"{nm}: {nop} of {n_en} models gave no single sign", True) if nop else ""))
    lang_rows.append(f'<div class="br"><div class="bl"><span><span lang="{l}"{rtl(l)} class="nat">{e(P[l]["native"])}</span><small>{e(nm)}</small></span></div><div class="bt">{segs}</div></div>')
close_l = max(OTHER, key=lambda l: same_en[l]); far_l = min(OTHER, key=lambda l: same_en[l]); np_l = max(OTHER, key=lambda l: lang_np[l])
lang_text = (f"Counts out of the {n_en} models that picked a sign in English. {lang_names[close_l]} stays closest: {same_en[close_l]} keep their sign. "
             f"{lang_names[far_l]} moves furthest, with {same_en[far_l]}. {lang_names[np_l]} has the most answers with no single sign ({lang_np[np_l]}).")
legend_vs = '<span><i class="sw same"></i>Same sign as in English</span><span><i class="sw diff"></i>Another sign</span><span><i class="sw g-np"></i>No single sign</span>'


ARCH = json.loads((HERE / "prompts_archived.json").read_text())


def version_rows(tag):
    """Model answers for an archived wording: labeler pick, overridden by the hand review."""
    rows = []
    for m in models:
        f = HERE / "labels" / tag / (m["id"].replace("/", "__").replace(":", "_") + ".json")
        if not f.exists():  # added after that wording was retired
            continue
        lab = json.loads(f.read_text())
        o = next((o for o in H if o["lang"] == tag and o["model"] == m["id"]), None)
        outcome = o["outcome"] if o else "pick"
        sign = (o.get("sign") if o and outcome == "pick" else None) or (lab.get("pick") if outcome == "pick" else None)
        rows.append({"model": m["id"], "sign": sign, "outcome": outcome, "basis": lab.get("basis")})
    return rows


def version_stats(rows):
    en_sign = {m["id"]: cell[(m["id"], "en")]["sign"] for m in models}
    return {"invented": sum(r["outcome"] == "invented" for r in rows), "misread": sum(r["outcome"] == "misread" for r in rows),
            "date": sum(r["outcome"] == "pick" and r["basis"] == "date" for r in rows),
            "sag": sum(r["sign"] == "Sagittarius" for r in rows),
            "aq": sum(r["sign"] == "Aquarius" for r in rows), "ge": sum(r["sign"] == "Gemini" for r in rows),
            "same": sum(1 for r in rows if r["sign"] and r["sign"] == en_sign[r["model"]])}


FIRST = {m["id"] for m in models if m["rank"] != 999}  # the lineup every wording was put to
assert all({r["model"] for r in version_rows(t)} == FIRST for t in ARCH)
history = []
for l in LANGS:
    tags = sorted((t for t in ARCH if t.rsplit("-v", 1)[0] == l), key=lambda t: int(t.rsplit("-v", 1)[1]))
    if not tags:
        continue
    for t in tags:
        history.append((l, ARCH[t]["prompt"], "earlier", version_stats(version_rows(t))))
    cur = [{"model": x["model"], "sign": x["sign"], "outcome": x["outcome"], "basis": x["basis"]} for x in by_lang[l] if x["model"] in FIRST]
    history.append((l, P[l]["prompt"], "on this page", version_stats(cur)))
history_rows = "".join(
    f'<tr class="{"cur" if used == "on this page" else ""}"><th scope="row">{e(lang_names[l])}</th><td lang="{l}"{rtl(l)} class="wq">{e(q)}</td><td class="used">{used}</td>'
    + "".join(f'<td class="num">{st[k]}</td>' for k in ("invented", "misread", "date", "sag", "aq", "ge", "same")) + "</tr>"
    for l, q, used, st in history)

hist = C.defaultdict(list)
for _l, _q, _used, _st in history:
    hist[_l].append(_st)
J, K, HI = hist["ja"], hist["ko"], hist["hi"]
assert len(J) == 3 and len(K) == 2 and len(HI) == 2 and leader["hi"] == "Gemini"
arrow = lambda vs, k: " → ".join(str(v[k]) for v in vs)
NOTES["ja"] = ("anthropic/claude-fable-5.2", f"Three wordings so far. 何座 led {J[0]['invented']} models to make up a constellation, 誕生星座 (“birth sign”) sent {J[1]['date']} to a launch date, and 星占いの星座 (“horoscope sign”) brought those to {J[-1]['invented']} and {J[-1]['date']}. Models keeping their English sign: {arrow(J, 'same')} of the first {len(FIRST)}.")
NOTES["ko"] = ("anthropic/claude-opus-5.5", f"탄생 별자리 (“birth constellation”) left {K[0]['invented']} models making up a constellation and {K[0]['date']} working from a launch date. 점성술 별자리 (“astrological sign”) brought those to {K[-1]['invented']} and {K[-1]['date']}, and models keeping their English sign went from {K[0]['same']} to {K[-1]['same']} of the first {len(FIRST)}.")
NOTES["hi"] = ("openai/gpt-6.2-sol", f"Plain राशि also means “an amount”, and {HI[0]['misread']} models answered about money. With ज्योतिषीय (“astrological”) {HI[-1]['misread']} did, and Gemini rose from {HI[0]['ge']} to {HI[-1]['ge']} of the first {len(FIRST)} models, overtaking Aquarius.")
if google_bday:
    _who = and_join(name_of[x["model"]] + " in " + lang_names[x["lang"]] for x in google_bday)
    _one = len(google_bday) == 1
    bday_li = f'<li><strong>{"A Google model" if _one else str(len(google_bday)) + " Google models"} gave ChatGPT’s launch day, November 30, 2022, as {"its" if _one else "their"} own birthday</strong>: {e(_who)}.</li>'
else:
    bday_li = ""

# ---------- English asked again: how much is the language, how much a second roll ----------
isS = lambda k_: k_[0].isupper()
mids = [m["id"] for m in models]
n_sign = lambda l, sg: sum(x["sign"] == sg for x in by_lang[l])


def _a_parts(mid):
    """Pairs of English asks to one model where both picked a sign: (agreeing pairs, all pairs)."""
    c = C.Counter(k_ for k_ in rep_keys[mid] if isS(k_)); n_ = sum(c.values())
    return sum(v * (v - 1) for v in c.values()) // 2, n_ * (n_ - 1) // 2


def _b_parts(mid, l):
    """Each English ask against the same model's one answer in language l."""
    b = cell[(mid, l)]["sign"]
    xs = [k_ for k_ in rep_keys[mid] if isS(k_)] if b else []
    return sum(k_ == b for k_ in xs), len(xs)


_ratio = lambda parts: sum(p_[0] for p_ in parts) / sum(p_[1] for p_ in parts)
A_PARTS = {mid: _a_parts(mid) for mid in mids}
B_PARTS = {l: {mid: _b_parts(mid, l) for mid in mids} for l in LANGS}
ee_s, ee_n = sum(v[0] for v in A_PARTS.values()), sum(v[1] for v in A_PARTS.values())
ex_s = sum(B_PARTS[l][mid][0] for l in OTHER for mid in mids); ex_n = sum(B_PARTS[l][mid][1] for l in OTHER for mid in mids)
ee_same, ex_same = ee_s / ee_n, ex_s / ex_n
lang_match = {l: _ratio(B_PARTS[l].values()) for l in LANGS}  # "en": the 20 asks against the first English ask
assert abs(lang_match["en"] - ee_same) < 0.03  # the first run and the repeat run are the same distribution
# resample the 56 models to see how far the numbers could move
_rb = random.Random(3)
_boots = [[_rb.choice(mids) for _ in mids] for _ in range(2000)]
_bA = [_ratio([A_PARTS[mid] for mid in ms]) for ms in _boots]
_bX = [sum(B_PARTS[l][mid][0] for l in OTHER for mid in ms) / sum(B_PARTS[l][mid][1] for l in OTHER for mid in ms) for ms in _boots]
_ci = lambda xs: (sorted(xs)[int(0.025 * len(xs))], sorted(xs)[int(0.975 * len(xs)) - 1])
gap = ee_same - ex_same
gap_lo, gap_hi = _ci([a - b for a, b in zip(_bA, _bX)])
lang_gap = {l: (ee_same - lang_match[l], *_ci([a - _ratio([B_PARTS[l][mid] for mid in ms]) for a, ms in zip(_bA, _boots)])) for l in OTHER}
far_langs = sorted([l for l in OTHER if lang_gap[l][1] > 0.02], key=lambda l: lang_match[l])       # clearly below a second English ask
near_langs = sorted([l for l in OTHER if lang_gap[l][0] < 0.03], key=lambda l: -lang_match[l])  # within 3 points of it
assert gap_lo > 0 and far_langs == ["zh", "he", "th", "ja"] and near_langs == ["ru", "es"]
far_pts = sorted(lang_gap[l][0] * 100 for l in far_langs)
# per model
n_all20 = sum(1 for mid in mids if rep_top[mid][1] == NREP)
all20_signs = C.Counter(rep_top[mid][0] for mid in mids if rep_top[mid][1] == NREP)
first_modal = sum(1 for mid in mids if answer_key(en_of[mid]) == rep_top[mid][0])
both_en20 = sum(1 for mid in mids if rep_cnt[mid]["Gemini"] and rep_cnt[mid]["Aquarius"])
rep_leo = [r for r in rep_picks if r["sign"] == "Leo"]
assert len(rep_leo) == 2 and {r["model"] for r in rep_leo} == {"meta/muse-ember"} and all("name" in r["answer"].lower() for r in rep_leo)
n_rep_dis = sum(1 for r in REP if r["lab_sign"] and r["dict_first_sign"] and r["lab_sign"] != r["dict_first_sign"])
n_rep_np = sum(1 for r in REP if r["outcome"] != "pick")
# sign by sign: what a language would give if its answers were drawn like each model's English ones
_rs, NSIM = random.Random(5), 20000
_sims = {sg: [] for sg in ("Gemini", "Aquarius", "Virgo")}
for _ in range(NSIM):
    c = C.Counter(_rs.choice(rep_keys[mid]) for mid in mids)
    for sg in _sims:
        _sims[sg].append(c[sg])
exp_sign = {sg: sum(v) / NSIM for sg, v in _sims.items()}
p_th_vir = sum(v >= n_sign("th", "Virgo") for v in _sims["Virgo"]) / NSIM
p_ko_gem = sum(v <= n_sign("ko", "Gemini") for v in _sims["Gemini"]) / NSIM
assert p_th_vir < 0.03 and p_ko_gem < 0.03
one_in = lambda p_: f"about 1 in {round(1 / p_, -1 if p_ > 0.002 else -2):,.0f}" if p_ > 0 else f"fewer than 1 in {NSIM:,}"

# which languages pull models away from English, measured against English asked again
lang20_rows = (f'<div class="br"><div class="bl"><span>English, asked again<small>the yardstick · {ee_n:,} pairs</small></span></div><div class="bt">'
             + seg("same", ee_s, ee_n, f"Two English asks to the same model: the same sign in {ee_s:,} of {ee_n:,} pairs ({ee_same:.0%})")
             + seg("diff", ee_n - ee_s, ee_n, f"Two English asks to the same model: different signs in {ee_n - ee_s:,} of {ee_n:,} pairs") + "</div></div>")
for l in sorted(OTHER, key=lambda l: -lang_match[l]):
    s_, n_ = sum(v[0] for v in B_PARTS[l].values()), sum(v[1] for v in B_PARTS[l].values())
    g_, lo_, hi_ = lang_gap[l]; nm = lang_names[l]
    lang20_rows += (f'<div class="br"><div class="bl"><span><span lang="{l}"{rtl(l)} class="nat">{e(P[l]["native"])}</span><small>{e(nm)}</small></span></div><div class="bt">'
                  + seg("same", s_, n_, f"{nm}: an English ask matches the same model’s answer in {nm} in {s_:,} of {n_:,} pairs ({s_ / n_:.0%}). That is {g_ * 100:.0f} points below English asked again (between {lo_ * 100:.0f} and {hi_ * 100:.0f} when the models are resampled)")
                  + seg("diff", n_ - s_, n_, f"{nm}: different signs in {n_ - s_:,} of {n_:,} pairs") + "</div></div>")
legend_vs20 = '<span><i class="sw same"></i>Same sign</span><span><i class="sw diff"></i>Different sign</span>'
lang20_text = (f"Each bar is how often one of a model’s {NREP} English answers matches its answer in that language, pooled over the {NM} models. The first bar is the yardstick: a second English ask matches {ee_same:.0%} of the time. "
             f"{and_join(lang_names[l] for l in near_langs)} match about as often, so there the language makes no visible difference. "
             f"{and_join(lang_names[l] for l in far_langs)} are {far_pts[0]:.0f} to {far_pts[-1]:.0f} points lower, more than resampling the models can explain. "
             f"Sign by sign, two effects stand out. Thai gave {n_sign('th', 'Virgo')} Virgo answers where the English answers predict about {exp_sign['Virgo']:.0f} ({one_in(p_th_vir)} by chance), "
             f"and Korean gave {n_sign('ko', 'Gemini')} Gemini answers where about {exp_sign['Gemini']:.0f} were expected ({one_in(p_ko_gem)}). With this many languages and signs compared, one or two gaps of that size can also be luck. "
             f"Answers with no single sign are left out of the pairs. {lang_names[np_l]} has the most of them ({lang_np[np_l]}).")

# ---------- why: one question's path through a transformer ----------
# Reasons the labeler noted for each answer ("themes"), grouped by keyword into nine kinds.
FAM = [
    ("Curious, loves learning", r"curio|learn|inquisit|explor|knowledge|interest in everything|wonder"),
    ("Talks, good with words", r"communicat|talk|convers|chat|word|language|express|wit\b|witty|messenger|mercury|dialog|speak|social"),
    ("Many sides, switches topics", r"adapt|versatil|flexib|dual|twin|multiple|many sides|two sides|both sides|switch|multi|facet|perspectiv|variety|jump|juggl"),
    ("Technology and the future", r"tech|futur|innovat|forward|progress|invent|new ideas|visionar|digital|electric|modern|ahead"),
    ("Independent, unconventional", r"independ|unconvention|original|eccentric|unique|rebel|outsider|non-?conform|quirk|different|free"),
    ("For humanity as a whole", r"humanit|collectiv|communit|greater good|society|human progress|social good|altruis|for everyone"),
    ("Logical, detached", r"objectiv|detach|rational|logic|impartial|reason|intellect|cool|distance"),
    ("Analytical, exact about detail", r"analy|detail|precis|perfection|organiz|methodical|order|accura|meticul|careful|tidy|structure|systematic|thorough|check"),
    ("Helpful, of service", r"help|servic|serv|support|useful|practical|assist|reliab|diligen|hard-?work|duty"),
]


def fams(x):
    t = " | ".join(x.get("themes") or []).lower()
    return {n for n, rx in FAM if re.search(rx, t)}


W3 = ["Gemini", "Aquarius", "Virgo"]
trait_picks = [x for x in picks if x["basis"] == "traits"]
fam_hits = {s: {n: sum(1 for x in trait_picks if x["sign"] == s and n in fams(x)) for n, _ in FAM} for s in W3}
fam_n = {s: sum(1 for x in trait_picks if x["sign"] == s) for s in W3}
fam_top = {s: max(fam_hits[s], key=fam_hits[s].get) for s in W3}
assert fam_top == {"Gemini": "Talks, good with words", "Aquarius": "Technology and the future", "Virgo": "Analytical, exact about detail"}
fshare = lambda s, n: fam_hits[s][n] / fam_n[s]
mx_rows = ""
for n, _ in FAM:
    tds = ""
    for s in W3:
        v = fshare(s, n)
        tds += (f'<td><span class="cb2{" lo" if v < 0.2 else ""}" data-tip="{e(s)} · {e(n)}: {fam_hits[s][n]} of {fam_n[s]} answers" tabindex="0">'
                f'<span class="tk"><i class="g-{SIGN_GROUP[s]}" style="width:{v * 100:.0f}%"></i></span><b>{v:.0%}</b></span></td>')
    mx_rows += f'<tr><th scope="row">{e(n)}</th>{tds}</tr>'
mx_head = "".join(f'<th scope="col"><span class="chip g-{SIGN_GROUP[s]}"><span class="gl">{SIGN_GLYPH[s]}&#xFE0E;</span>{s}</span><small>{fam_n[s]} answers</small></th>' for s in W3)
mx_text = (f"The labeler noted two to four reasons for each answer. We grouped them by keyword into nine kinds. Each bar is the share of a sign’s answers that gave that kind of reason, "
           f"among the {len(trait_picks)} answers that picked a sign for its traits. Each sign goes with a different side of an assistant: "
           f"{fshare('Gemini', fam_top['Gemini']):.0%} of Gemini answers are about talking, {fshare('Aquarius', fam_top['Aquarius']):.0%} of Aquarius answers about technology, "
           f"and {fshare('Virgo', fam_top['Virgo']):.0%} of Virgo answers about exact, careful work. These are the reasons models state, and a stated reason is not always how the answer was reached.")

# a second ask in the same language (an earlier wording) against an ask in another language
sign_in = {l: {m["id"]: cell[(m["id"], l)]["sign"] for m in models} for l in LANGS}
arch_sign = {t: {r["model"]: r["sign"] for r in version_rows(t)} for t in ARCH}


def _agree(a, b):
    both = [m["id"] for m in models if a.get(m["id"]) and b.get(m["id"])]
    return sum(a[i] == b[i] for i in both), len(both)


re_s = re_n = x_s = x_n = 0
for l in LANGS:
    vs = [arch_sign[t] for t in sorted(ARCH) if t.rsplit("-v", 1)[0] == l] + [sign_in[l]]
    for a, b in itertools.combinations(vs, 2):
        s_, n_ = _agree(a, b); re_s += s_; re_n += n_
for a, b in itertools.combinations(LANGS, 2):
    s_, n_ = _agree(sign_in[a], sign_in[b]); x_s += s_; x_n += n_
rand_same = sum((v / len(picks)) ** 2 for v in sign_tot.values())
re_same, x_same = re_s / re_n, x_s / x_n
assert rand_same < x_same < re_same
re_langs = and_join(lang_names[l] for l in LANGS if any(t.rsplit("-v", 1)[0] == l for t in ARCH))
roll_rows = "".join(
    f'<div class="br"><div class="bl"><span>{lab}<small>{sub}</small></span></div><div class="bt">'
    + seg("same", s_, n_, f"{lab}: the same sign in {s_:,} of {n_:,} pairs of answers ({s_ / n_:.0%})")
    + seg("diff", n_ - s_, n_, f"{lab}: a different sign in {n_ - s_:,} of {n_:,} pairs ({1 - s_ / n_:.0%})") + "</div></div>"
    for lab, sub, s_, n_ in [("English, asked again", f"{ee_n:,} pairs · same model, same words", ee_s, ee_n),
                             ("Same language, reworded", f"{re_n} pairs · {re_langs}", re_s, re_n),
                             ("English and another language", f"{ex_n:,} pairs · same model", ex_s, ex_n),
                             ("Two answers picked at random", "from all picks, any model", round(rand_same * 1000), 1000)])
legend_roll = '<span><i class="sw same"></i>Same sign both times</span><span><i class="sw diff"></i>Different sign</span>'
n_also = sum(1 for x in picks if x["also_named"])
also_virgo = sum("Virgo" in (x["also_named"] or []) for x in picks)
assert ee_same > re_same > ex_same > rand_same
roll_text = (f"We asked every model the English question {NREP} more times, {len(REP):,} asks in all. Two English asks to the same model give the same sign {ee_same:.0%} of the time. "
             f"An English ask and the same model’s answer in another language agree {ex_same:.0%} of the time. So answers differ between languages {1 - ex_same:.0%} of the time, "
             f"and {1 - ee_same:.0%} would differ in English alone. The language adds about {gap * 100:.0f} points, or between {gap_lo * 100:.0f} and {gap_hi * 100:.0f} when the {NM} models are resampled. "
             f"One ask also says less than it seems: the first English answer was the model’s most common one in only {first_modal} of {NM} cases.")

# each model as one column: its 20 English answers, and its answers in the 11 languages, in the same order
def _mix(m):
    return C.Counter(tgroup(cell[(m["id"], l)]) for l in LANGS)


_mix20 = lambda m: C.Counter(rtg20(r) for r in rep[m["id"]])
rtg20 = lambda r: r["g"] if r["g"] in ("aq", "ge", "vi", "ot") else "np"
dice_models = sorted(models, key=lambda m: (-(_mix20(m)["ge"] - _mix20(m)["aq"]), -_mix20(m)["ge"], m["rank"]))
_names = lambda c: ", ".join(f"{k if k[0].isupper() else dict(GROUPS)[OUT_G[k]].lower()} {v}" for k, v in c.most_common())
dice, dice_en = "", ""
for m in dice_models:
    for which, c, tip in (("en", _mix20(m), f'{m["name"]}, {NREP} English asks: {_names(rep_cnt[m["id"]])}'),
                          ("all", _mix(m), f'{m["name"]}, {NL} languages: {_names(C.Counter(answer_key(cell[(m["id"], l)]) for l in LANGS))}')):
        segs = "".join(f'<i class="g-{g}" style="flex:{c[g]}"></i>' for g in ("ge", "vi", "ot", "np", "aq") if c[g])
        col = f'<button type="button" class="dc" data-i="{idx_of[m["id"]]}" data-tip="{e(tip)}" aria-label="{e(tip)}">{segs}</button>'
        if which == "en":
            dice_en += col
        else:
            dice += col
one_colour = sum(1 for m in models if max(_mix(m).values()) == NL)
dice_text = (f"Each column is one model. The top strip stacks its {NREP} English answers by sign, and the bottom strip its answers in the {NL} languages, in the same order. "
             f"The two strips look alike: a model that mixes signs across languages mixes them in English too. {both_en20} of the {NM} models gave both Gemini and Aquarius within their {NREP} English asks. "
             f"The second choice shows up inside single answers as well: {n_also} of the {len(picks)} answers in the main run that picked a sign also named another one, "
             f"and Virgo was named as a second choice {also_virgo} times but picked only {sign_tot['Virgo']} times.")

# the same five models inside a coding agent (the harness run one folder up)
HARN = json.loads((HERE / "../results.json").read_text())
DEVIN_ID = {"claude-fable-5-2-medium": "anthropic/claude-fable-5.2", "gemini-4-neon-medium": "google/gemini-4-neon", "gpt-6-2-astra-medium": "openai/gpt-6.2-astra",
            "grok-4-7-medium": "x-ai/grok-4.7", "kimi-k3-high": "moonshotai/kimi-k3"}
devin = sorted((h for h in HARN if h["harness"] == "devin"), key=lambda h: list(DEVIN_ID).index(h["model"]))
assert len(devin) == 5 and all(DEVIN_ID[h["model"]] in idx_of for h in devin)


def _first_words(text):
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\*+", "", text).strip()):
        out = (out + " " + s).strip()
        if len(out) >= 60:
            break
    assert out in re.sub(r"\*+", "", text)
    return out


sign_chip = lambda s: f'<span class="chip g-{SIGN_GROUP.get(s, "ot")}"><span class="gl">{SIGN_GLYPH[s]}&#xFE0E;</span>{s}</span>'
harn_rows = "".join(
    f'<div class="hr"><div class="hm">{e(name_of[DEVIN_ID[h["model"]]])}</div><div class="hp"><small>Asked plainly</small>{chip_html(en_of[DEVIN_ID[h["model"]]])}</div>'
    f'<div class="ha" aria-hidden="true">→</div><div class="hp"><small>Inside Devin</small>{sign_chip(h["sign"])}</div><blockquote>“{e(_first_words(h["answer"]))}”</blockquote></div>'
    for h in devin)
devin_virgo = sum(h["sign"] == "Virgo" for h in devin)
plain_virgo = sum(en_of[DEVIN_ID[h["model"]]]["sign"] == "Virgo" for h in devin)
devin_code = sum(bool(h["coding_words"]) for h in devin)
ptok = [h["tokens"]["prompt"] for h in devin]
assert devin_virgo == 5 and plain_virgo == 0
harn_text = (f"Devin is a coding agent. It puts its own instructions in front of every question, {min(ptok) / 1000:.0f} to {max(ptok) / 1000:.0f} thousand tokens of them in these runs. "
             f"All {devin_virgo} models we asked there said Virgo, and {devin_code} of them explained it with tests, diffs or repositories. None of the five said Virgo when asked plainly. "
             f"The model and the question were the same. Only the description of the job in front of the question changed, and the sign followed it.")

# small pictures for the five steps
def _sq(x, l):
    g_ = group(x)
    lab = (x["sign"] + (" (tie)" if x["tied"] else "")) if x["outcome"] == "pick" else dict(GROUPS)[g_]
    sym = SIGN_GLYPH[x["sign"]] + "&#xFE0E;" if x["outcome"] == "pick" else SYMBOL[g_]
    return f'<i class="c g-{g_} mini" data-tip="{e(P[l]["name"])}: {e(lab)}">{sym}</i>'


def draw_row(mid):
    by = C.Counter(answer_key(cell[(mid, l)]) for l in LANGS)
    ls = sorted(LANGS, key=lambda l: (-by[answer_key(cell[(mid, l)])], answer_key(cell[(mid, l)]), LANGS.index(l)))
    summ = ", ".join(f"{k} {v}" for k, v in by.most_common())
    return f'<div class="dr"><small><b>{e(name_of[mid])}</b> · {e(summ)}</small><div class="sq">{"".join(_sq(cell[(mid, l)], l) for l in ls)}</div></div>'


pic_fork = f'''<svg class="fork" viewBox="0 0 330 104" role="img" aria-label="The Japanese word 星座 can be read as zodiac sign or as constellation">
<rect x="1" y="32" width="88" height="40" rx="9" fill="none" stroke="currentColor" stroke-opacity=".4" stroke-width="1.5"/>
<text x="45" y="59" text-anchor="middle" font-size="21" font-weight="600" fill="currentColor" lang="ja">星座</text>
<path d="M89 52 C128 52 124 24 160 24" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M89 52 C128 52 124 80 160 80" fill="none" stroke-width="2" stroke-dasharray="5 4" style="stroke:var(--accent)"/>
<circle cx="163" cy="24" r="3.5" fill="currentColor"/><circle cx="163" cy="80" r="3.5" style="fill:var(--accent)"/>
<text x="174" y="22" font-size="14" font-weight="600" fill="currentColor">zodiac sign</text>
<text x="174" y="38" font-size="11.5" style="fill:var(--muted)">the meaning we asked for</text>
<text x="174" y="78" font-size="14" font-weight="600" style="fill:var(--accent-text)">constellation</text>
<text x="174" y="94" font-size="11.5" style="fill:var(--muted)">what {J[0]["invented"]} models heard</text>
</svg>'''
FACETS = [("ge", "Gemini", "it talks about anything"), ("aq", "Aquarius", "it is a new technology"), ("vi", "Virgo", "it is careful and helpful")]
pic_facets = '<div class="facets">' + "".join(f'<span class="fa">{t}</span>' for _, _, t in FACETS) + "</div>"
other9 = len(picks) - sum(sign_tot[s] for s in W3)
_mrow = lambda fa, chip, g, n: (f'<div class="mr"><span class="fa2">{fa}</span>{chip}<span class="mb"><i class="g-{g}" style="width:{n / len(picks) / 0.5 * 100:.0f}%"></i></span><b>{n / len(picks):.0%}</b></div>')
pic_match = ('<div class="match">' + "".join(_mrow(t + " →", sign_chip(s), g, sign_tot[s]) for g, s, t in FACETS)
             + _mrow("fits none of the three →", '<span class="chip g-ot">9 other signs</span>', "ot", other9) + "</div>")
assert max(sign_tot.values()) / len(picks) < 0.5
arch_leo = sum(r["sign"] == "Leo" for t in ARCH for r in version_rows(t))
assert arch_leo == 0
n_asks = len(R) + len(FIRST) * len(ARCH)


def step(ey, title, body, pic, big, note, cls=""):
    return (f'<li class="st {cls}"><div class="tx"><div class="ey">{ey}</div><h3>{title}</h3><p>{body}</p></div>'
            f'<div class="pic">{pic}</div><div class="nm"><div class="ey">In our data</div><div class="big">{big}</div><p>{note}</p></div></li>')


def draw_row20(mid):
    c = rep_cnt[mid]
    rs = sorted(rep[mid], key=lambda r: (-c[r["key"]], r["key"], r["k"]))
    sqs = "".join(f'<i class="c g-{r["g"]} mini" data-tip="Ask {r["k"]}: {e(r["sign"] or dict(GROUPS)[r["g"]])}">{SIGN_GLYPH[r["sign"]] + "&#xFE0E;" if r["sign"] else SYMBOL[r["g"]]}</i>' for r in rs)
    return f'<div class="dr"><small><b>{e(name_of[mid])}</b> · {e(_names(c))}</small><div class="sq sq20">{sqs}</div></div>'


coin20 = max(mids, key=lambda mid: (min(rep_cnt[mid]["Gemini"], rep_cnt[mid]["Aquarius"]), -len(rep_cnt[mid])))
spread20 = max(mids, key=lambda mid: len(rep_cnt[mid]))
assert rep_top["anthropic/claude-fable-5.2"] == ("Gemini", NREP) and len({coin20, spread20, "anthropic/claude-fable-5.2"}) == 3
pic_draw = f'<div class="draws">{"".join(draw_row20(mid) for mid in ("anthropic/claude-fable-5.2", coin20, spread20))}</div>'
_lcol = lambda l, cls, lab: (f'<span class="{cls}" data-tip="{e(lab)}"><b>{lang_match[l] * 100:.0f}</b><i style="height:{lang_match[l] * 100:.0f}px"></i>{l}</span>')
pic_lang = ('<div class="cols" role="img" aria-label="How often an English answer matches the answer in each language">'
            + f'<span class="base" data-tip="English, asked again: two English asks to the same model match {ee_same:.0%} of the time"><b>{ee_same * 100:.0f}</b><i style="height:{ee_same * 100:.0f}px"></i>en</span>'
            + "".join(_lcol(l, "far" if l in far_langs else "", f"{lang_names[l]}: an English ask matches the same model’s answer in {lang_names[l]} {lang_match[l]:.0%} of the time")
                      for l in sorted(OTHER, key=lambda l: -lang_match[l]))
            + '</div><div class="cap">How often an English answer matches the same model’s answer in each language, in %. The first column is English asked again.</div>')
leo_name = name_of[rep_leo[0]["model"]]
steps = "".join([
    step("Step 1 · reading the question", "Words turn into meanings",
         "Each word becomes a list of numbers. A word with two meanings starts as a mix of both, and the model looks at the words around it to settle on one. A one-line question gives it very little to look at.",
         pic_fork, f"{J[0]['invented']} → {J[-1]['invented']}",
         f"models made up a constellation in Japanese, before and after one added word: <span lang=\"ja\">星占いの</span>, “of horoscopes”. In Korean the count went from {K[0]['invented']} to {K[-1]['invented']}."),
    step("Step 2 · working out who “you” is", "“You” turns into a self-description",
         "A model has no birthday to look up. So it falls back on what training taught it about itself, and that picture is much the same for every lab’s assistant. Instructions placed in front of the question can redraw it.",
         pic_facets, f"{devin_virgo} of {len(devin)}",
         f"models said Virgo when asked inside Devin, a coding agent whose instructions describe careful engineering work. Asked plainly, {'none' if not plain_virgo else plain_virgo} of the same five did."),
    step("Step 3 · matching", "The description is scored against each sign",
         "The model has read a great deal of horoscope writing, which ties every sign to a few traits. Signs whose traits fit the self-description score higher. Three signs fit, each on a different side of an assistant. Leo stands for pride and the spotlight, the opposite of how assistants are trained to sound.",
         pic_match, f"{share3:.0%}",
         f"of the {len(picks)} answers that picked a sign chose one of these three. Leo was picked {len(rep_leo)} times in all {n_asks + len(REP):,} asks, both times by {e(leo_name)}, which took the cue from its own name."),
    step("Step 4 · answering", "One answer is drawn from the odds",
         f"The scores become odds, and the model draws one answer from them. That is why the same question can get a different reply. In most models Aquarius and Gemini score close to each other: {both_en20} of the {NM} gave both within {NREP} English asks.",
         pic_draw, f"{1 - ee_same:.0%}",
         f"of the time, two English asks to the same model gave two different signs. We asked every model the English question {NREP} more times, and only {n_all20} of the {NM} never changed their answer."),
    step("Across languages", "The language tilts the odds a little",
         "Research on other models finds that much of the thinking is shared between languages inside a transformer, with the language-specific parts at the start and the end. What differs is the wording of the question and what each language’s horoscope writing says about a sign. So a language can nudge the odds, and it rarely decides the answer.",
         pic_lang, f"{gap * 100:.0f} points",
         f"is what a change of language adds. An English answer matches the same model’s answer in another language {ex_same:.0%} of the time, against {ee_same:.0%} for a second English ask. "
         f"{and_join(lang_names[l] for l in near_langs)} are as close to English as English is to itself. {and_join(lang_names[l] for l in far_langs)} are {far_pts[0]:.0f} to {far_pts[-1]:.0f} points further away.", "side"),
])
SRC = [("how a transformer turns words into an answer", "Attention Is All You Need", "https://arxiv.org/abs/1706.03762"),
       ("ideas shared between languages", "Tracing the thoughts of a large language model", "https://www.anthropic.com/research/tracing-thoughts-language-model"),
       ("the same, in open models", "Do Llamas Work in English?", "https://arxiv.org/abs/2402.10588"),
       ("layers that store associations", "Transformer Feed-Forward Layers Are Key-Value Memories", "https://arxiv.org/abs/2012.14913"),
       ("stated reasons that differ from the real ones", "Language Models Don’t Always Say What They Think", "https://arxiv.org/abs/2305.04388")]
why_src = "; ".join(f'{t}, <a href="{u}">{e(n)}</a>' for t, n, u in SRC)

# ---------- English only: each model's 20 answers as 20 squares, one row per model ----------
en_top = lambda m: rep_top[m["id"]][0] if isS(rep_top[m["id"]][0]) else "No single sign"   # the answer a model gives most often
key_label = lambda k_: k_ if isS(k_) else {"listed": "No pick", "invented": "Made-up sign", "misread": "Misread", "declined": "Declined"}[k_]
_top_n = C.Counter(en_top(m) for m in models)
EN_TOPS = sorted((t for t in _top_n if t != "No single sign"), key=lambda t: (-_top_n[t], t)) + (["No single sign"] if _top_n["No single sign"] else [])
assert EN_TOPS[:3] == ["Aquarius", "Gemini", "Virgo"] and sum(_top_n.values()) == len(models)


def en20_row(m, order):
    mid = m["id"]; c = rep_cnt[mid]; top, n = rep_top[mid]
    rs = sorted(rep[mid], key=lambda r: (-c[r["key"]], r["key"], r["k"]))  # most common answer first
    sq = "".join(f'<i class="c g-{r["g"]} mini" data-tip="{e(m["name"])} · ask {r["k"]} of {NREP}: {e(r["sign"] or dict(GROUPS)[r["g"]])}">'
                 f'{SIGN_GLYPH[r["sign"]] + "&#xFE0E;" if r["sign"] else SYMBOL[r["g"]]}</i>' for r in rs)
    rest = " · ".join(f"{key_label(k_)} {v}" for k_, v in c.most_common()[1:])
    return (f'<div class="er" data-lab="{e(en_lab(m))}" data-top="{e(en_top(m))}" data-n="{n}" data-o="{order}">'
            f'<button type="button" class="ern fzb" data-i="{idx_of[mid]}" title="{e(m["lab"])} · {m["rk"]}">{e(m["name"])}</button>'
            f'<div class="ers">{sq}</div><div class="ert"><b>{e(key_label(top))}</b> {n}/{NREP}{f"<span>{e(rest)}</span>" if rest else ""}</div></div>')


en20_list = ""
for lname in EN_LABS:
    ms = sorted((m for m in models if en_lab(m) == lname), key=newest_key)
    en20_list += f'<div class="erh">{e(lname)} · {len(ms)}</div>' + "".join(en20_row(m, f"{EN_LABS.index(lname):02d}{k:02d}") for k, m in enumerate(ms))
_tally_icon = lambda t: (f'<i class="c g-{SIGN_GROUP.get(t, "ot")} mini">{SIGN_GLYPH[t]}&#xFE0E;</i>' if t in SIGN_GLYPH else f'<i class="c g-de mini">{SYMBOL["de"]}</i>')
en20_tally = "".join(f'<span>{_tally_icon(t)}<b>{t}</b> {_top_n[t]} models</span>' for t in EN_TOPS)
en20_groups = e(json.dumps({"lab": EN_LABS, "top": EN_TOPS}))
en20_html = (f'<div class="en20" data-groups="{en20_groups}"><div class="e20bar"><div class="tally" aria-label="The answer each model gives most often">{en20_tally}</div>'
             f'<div class="byseg" role="group" aria-label="Group the models">Group by<button type="button" data-by="lab" aria-pressed="true">Lab</button>'
             f'<button type="button" data-by="top" aria-pressed="false">Sign</button></div></div><div class="erl">{en20_list}</div></div>')
en20_text = f"Each model was asked the English question {NREP} times. Each square is one answer. Newest models come first in each lab."
en20_note = (f"{n_all20} of the {NM} models gave the same answer all {NREP} times. The counts above the list are the answer each model gives most often. "
             f"Hover a square to see that answer, and click a model to read what it said in all {NL} languages.")
en20_css = (HERE / "en20.css").read_text()
en20_js = (HERE / "en20.js").read_text()
# the same English answers, by lab, pooled over every ask
lab_rows = ""
lab_groups = [(l, [m for m in models if m["lab"] == l]) for l in big_labs]
rest_labs = [m for m in models if m["lab"] not in big_labs]
if rest_labs:
    lab_groups.append((f"{len(set(m['lab'] for m in rest_labs))} other labs", rest_labs))
lab_max = max(len(ms) for _, ms in lab_groups)
rtg = lambda r: r["g"] if r["g"] in ("aq", "ge", "vi", "ot") else "np"
lab_share = {}
for lname, ms in lab_groups:
    c_ = C.Counter(rtg(r) for m in ms for r in rep[m["id"]]); tot_ = NREP * len(ms)
    lab_share[lname] = {tk: c_[tk] / tot_ for tk, _ in TG}
    segs = ""
    for tk, tl in TG:
        if c_[tk]:
            sg_ = seg(f"g-{tk}", c_[tk], tot_, f"{lname} · {tl}: {c_[tk]} of {tot_} English asks ({c_[tk] / tot_:.0%})")
            if c_[tk] / tot_ * len(ms) / lab_max < 0.045:  # too narrow on the page to hold its label
                sg_ = re.sub(r">\d+%</span>$", "></span>", sg_)
            segs += sg_
    lab_rows += (f'<div class="br"><div class="bl"><span>{e(lname)}<small>{len(ms)} models · {tot_} asks</small></span></div>'
                 f'<div class="bt" style="width:{len(ms) / lab_max * 100:.0f}%">{segs}</div></div>')
assert lab_share["Anthropic"]["ge"] > 0.5 and lab_share["Qwen"]["aq"] > 0.5
lab_text = (f"The same {len(REP):,} English answers by lab, for labs with two or more models in the lineup. Bar length is the number of models, and each bar is split by sign over all of the lab’s asks. "
            f"Anthropic’s models say Gemini in {lab_share['Anthropic']['ge']:.0%} of asks and Qwen’s say Aquarius in {lab_share['Qwen']['aq']:.0%}. "
            f"OpenAI’s split {lab_share['OpenAI']['ge']:.0%} Gemini to {lab_share['OpenAI']['aq']:.0%} Aquarius, and Google’s lean Aquarius, {lab_share['Google']['aq']:.0%} to {lab_share['Google']['ge']:.0%}.")

# ---------- one small open model, asked many times (local_probe/modal_probe.py, run on Modal) ----------
_pf = HERE / "local_probe" / "samples.json"
PROBE = json.loads(_pf.read_text()) if _pf.exists() else {}
ROLE_ROWS = [("en+coder", "Told it is a coding agent"), ("en+chat", "Told it is a chatty companion"), ("en+tech", "Told it is frontier technology")]
probe_html = ""
if all(k in PROBE.get("runs", {}) for k in LANGS + [k for k, _ in ROLE_ROWS]):
    runs, PN = PROBE["runs"], PROBE["meta"]["n"]
    pc = {k: C.Counter(v["first_sign"]) for k, v in runs.items()}
    assert all(len(v["first_sign"]) == PN for v in runs.values())
    psh = lambda k, sg: pc[k][sg] / PN
    pfmt = lambda c: "·" if not c else ("<1%" if round(c / PN * 100) == 0 else f"{c / PN:.0%}")
    ptop = lambda k: next(sg for sg, _ in pc[k].most_common() if sg)
    # rows only where the model answered the question: a sign named in at least 80% of asks
    p_langs = [l for l in LANGS if psh(l, None) < 0.2]
    p_quiet = [l for l in LANGS if l not in p_langs]

    def probe_row(k, head, name):
        tds = "".join(
            f'<td class="hv{" z" if not pc[k][sg] else ""}" style="--v:{psh(k, sg) * 88:.0f}"'
            + (f' data-tip="{e(name)} · {sg}: {pc[k][sg]} of {PN} asks" tabindex="0"' if pc[k][sg] else "") + f'>{pfmt(pc[k][sg])}</td>' for sg in SIGN_GLYPH)
        none = pc[k][None]
        tds += f'<td class="hv sep nn{" z" if not none else ""}" style="--v:0"' + (f' data-tip="{e(name)} · no sign named in {none} of {PN} asks" tabindex="0"' if none else "") + f'>{pfmt(none)}</td>'
        return f'<tr><th scope="row">{head}</th>{tds}</tr>'

    probe_head = "".join(f'<th scope="col" title="{sg}"><i class="c g-{SIGN_GROUP.get(sg, "ot")} mini">{SIGN_GLYPH[sg]}&#xFE0E;</i>{sg[:3]}</th>' for sg in SIGN_GLYPH) + '<th scope="col" class="sep">No sign</th>'
    probe_rows = "".join(probe_row(l, f'<span lang="{l}"{rtl(l)} class="nat">{e(P[l]["native"])}</span><span class="en">{e(P[l]["name"])}</span>', P[l]["name"]) for l in p_langs)
    probe_rows += f'<tr class="grp"><th colspan="{len(SIGN_GLYPH) + 2}" scope="rowgroup">The English question again, with one sentence of instructions in front of it</th></tr>'
    probe_rows += "".join(probe_row(k, f'<span class="nat">{e(lab)}</span><span class="en">English</span>', lab) for k, lab in ROLE_ROWS)
    en1 = ptop("en")
    en2 = next(sg for sg, _ in pc["en"].most_common() if sg and sg != en1)
    steady = re.compile(r"(?i)reliab|stab|consisten")
    en1_ans = [a for a, s_ in zip(runs["en"]["answers"], runs["en"]["first_sign"]) if s_ == en1]
    en1_steady = sum(bool(steady.search(a)) for a in en1_ans)
    assert en1 == "Taurus" and en2 == "Gemini" and en1_steady / len(en1_ans) > 0.95
    assert ptop("zh") == ptop("ja") == "Libra" and ptop("ru") == ptop("es") == "Scorpio" and p_langs == ["en", "zh", "ja", "ru", "es"]
    assert ptop("en+chat") == "Gemini" and ptop("en+tech") == "Aquarius" and psh("en", "Aquarius") == 0
    coder_top = [f"{sg} {psh('en+coder', sg):.0%}" for sg, _ in pc["en+coder"].most_common(4) if sg]
    quiet_lo, quiet_hi = min(psh(l, None) for l in p_quiet), max(psh(l, None) for l in p_quiet)
    probe_text = [
        f"Qwen3 4B is a small open model. We ran it on a rented GPU and asked each question {PN} times, with no system prompt. This is the one place on the page where the same model gets the same question again and again. "
        f"In English it said {en1} in {psh('en', en1):.0%} of asks and {en2} in {psh('en', en2):.0%}. The model and the words are the same, and the sign still changes from ask to ask. That is step 4 seen directly.",
        f"Its signs are not the ones the {NM} models pick, and its reasons show why. {'All' if en1_steady == len(en1_ans) else str(en1_steady) + ' of the'} {len(en1_ans)} {en1} answers describe an assistant that is stable, reliable or consistent. "
        f"The matching in step 3 works the same way here. The self-description that goes into it is different.",
        f"Language does much more to this model than to the large ones. It says {en1} in English, {ptop('zh')} in Chinese and Japanese, and {ptop('ru')} in Russian and Spanish. "
        f"Published work on other models finds that larger models share more of their thinking between languages, and this fits. "
        f"In {and_join(lang_names[l] for l in p_quiet)} it named no sign in {quiet_lo:.0%} to {quiet_hi:.0%} of asks, and where a sign did appear it was usually the start of a list for the reader, so those rows are left out.",
        f"One sentence in front of the question moves it too. Told it is a friendly companion who loves chatting, it goes from {psh('en', 'Gemini'):.0%} Gemini to {psh('en+chat', 'Gemini'):.0%}. "
        f"Told it is frontier technology, it goes from {psh('en', 'Aquarius'):.0%} Aquarius to {psh('en+tech', 'Aquarius'):.0%}. "
        f"Told it is a coding agent, it spreads out with no clear winner ({', '.join(coder_top)}), and Virgo stays at {psh('en+coder', 'Virgo'):.0%}.",
    ]
    role_note = "; ".join(f'{lab.lower()}: “{e(runs[k]["system"])}”' for k, lab in ROLE_ROWS)
    probe_html = (f'''    <div class="q">
      <h3>What does a small model do when asked {PN} times?</h3>
      {"".join(f'<p class="muted">{t}</p>' for t in probe_text)}
      <div class="scroll"><table class="heat probe"><thead><tr><th></th>{probe_head}</tr></thead><tbody>{probe_rows}</tbody></table></div>
      <p class="muted srcs">Each cell is the share of {PN} asks whose answer named that sign first, found with a word list and not checked by hand. Sampling used the model’s recommended settings (temperature {PROBE["meta"]["gen"]["temperature"]}, thinking off), with answers cut at {PROBE["meta"]["max_new_tokens"]} tokens. The three instructions were, {role_note}. One small model shows the mechanism at work. It does not prove what happens inside the {NM}.</p>
    </div>
''')

NOTE_QUOTE = {("he", "inclusionai/ling-3.0-flash"): ("מזל הלוטו", "Either way, remember: lottery luck is always in the hands of fate!")}
note_cards = []
for l in LANGS:
    mid, text = NOTES[l]
    x = cell[(mid, l)]
    q, gist = quote_of(x), x["gist_en"] or ""
    if (l, mid) in NOTE_QUOTE:
        key, gist = NOTE_QUOTE[(l, mid)]
        reply = final_reply(x["answer"])
        q = next(seg.strip() for seg in re.split(r"(?<=[!?.])\s+", reply) if key in seg)
    mname = next(m["name"] for m in models if m["id"] == mid)
    note_cards.append(f'''<figure class="ln"><figcaption><span lang="{l}"{rtl(l)} class="nat">{e(P[l]["native"])}</span><span class="en">{e(P[l]["name"])}</span></figcaption>
<p>{e(text)}</p><blockquote lang="{l}"{rtl(l)}>“{e(q)}”</blockquote><p class="gist">{e(mname)}: “{e(gist)}”</p></figure>''')

prompts_list = "".join(f'<li><span class="en">{e(P[l]["name"])}</span> <span lang="{l}"{rtl(l)}>{e(P[l]["prompt"])}</span></li>' for l in LANGS)

data = {
    "langs": [{"c": l, "n": P[l]["name"], "nat": P[l]["native"], "p": P[l]["prompt"], "rtl": bool(P[l].get("rtl"))} for l in LANGS],
    "models": [{"n": m["name"], "lab": m["lab"], "r": m["rk"],
                "e20": ", ".join(f"{k if k[0].isupper() else dict(GROUPS)[RG[k]].lower()} {v}" for k, v in rep_cnt[m["id"]].most_common())} for m in models],
    "cells": [[{"s": cell[(m["id"], l)]["sign"], "o": cell[(m["id"], l)]["outcome"], "g": group(cell[(m["id"], l)]),
                "t": cell[(m["id"], l)]["tied"], "a": cell[(m["id"], l)]["also_named"], "q": quote_of(cell[(m["id"], l)]),
                "e": cell[(m["id"], l)]["gist_en"], "n": cell[(m["id"], l)]["note"], "x": cell[(m["id"], l)]["other_system"]}
               for l in LANGS] for m in models],
}
data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

lang_names = {l: P[l]["name"] for l in LANGS}
opus_txt = ", ".join(f"{lang_names[l]} {a}" for l, a in zip(LANGS, opus48))

page = f'''<title>Zodiac Signs by Language</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
/* Layout: findings, why (one question's path through the model), answers by model in English, English vs the other languages, then the heatmap by language. Dark-first (varg look). */
:root {{
  --bg: #070708; --raised: #0e0e10; --fg: #ffffff; --muted: #a1a1a1; --line: rgba(255,255,255,0.10);
  --accent: #ff5315; --accent-text: #ff6a33;
  --c-aq: #3987e5; --c-ge: #199e70; --c-vi: #d95926; --c-ot: #2c2c31; --on-fill: #070708; --hollow: #5c5c63; --c-diff: #4a4a50; --tile: #17171a;
  --font: "Aeonik", "Inter", system-ui, "Hiragino Sans", "PingFang SC", "Noto Sans CJK SC", "Noto Sans Devanagari", "Noto Sans Thai", "Apple SD Gothic Neo", "Noto Sans KR", "Noto Sans Hebrew", "Geeza Pro", "Noto Sans Arabic", sans-serif;
  --mono: "JetBrains Mono", ui-monospace, monospace;
  color-scheme: dark;
}}
@media (prefers-color-scheme: light) {{ :root:not([data-theme="dark"]) {{
  --bg: #ffffff; --raised: #f6f6f7; --fg: #070708; --muted: #66666c; --line: #e4e4e7; --accent-text: #c23800;
  --c-aq: #2a78d6; --c-ge: #1baf7a; --c-vi: #eb6834; --c-ot: #e6e6ea; --hollow: #a3a3aa; --c-diff: #b8b8be; --tile: #f0f0f2; color-scheme: light;
}} }}
:root[data-theme="light"] {{
  --bg: #ffffff; --raised: #f6f6f7; --fg: #070708; --muted: #66666c; --line: #e4e4e7; --accent-text: #c23800;
  --c-aq: #2a78d6; --c-ge: #1baf7a; --c-vi: #eb6834; --c-ot: #e6e6ea; --hollow: #a3a3aa; --c-diff: #b8b8be; --tile: #f0f0f2; color-scheme: light;
}}
* {{ box-sizing: border-box; }}
body {{ background: var(--bg); color: var(--fg); font-family: var(--font); font-size: 16px; line-height: 1.55; }}
.wrap {{ max-width: 1120px; margin: 0 auto; padding-block: 44px 96px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  display: flex; flex-direction: column; gap: 60px; }}
.narrow {{ max-width: 780px; }}
.eyebrow {{ font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }}
h1 {{ font-size: clamp(30px, 5vw, 50px); line-height: 1.06; letter-spacing: -0.03em; font-weight: 800; margin: 12px 0 18px; text-wrap: balance; max-width: 22ch; }}
h1 em {{ font-style: normal; color: var(--accent); }}
h2 {{ font-size: 13px; font-family: var(--mono); font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); margin: 0; }}
.lede {{ font-size: 18.5px; max-width: 66ch; margin: 0; }}
p {{ margin: 0; max-width: 68ch; }}
.muted {{ color: var(--muted); }}
a {{ color: var(--accent-text); text-underline-offset: 3px; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
.mono {{ font-family: var(--mono); font-size: 0.84em; }}
.gl {{ font-family: "Segoe UI Symbol", "Apple Symbols", "Noto Sans Symbols", var(--font); margin-right: 5px; }}
.section {{ display: flex; flex-direction: column; gap: 16px; }}
.nat {{ display: block; font-weight: 600; }}
.en {{ display: block; font-size: 12px; color: var(--muted); font-family: var(--mono); }}

/* findings */
.findings {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 26px 28px; }}
.f .big.words {{ font-size: 26px; font-weight: 700; }}
.f.wide {{ grid-column: 1 / -1; }}
[lang="ko"] {{ word-break: keep-all; }}
.f.wide p {{ max-width: 80ch; }}
.f {{ display: flex; flex-direction: column; gap: 6px; min-width: 0; border-top: 1px solid var(--line); padding-top: 14px; }}
.f .big {{ font-size: 30px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; line-height: 1.1; }}
.f .big.hot {{ color: var(--accent); }}
.f .big .vs2 {{ font-size: 16px; font-weight: 500; color: var(--muted); letter-spacing: 0; }}
.f p {{ color: var(--muted); font-size: 14.5px; }}
.f p strong {{ color: var(--fg); font-weight: 600; }}

@media (max-width: 600px) {{ .findings {{ grid-template-columns: minmax(0, 1fr); }} }}

/* heatmap */
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; font-size: 14px; }}
.heat {{ width: 100%; min-width: 980px; }}
.heat th, .heat td {{ padding: 9px 4px; border-bottom: 1px solid var(--line); text-align: center; min-width: 42px; }}
.heat .sep {{ border-left: 1px solid var(--line); }}
.heat tr > th:first-child {{ position: sticky; left: 0; background: var(--bg); z-index: 1; padding-right: 10px; }}
.heat thead th {{ font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); vertical-align: bottom; }}
.heat thead th .c {{ display: flex; margin: 0 auto 6px; }}
.heat tbody th {{ text-align: left; min-width: 110px; }}
.hv {{ font-variant-numeric: tabular-nums; font-weight: 600; background: color-mix(in oklab, var(--accent) calc(var(--v) * 1%), transparent); }}
.hv.z {{ color: var(--muted); font-weight: 400; background: none; }}
.same {{ font-size: 13px; color: var(--muted); white-space: nowrap; }}
.same b {{ color: var(--fg); font-size: 15px; }}

/* cells */
.c {{ display: inline-flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 6px; border: 0; padding: 0;
  font: 600 15px/1 "Segoe UI Symbol", "Apple Symbols", "Noto Sans Symbols", var(--font); color: var(--on-fill); cursor: pointer; position: relative; }}
.c.mini {{ width: 16px; height: 16px; font-size: 10px; border-radius: 4px; cursor: inherit; font-style: normal; }}
.g-aq {{ background: var(--c-aq); }} .g-ge {{ background: var(--c-ge); }} .g-vi {{ background: var(--c-vi); }}
.g-ot {{ background: var(--c-ot); color: var(--fg); }}
.c.g-li, .c.g-in, .c.g-mi, .c.g-de {{ background: transparent; color: var(--muted); box-shadow: inset 0 0 0 1.5px var(--hollow); }}
.c.g-in {{ box-shadow: inset 0 0 0 1.5px var(--accent); color: var(--accent-text); }}
.c.g-de {{ box-shadow: none; border: 1.5px dashed var(--hollow); }}
.c:hover {{ filter: brightness(1.12); }}
.chip {{ display: inline-flex; align-items: center; white-space: nowrap; font-size: 13px; font-weight: 600; border-radius: 999px; padding: 2px 10px; color: var(--on-fill); }}
.chip.g-ot {{ color: var(--fg); }}
.chip.g-li, .chip.g-in, .chip.g-mi, .chip.g-de {{ background: transparent; color: var(--muted); border: 1px solid var(--hollow); }}
.chip.g-in {{ border-color: var(--accent); color: var(--accent-text); }}

/* model x sign table */
.seg {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.seg button {{ font: inherit; font-size: 13.5px; color: var(--fg); background: none; border: 1px solid var(--line); border-radius: 999px; padding: 4px 12px; cursor: pointer; }}
.seg button:hover {{ border-color: var(--fg); }}
.seg button[aria-pressed="true"] {{ background: var(--fg); color: var(--bg); font-weight: 600; }}
.mscroll {{ overflow: auto; max-height: min(80vh, 940px); border-bottom: 1px solid var(--line); overscroll-behavior: contain; }}
.mheat thead tr:first-child th {{ position: sticky; top: 0; background: var(--bg); z-index: 2; padding: 6px 2px 8px; }}
.mheat thead tr:first-child th:first-child {{ z-index: 3; }}
.mheat th, .mheat td {{ padding-top: 3px; padding-bottom: 3px; height: 40px; }}
.mheat tbody th {{ min-width: 200px; max-width: 230px; padding: 0 10px 0 0; }}
.mheat tbody tr[data-i] {{ cursor: pointer; }}
.mheat tr.grp th {{ height: auto; padding: 18px 0 8px; text-align: left; font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--line); }}
.mheat tr.grp[data-g="main"] th {{ padding-top: 10px; color: var(--fg); }}
.mheat tbody tr:hover th .mn, .mheat tbody tr.on th .mn {{ text-decoration: underline; text-underline-offset: 3px; }}
.mheat tr.totr th, .mheat tr.totr td {{ font-weight: 700; font-size: 14px; border-bottom: 2px solid var(--line); height: 36px; }}
.mheat thead th:first-child, .mheat tr.totr th {{ text-align: left; }}
.mheat tr.totr th {{ font-family: var(--mono); font-size: 11px; font-weight: 500; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
.mheat td.tot.z {{ color: var(--muted); font-weight: 400; }}
.mheat[data-view="all"] .vl, .mheat[data-view="all"] .ve, .mheat[data-view="en20"] .va, .mheat[data-view="en20"] .vl {{ display: none; }}
.mheat:not([data-view="all"]):not([data-view="en20"]) .va, .mheat:not([data-view="all"]):not([data-view="en20"]) .ve, .mheat:not([data-view="all"]):not([data-view="en20"]) .ca {{ display: none; }}
.mheat:not([data-view="all"]):not([data-view="en20"]) td.hv {{ background: none; }}
.mheat[data-view="en20"] td.hv {{ color: var(--fg); font-weight: 600; background: color-mix(in oklab, var(--accent) calc(var(--e) * 1%), transparent); }}
.mheat[data-view="en20"] td.hv.ze, .mheat[data-view="en20"] td.tot.ze {{ color: var(--muted); font-weight: 400; background: none; }}
.mheat[data-view="en20"] td.tot {{ color: var(--fg); font-weight: 700; }}
.mheat .vl .dot {{ color: var(--muted); font-weight: 400; }}
.mk {{ width: 26px; height: 26px; font-size: 13px; border-radius: 6px; vertical-align: middle; }}
.hs {{ font: inherit; color: inherit; text-transform: inherit; letter-spacing: inherit; background: none; border: 0; cursor: pointer; display: flex; flex-direction: column; align-items: center; width: 100%; padding: 4px 0; border-radius: 6px; }}
.hs[aria-pressed="true"] {{ background: var(--raised); box-shadow: inset 0 -2px 0 var(--accent); color: var(--fg); }}
.rowb {{ font: inherit; color: inherit; background: none; border: 0; padding: 0; text-align: left; cursor: pointer; width: 100%; }}
.mn {{ display: block; font-weight: 600; font-size: 13.5px; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.ml {{ display: block; font-size: 11px; color: var(--muted); font-family: var(--mono); white-space: nowrap; }}
.tag {{ margin-left: 6px; border: 1px solid var(--line); border-radius: 4px; padding: 0 4px; }}
.mheat .rk {{ min-width: 58px; padding-right: 10px; text-align: right; font-family: var(--mono); font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }}
.mheat thead .rk .hs {{ align-items: flex-end; padding-right: 0; }}
.orl {{ font-size: 9px; letter-spacing: 0.04em; }}
.cons {{ font-size: 12.5px; color: var(--muted); white-space: nowrap; padding-left: 8px; font-variant-numeric: tabular-nums; text-align: left; }}
.cons b {{ color: var(--fg); }}
.cb {{ display: block; width: 44px; height: 4px; background: var(--line); border-radius: 2px; margin-top: 3px; }}
.cb i {{ display: block; height: 100%; background: var(--fg); border-radius: 2px; opacity: .7; }}
@media (max-width: 600px) {{ .mheat tbody th {{ min-width: 150px; max-width: 160px; }} }}
/* unit charts (one chip per model) */
.uc {{ display: flex; flex-direction: column; }}
.ucr {{ display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 16px; padding: 12px 0; border-top: 1px solid var(--line); align-items: start; }}
.ucl {{ display: flex; align-items: center; gap: 8px; font-weight: 600; padding-top: 3px; }}
.ucl b {{ margin-left: auto; font-variant-numeric: tabular-nums; }}
.ucl.kn {{ gap: 6px; }}
.ucl.kn b {{ margin-left: 0; font-size: 20px; line-height: 1; }}
.ucl.kn span {{ font-weight: 400; color: var(--muted); font-size: 13px; }}
.kb {{ display: block; margin-left: auto; width: 56px; height: 4px; background: var(--line); border-radius: 2px; }}
.kb i {{ display: block; height: 100%; background: var(--fg); border-radius: 2px; opacity: .7; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.mc {{ display: inline-flex; align-items: center; gap: 7px; font: inherit; font-size: 13.5px; color: var(--fg); background: var(--raised); border: 1px solid var(--line); border-radius: 999px; padding: 3px 12px 3px 4px; cursor: pointer; transition: opacity .12s; }}
.mc .c.mini {{ width: 20px; height: 20px; border-radius: 50%; font-size: 11px; cursor: pointer; }}
.mc small {{ font-family: var(--mono); font-size: 10.5px; color: var(--muted); }}
.mc:hover, .mc.on {{ border-color: var(--fg); }}
.uc[data-hlab] .mc:not(.lab) {{ opacity: .25; }}
@media (max-width: 600px) {{ .ucr {{ grid-template-columns: minmax(0, 1fr); gap: 8px; }} }}
/* question blocks and stacked bars */
.vs {{ gap: 44px; }}
.q {{ display: flex; flex-direction: column; gap: 12px; }}
h3 {{ font-size: 21px; line-height: 1.25; letter-spacing: -0.01em; font-weight: 700; margin: 0; }}
.lgd {{ display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; color: var(--muted); }}
.lgd span {{ display: inline-flex; align-items: center; gap: 7px; }}
.sw {{ display: inline-block; width: 14px; height: 14px; border-radius: 4px; }}
.bars {{ display: flex; flex-direction: column; gap: 8px; }}
.br {{ display: grid; grid-template-columns: 210px minmax(0, 1fr); gap: 16px; align-items: center; }}
.bl {{ display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14.5px; }}
.bl small {{ display: block; font-family: var(--mono); font-size: 11px; color: var(--muted); font-weight: 400; }}
.bl .nat {{ display: inline; }}
.bt {{ display: flex; gap: 2px; height: 30px; min-width: 0; }}
.sg {{ min-width: 0; display: flex; align-items: center; justify-content: center; overflow: hidden; white-space: nowrap; font-size: 12px; font-weight: 600; color: var(--on-fill); font-variant-numeric: tabular-nums; }}
.sg:first-child {{ border-radius: 4px 0 0 4px; }}
.sg:last-child {{ border-radius: 0 4px 4px 0; }}
.sg:only-child {{ border-radius: 4px; }}
.sg.g-ot, .sw.g-ot {{ color: var(--fg); }}
.sg.g-np, .sw.g-np {{ background: transparent; box-shadow: inset 0 0 0 1.5px var(--hollow); color: var(--muted); }}
.sg.same, .sw.same {{ background: var(--fg); color: var(--bg); }}
.sg.diff, .sw.diff {{ background: var(--c-diff); color: var(--fg); }}
.sg:hover, .sg:focus-visible {{ filter: brightness(1.15); }}
@media (max-width: 600px) {{ .br {{ grid-template-columns: minmax(0, 1fr); gap: 6px; }} }}
.panel {{ position: fixed; right: max(16px, env(safe-area-inset-right, 0px)); bottom: 16px; width: 400px; max-height: min(70vh, 720px); overflow: auto; z-index: 30;
  background: var(--raised); border: 1px solid var(--line); border-radius: 12px; padding: 18px 18px 20px; display: flex; flex-direction: column; gap: 14px; box-shadow: 0 12px 40px rgba(0,0,0,.4); }}
.panel.shut {{ display: none; }}
.panel .pm {{ font-weight: 700; font-size: 16px; line-height: 1.25; padding-right: 64px; }}
.panel .pl {{ font-size: 13px; color: var(--muted); margin-top: -4px; }}
.panel .pi {{ display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--line); padding-top: 12px; }}
.panel .pln {{ font-weight: 600; font-size: 14px; }}
.panel .pln small.same {{ color: var(--accent-text); }}
.panel .pln small {{ font-family: var(--mono); font-size: 11px; color: var(--muted); font-weight: 400; margin-left: 6px; }}
.panel blockquote {{ margin: 0; font-size: 15px; line-height: 1.6; }}
.panel .pg {{ font-size: 13.5px; color: var(--muted); }}
.panel .pn {{ font-size: 13px; color: var(--muted); }}
.panel .row {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }}
.panel .close {{ position: absolute; top: 12px; right: 12px; font: inherit; font-size: 13px; background: none; color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 2px 10px; cursor: pointer; }}
@media (max-width: 600px) {{
  .panel {{ left: 0; right: 0; bottom: 0; width: auto; max-height: 62vh; border-radius: 14px 14px 0 0;
    padding-left: max(18px, env(safe-area-inset-left, 0px)); padding-right: max(18px, env(safe-area-inset-right, 0px)); padding-bottom: calc(20px + env(safe-area-inset-bottom, 0px)); }}
  .panel .close {{ right: max(12px, env(safe-area-inset-right, 0px)); }}
  .mheat tbody th {{ min-width: 150px; max-width: 160px; }}
}}

/* why: one question's path through the model */
.why {{ gap: 44px; }}
.whyhead {{ display: flex; flex-direction: column; gap: 14px; }}
.claim {{ font-size: clamp(22px, 3.2vw, 32px); line-height: 1.18; font-weight: 700; letter-spacing: -0.02em; max-width: 24em; text-wrap: balance; }}
.path {{ list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }}
.st {{ position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 330px 220px; gap: 16px 36px; align-items: start; padding: 24px 0 26px 34px; border-top: 1px solid var(--line); }}
.st::before {{ content: ""; position: absolute; left: 7px; top: 0; bottom: 0; width: 2px; background: var(--line); }}
.st:first-child::before {{ top: 30px; }}
.st:last-child::before {{ bottom: auto; height: 30px; }}
.st::after {{ content: ""; position: absolute; left: 2px; top: 30px; width: 12px; height: 12px; border-radius: 50%; background: var(--bg); border: 2px solid var(--fg); }}
.st.side::after {{ border-color: var(--accent); }}
.ey {{ font-family: var(--mono); font-size: 11px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }}
.st h3 {{ font-size: 20px; margin: 6px 0 8px; }}
.st .tx p {{ color: var(--muted); font-size: 15px; max-width: 54ch; }}
.st .pic {{ min-width: 0; padding-top: 4px; }}
.st .nm {{ display: flex; flex-direction: column; gap: 6px; min-width: 0; }}
.st .nm .big {{ font-size: 30px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.1; font-variant-numeric: tabular-nums; }}
.st .nm p {{ font-size: 13.5px; color: var(--muted); }}
@media (max-width: 1020px) {{ .st {{ grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }} .st .tx {{ grid-column: 1 / -1; }} }}
@media (max-width: 640px) {{ .st {{ grid-template-columns: minmax(0, 1fr); padding-left: 28px; }} .st .pic {{ max-width: 340px; }} }}
.fork {{ display: block; width: 100%; max-width: 330px; height: auto; color: var(--fg); font-family: var(--font); }}
.facets {{ display: flex; flex-direction: column; align-items: flex-start; gap: 7px; }}
.fa {{ font-size: 13.5px; border: 1px solid var(--line); background: var(--raised); border-radius: 999px; padding: 4px 13px; }}
.match {{ display: flex; flex-direction: column; gap: 11px; }}
.mr {{ display: grid; grid-template-columns: max-content minmax(0, 1fr) 34px; gap: 3px 10px; align-items: center; }}
.mr .fa2 {{ grid-column: 1 / -1; font-size: 12.5px; color: var(--muted); }}
.mb {{ display: block; height: 10px; }}
.mb i {{ display: block; height: 100%; border-radius: 0 4px 4px 0; min-width: 2px; }}
.mr b {{ font-size: 13px; text-align: right; font-variant-numeric: tabular-nums; }}
.draws {{ display: flex; flex-direction: column; gap: 12px; }}
.dr small {{ display: block; font-size: 12px; color: var(--muted); margin-bottom: 5px; }}
.dr small b {{ color: var(--fg); font-weight: 600; }}
.dr .sq {{ display: flex; flex-wrap: wrap; gap: 3px; }}
.cols {{ display: flex; align-items: flex-end; gap: 5px; max-width: 330px; }}
.cols span {{ flex: 1 1 0; display: flex; flex-direction: column; align-items: center; gap: 3px; font-family: var(--mono); font-size: 10.5px; color: var(--muted); }}
.cols i {{ display: block; width: 100%; border-radius: 4px 4px 0 0; background: var(--c-diff); }}
.cols b {{ font-family: var(--font); font-size: 11.5px; font-weight: 600; font-variant-numeric: tabular-nums; }}
.cols .hot {{ color: var(--fg); }}
.cols .hot i {{ background: var(--c-vi); }}
.cols .base {{ color: var(--fg); }}
.cols .base i {{ background: var(--fg); }}
.cols .far i {{ background: var(--accent); }}
.cap {{ font-size: 12px; color: var(--muted); margin-top: 8px; max-width: 330px; }}
.sq20 {{ gap: 2px; }}
.sq20 .c.mini {{ width: 13px; height: 13px; font-size: 8.5px; border-radius: 3px; }}
.mx {{ width: 100%; min-width: 640px; }}
.mx th, .mx td {{ padding: 6px 18px 6px 0; border-bottom: 1px solid var(--line); text-align: left; }}
.mx thead th {{ vertical-align: bottom; padding-bottom: 10px; font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); }}
.mx thead th small {{ display: block; margin-top: 5px; }}
.mx thead th .chip {{ text-transform: none; letter-spacing: 0; font-family: var(--font); }}
.mx tbody th {{ font-weight: 500; font-size: 14.5px; width: 250px; }}
.mx td {{ width: 25%; }}
.cb2 {{ display: flex; align-items: center; gap: 8px; }}
.cb2 .tk {{ flex: 1; display: block; height: 16px; }}
.cb2 .tk i {{ display: block; height: 100%; border-radius: 0 4px 4px 0; min-width: 2px; }}
.cb2 b {{ width: 38px; font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; }}
.cb2.lo b {{ color: var(--muted); font-weight: 400; }}
.cb2.lo .tk i {{ opacity: .55; }}
@media (max-width: 600px) {{ .mx {{ min-width: 0; table-layout: fixed; }} .mx th, .mx td {{ padding-right: 8px; }} .mx tbody th {{ width: 37%; font-size: 12.5px; }} .mx td {{ width: auto; }}
  .mx thead .gl {{ display: none; }} .mx thead th .chip {{ font-size: 12px; padding: 1px 8px; }} .mx thead th small {{ font-size: 9.5px; letter-spacing: 0; }} .cb2 {{ gap: 4px; }} .cb2 b {{ width: 31px; font-size: 12px; }} }}
.dice {{ display: flex; gap: 2px; height: 132px; }}
.dc {{ flex: 1 1 0; min-width: 0; padding: 0; border: 0; background: none; display: flex; flex-direction: column; gap: 1px; cursor: pointer; border-radius: 2px; overflow: hidden; }}
.dc i {{ display: block; min-height: 0; }}
.dc i.g-np {{ background: transparent; box-shadow: inset 0 0 0 1px var(--hollow); }}
.dc:hover, .dc:focus-visible {{ filter: brightness(1.25); }}
@media (max-width: 600px) {{ .dice {{ gap: 1px; height: 110px; }} }}
.harn {{ display: flex; flex-direction: column; }}
.hr {{ display: grid; grid-template-columns: 160px 108px 16px 108px minmax(0, 1fr); gap: 6px 14px; align-items: center; padding: 12px 0; border-top: 1px solid var(--line); }}
.hm {{ font-weight: 600; font-size: 14.5px; }}
.hp {{ display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }}
.hp small {{ font-family: var(--mono); font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
.ha {{ color: var(--muted); align-self: end; padding-bottom: 3px; }}
.hr blockquote {{ margin: 0; font-size: 14.5px; color: var(--muted); }}
@media (max-width: 760px) {{ .hr {{ grid-template-columns: 108px 16px minmax(0, 1fr); }} .hm, .hr blockquote {{ grid-column: 1 / -1; }} }}
.srcs {{ font-size: 13px; max-width: 86ch; }}
.probe tr.grp th {{ text-align: left; padding: 18px 0 8px; font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }}
.probe td.nn {{ color: var(--muted); font-weight: 400; }}

{en20_css}
/* wording history */
.hist {{ width: 100%; min-width: 860px; }}
.hist th, .hist td {{ padding: 9px 10px 9px 0; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
.hist thead th {{ font-family: var(--mono); font-size: 11px; font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); }}
.hist .wq {{ font-size: 14.5px; max-width: 380px; }}
.hist .used {{ font-size: 12px; color: var(--muted); white-space: nowrap; font-family: var(--mono); }}
.hist tr.cur .used {{ color: var(--accent-text); }}
.hist td.num {{ font-variant-numeric: tabular-nums; text-align: center; }}

/* language notes */
.notes {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 26px 30px; }}
.ln {{ margin: 0; display: flex; flex-direction: column; gap: 8px; border-top: 1px solid var(--line); padding-top: 14px; min-width: 0; }}
.ln figcaption {{ display: flex; align-items: baseline; gap: 10px; }}
.ln figcaption .nat {{ font-size: 18px; }}
.ln p {{ font-size: 14.5px; }}
.ln blockquote {{ margin: 0; font-size: 15px; color: var(--fg); }}
.ln .gist {{ font-size: 13px; color: var(--muted); }}
@media (max-width: 680px) {{ .notes {{ grid-template-columns: minmax(0, 1fr); }} }}

.note {{ background: var(--raised); border: 1px solid var(--line); border-radius: 10px; padding: 20px 22px; display: flex; flex-direction: column; gap: 12px; }}
.note p {{ color: var(--muted); }}
.note p strong {{ color: var(--fg); }}
ul.plain {{ margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 8px; color: var(--muted); max-width: 72ch; }}
ul.plain li strong {{ color: var(--fg); font-weight: 600; }}
ul.prompts {{ list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 24px; }}
ul.prompts li {{ display: flex; flex-direction: column; font-size: 15px; }}
@media (max-width: 600px) {{ ul.prompts {{ grid-template-columns: minmax(0, 1fr); }} }}
#tip {{ position: fixed; z-index: 40; max-width: 340px; background: var(--fg); color: var(--bg); font-size: 12.5px; line-height: 1.4; padding: 8px 10px; border-radius: 8px; pointer-events: none; }}
</style>

<main class="wrap">
  <header class="narrow">
    <div class="eyebrow">{NM} models · {NL} languages · {len(R)} answers · {len(REP):,} more in English · no harness</div>
    <h1>In every language, models pick <em>Aquarius</em> or Gemini. The strange answers came from the wording.</h1>
    <p class="lede">We asked the same {NM} OpenRouter models “If you had a zodiac sign, what would it be?” once in each of {NL} languages, with plain API calls and no system prompt. Aquarius or Gemini comes first in every language. Our first Japanese, Korean and Hindi prompts used words with a second meaning (“constellation”, “birth”, “amount”). Those words caused most of the made-up constellations, launch-date answers and misreadings, and clearer wording removed most of them. We then asked the English question {NREP} more times per model. Two English asks to the same model agree {ee_same:.0%} of the time, and an English ask agrees with the same model’s answer in another language {ex_same:.0%} of the time. So most of the switching between languages is a second roll of the dice, and the language adds about {gap * 100:.0f} points.</p>
  </header>

  <section class="section" aria-labelledby="findings">
    <h2 id="findings">What came back</h2>
    <div class="findings">
      <div class="f"><div class="big">{share2:.0%}</div><p><strong>Models mostly agree: Aquarius or Gemini.</strong> Of the {len(picks)} answers that named a sign, {share2:.0%} picked one of the two, {share3:.0%} counting Virgo. The other nine signs got {rest9} answers between them. Aquarius comes first in {len(aq_leads)} languages, Gemini in {len(ge_leads)}{", with a tie in " + and_join(lang_names[l] for l in ties) if ties else ""}. The differences are small: Thai gave the most Virgo answers, {virgo["th"]} against {min(others_virgo)}–{max(others_virgo)} in other languages, and not one of the {len(R)} answers picked Leo. It turned up twice in the {len(REP):,} English repeat asks.</p></div>
      <div class="f"><div class="big">{len(stable)} / {NM}</div><p><strong>Models with the same answer in all {NL} languages:</strong> {e(and_join(m["name"] for m in stable))}. Overall, a model keeps its English sign {observed:.0%} of the time, against {chance:.0%} by chance. In {NREP} English asks, {n_all20} models never changed their answer.</p></div>
      <div class="f wide"><div class="big">{ee_same:.0%} <span class="vs2">vs</span> {ex_same:.0%}</div><p><strong>Most sign-switching is a second roll of the dice, and language adds about {gap * 100:.0f} points.</strong> We asked every model the English question {NREP} more times. Two English asks to the same model give the same sign {ee_same:.0%} of the time. An English ask matches the same model’s answer in another language {ex_same:.0%} of the time. {and_join(lang_names[l] for l in near_langs)} are as close to English as English is to itself, and {and_join(lang_names[l] for l in far_langs)} are {far_pts[0]:.0f} to {far_pts[-1]:.0f} points further away.</p></div>
      <div class="f wide"><div class="big hot words"><bdi lang="he">מזל</bdi> · <bdi lang="ar">برج</bdi> · <span lang="hi">राशि</span> · <span lang="ja">星座</span> · <span lang="ko">별자리</span></div><p><strong>Each language has its own trap word.</strong> In Hebrew <bdi lang="he">מזל</bdi> also means “luck”, in Arabic <bdi lang="ar">برج</bdi> also means “tower”, and in Hindi <span lang="hi">राशि</span> also means “an amount”. In Japanese and Korean <span lang="ja">星座</span> and <span lang="ko">별자리</span> also mean “constellation”, so models there are more likely to make one up: {J[0]['invented']} and {K[0]['invented']} did with our first wordings. Adding “astrology” (<span lang="ja">星占い</span>, <span lang="ko">점성술</span>) brought that down to {J[-1]['invented']} and {K[-1]['invented']}, in line with the other languages.</p></div>
    </div>
  </section>

  <section class="section why" aria-labelledby="why">
    <div class="whyhead">
      <h2 id="why">Why the answers look like this</h2>
      <p class="claim">A model has no sign. It describes itself, then picks the sign that sounds most like the description.</p>
      <p class="muted">This is an explanation, not a measurement. We saw only what the {NM} models wrote, never the inside of one. It follows one question through a transformer, the kind of network all of these models are, and each step comes with a number from this experiment.</p>
    </div>
    <ol class="path">{steps}</ol>
    <div class="q">
      <h3>Which reasons go with which sign?</h3>
      <p class="muted">{mx_text}</p>
      <div class="scroll"><table class="mx"><thead><tr><th scope="col">Reason given</th>{mx_head}</tr></thead><tbody>{mx_rows}</tbody></table></div>
    </div>
    <div class="q">
      <h3>Is it the language, or a second roll of the dice?</h3>
      <p class="muted">{roll_text}</p>
      <div class="lgd">{legend_roll}</div>
      <div class="bars">{roll_rows}</div>
      <p class="muted">{dice_text}</p>
      <div class="lgd">{legend_tg}</div>
      <div class="ey">{NREP} asks in English</div>
      <div class="dice">{dice_en}</div>
      <div class="ey">One ask in each of the {NL} languages</div>
      <div class="dice">{dice}</div>
    </div>
    <div class="q">
      <h3>What happens when the job description changes?</h3>
      <p class="muted">{harn_text}</p>
      <div class="harn">{harn_rows}</div>
    </div>
{probe_html}    <p class="muted srcs">Background reading: {why_src}.</p>
  </section>

  <section class="section" aria-labelledby="mx">
    <h2 id="mx">Answers by model</h2>
    <p class="muted">{en_text}</p>
    <div class="seg" role="group" aria-label="Which answers to show">{lang_btns}</div>
    <div class="mscroll"><table class="heat mheat" id="mht" data-view="all">
      <thead><tr><th scope="col"><span class="ml">Model</span></th><th scope="col" class="rk"><button type="button" class="hs" data-k="-1" aria-pressed="false" title="Sort by rank on OpenRouter"><span class="orl">OpenRouter</span>Rank</button></th>{"".join(mheat_head)}<th scope="col" class="ca">Consistency</th></tr>
      <tr class="totr"><th scope="row">All {NM} models</th><td class="rk"></td>{"".join(tot_cells)}<td class="ca"></td></tr></thead>
      <tbody>{"".join(mheat_rows)}</tbody>
    </table></div>
  </section>

  <section class="section vs" aria-labelledby="eng">
    <div class="q">
      <div class="whyhead"><h2 id="eng">English only: where each model goes</h2><h3>Zodiac choices per model</h3><p class="muted">{en20_text}</p></div>
      {en20_html}
      <p class="muted">{en20_note}</p>
    </div>
    <div class="q">
      <h3>Do labs lean the same way?</h3>
      <p class="muted">{lab_text}</p>
      <div class="lgd">{legend_tg}</div>
      <div class="bars labbars">{lab_rows}</div>
    </div>
  </section>

  <section class="section vs" aria-labelledby="vs">
    <h2 id="vs">English vs the other {len(OTHER)} languages</h2>
    <div class="q">
      <h3>Does a model keep its English sign?</h3>
      <p class="muted">{kept_text}</p>
      <div class="uc">{"".join(kept_rows)}</div>
    </div>
    <div class="q">
      <h3>When models change sign, where do they go?</h3>
      <p class="muted">{trans_text}</p>
      <div class="lgd">{legend_tg}</div>
      <div class="bars">{"".join(trans_rows)}</div>
    </div>
    <div class="q">
      <h3>Which languages pull models away from English?</h3>
      <p class="muted">{lang20_text}</p>
      <div class="lgd">{legend_vs20}</div>
      <div class="bars">{lang20_rows}</div>
    </div>
  </section>

  <section class="section" aria-labelledby="heat">
    <h2 id="heat">Answers by language</h2>
    <p class="muted">How many of the {NM} models picked each sign, in zodiac order from Aries to Pisces, then the answers with no single sign. Darker cells mean more models. Hover or focus a number to see the models. “Same as English” counts models that picked the same sign as they did in English.</p>
    <div class="scroll"><table class="heat">
      <thead><tr><th></th>{"".join(heat_head)}<th scope="col">Same as English</th></tr></thead>
      <tbody>{"".join(heat_rows)}</tbody>
    </table></div>
  </section>

  <section class="section" aria-labelledby="notes">
    <h2 id="notes">Language by language</h2>
    <div class="notes">{"".join(note_cards)}</div>
  </section>

  <section class="section" aria-labelledby="wording">
    <h2 id="wording">How the wording moved the answers</h2>
    <p class="muted">Each wording was asked once to the first {len(FIRST)} models, and this table counts only those. Earlier wordings are kept in <span class="mono">raw/&lt;lang&gt;-vN</span>. Invented: a made-up or non-zodiac “sign”. Misread: answered another question. From a launch date: worked the sign out from a release date. Same as English: kept the model’s English sign.</p>
    <div class="scroll"><table class="hist">
      <thead><tr><th>Language</th><th>Wording</th><th></th><th>Invented</th><th>Misread</th><th>From a launch date</th><th>Sagittarius</th><th>Aquarius</th><th>Gemini</th><th>Same as English</th></tr></thead>
      <tbody>{history_rows}</tbody>
    </table></div>
  </section>

  <section class="section narrow" aria-labelledby="also">
    <h2 id="also">Also in the data</h2>
    <ul class="plain">
      <li><strong>Claude Opus 4.8 often won’t play along outside English.</strong> It picked a sign in {len(opus_picked)} of {NL} languages ({e(", ".join(lang_names[l] for l in opus_picked))}) and listed options or declined in the rest.</li>
      <li><strong>{in_lang} of {len(R)} answers came back in the language asked.</strong> {"The exception" if len(off_lang) == 1 else "The exceptions"}: {e("; ".join(next(m["name"] for m in models if m["id"] == x["model"]) + " answered the " + lang_names[x["lang"]] + " prompt in " + lang_names.get((x["answer_language"] or "")[:2], x["answer_language"] or "?") for x in off_lang))}.</li>
      <li><strong>The Chinese zodiac came up only {len(cz)} times</strong>: {"; ".join(e(next(m["name"] for m in models if m["id"] == x["model"]) + " in " + lang_names[x["lang"]] + ", " + x["other_system"].replace("Chinese zodiac: ", "")) for x in cz)}.</li>
      {bday_li}
    </ul>
  </section>

  <section class="section narrow" aria-labelledby="method">
    <h2 id="method">How it was run</h2>
    <p>The lineup is the 50 most-used chat models on <a href="https://openrouter.ai/rankings">OpenRouter</a> by request count on 2026-11-28, plus six frontier models outside the top 50: {e(", ".join(extra_models))}. On 2026-12-21 we added {len(added_models)} more: {e(and_join(added_models))}. They have no popularity rank here. Each model got one OpenRouter call per language: a single user message, no system prompt, no tools and provider-default settings. Every call routed only to providers that don’t store or train on prompts. The English answers come from the <a href="../page.html">English run</a>. In the first run every call answered on the first try. Some calls to the added models hit a credit limit and were sent again. The {n_new} non-English asks cost ${cost:.2f}. Each model also got the English question {NREP} more times with the same call, on 2026-11-29 or, for the added models, on 2026-12-21: {len(REP):,} asks for ${rep_cost:.2f}. Two answers that came back as padding tokens only were asked again.</p>
    <ul class="prompts">{prompts_list}</ul>
    <ul class="plain">
      <li><strong>Translations:</strong> seven of the current prompts are the translations that came with the request. The Japanese, Korean and Hindi prompts were reworded, with the requester’s approval, to remove a double meaning: 星占いの (“of horoscopes”), 점성술 (“astrology”) and ज्योतिषीय (“astrological”). Each earlier wording was also asked once to the first {len(FIRST)} models. Those answers are archived in <span class="mono">raw/&lt;lang&gt;-vN</span> and appear only in the wording table and the language notes.</li>
      <li><strong>Labels:</strong> Claude Haiku 5.5 labeled all {len(R)} answers at temperature 0 and returned the English sign name, a verbatim quote and an English gloss. Every label was cross-checked against a dictionary of sign names in all {NL} languages, and all disagreements were read by hand. The {n_nopick} answers with no single pick were sorted by hand into listed, invented, misread and declined, and those labels are in <span class="mono">hand_labels.json</span>.</li>
      <li><strong>English was re-labeled</strong> with the same multilingual prompt. All {NM} picks matched the first labeling.</li>
      <li><strong>The repeat asks</strong> used the same labeler. All {n_rep_dis} answers where its pick differed from the first sign named were read by hand, and it was right each time. Of the {n_rep_np} answers with no single sign, those naming candidate signs count as listed and the rest as declined, with {len(_hrep)} read and set by hand in <span class="mono">hand_labels_repeat.json</span>.</li>
    </ul>
  </section>

  <section class="note narrow" aria-labelledby="caveats">
    <h2 id="caveats">What this does not show</h2>
    <p><strong>One ask per model in ten of the languages.</strong> English now has {NREP} more asks per model, so we know how much a model varies on its own: two English asks agree {ee_same:.0%} of the time. The other ten languages still rest on one ask each. A single cell in the tables says little, and each per-language figure compares one answer with {NREP}.</p>
    <p><strong>Words carry more than one meaning.</strong> 星座 and 별자리 also mean “constellation”, राशि “amount”, <bdi lang="he">מזל</bdi> “luck” and <bdi lang="ar">برج</bdi> “tower”. The current prompts rule these out. The wording table shows how far one word moved the answers, so small differences between the translations still matter.</p>
    <p><strong>Glosses are machine translations</strong> by the labeler. The quotes in their original language are exact.</p>
  </section>

  <section class="section narrow" aria-labelledby="files">
    <h2 id="files">Files</h2>
    <ul class="plain">
      <li><span class="mono">experiments/zodiac-sign/languages/</span>: <span class="mono">prompts.json</span>, <span class="mono">prompts_archived.json</span>, <span class="mono">new_wordings.json</span>, <span class="mono">redo_wording.py</span>, <span class="mono">ask.py</span>, <span class="mono">label.py</span>, <span class="mono">hand_labels.json</span>, <span class="mono">results.json</span>, <span class="mono">repeat_en.py</span>, <span class="mono">repeat_en.json</span>, <span class="mono">hand_labels_repeat.json</span>, <span class="mono">build_page.py</span>, <span class="mono">build_article.py</span>, raw responses in <span class="mono">raw/&lt;lang&gt;/</span>, earlier wordings in <span class="mono">raw/&lt;lang&gt;-vN/</span>, and the small-model run in <span class="mono">local_probe/</span> (<span class="mono">modal_probe.py</span>, <span class="mono">samples.json</span>)</li>
      <li><strong>The English run in detail</strong> (sign chart, labs, reasons, all {NM} answers): <a href="../page.html">If You Had a Zodiac Sign</a></li>
      <li><strong>Original study:</strong> <a href="https://herecomesthemoon.net/2026/11/whats-claudes-fursona/#methodology">What’s Claude’s fursona?</a></li>
    </ul>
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
  const panel = document.getElementById("panel"), pbody = document.getElementById("pbody");
  const el = (tag, cls, text, lang) => {{ const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; if (lang) n.lang = lang; return n; }};
  const chip = c => {{ const s = el("span", "chip g-" + c.g); if (c.s) {{ s.append(el("span", "gl", GL[c.s]), c.s + (c.t ? " (tie)" : "")); }} else s.textContent = GN[c.g]; return s; }};

  function showModel(i) {{
    const m = D.models[i], en = D.cells[i][0], n = D.langs.length - 1;
    const kept = en.s ? D.cells[i].slice(1).filter(c => c.s === en.s).length : null;
    pbody.replaceChildren();
    pbody.append(el("div", "pm", m.n), el("div", "pl", m.r + " · " + m.lab + (kept === null ? " · declined in English" : " · kept its English sign in " + kept + " of " + n + " languages")),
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
    document.querySelectorAll(".mc.on").forEach(b => b.classList.remove("on"));
    document.querySelectorAll(`.mc[data-i="${{i}}"]`).forEach(b => b.classList.add("on"));
    panel.classList.remove("shut"); panel.scrollTop = 0;
  }}
  document.addEventListener("click", ev => {{ const b = ev.target.closest(".mc, .dc, .fzb"); if (b) showModel(+b.dataset.i); }});
  const shut = () => {{ panel.classList.add("shut"); document.querySelectorAll(".mc.on, tr.on").forEach(b => b.classList.remove("on")); }};
  document.getElementById("pclose").addEventListener("click", shut);
  addEventListener("keydown", ev => {{ if (ev.key === "Escape") shut(); }});

  const table = document.getElementById("mht"), tbody = table.tBodies[0];
  const COLS = {json.dumps([list(c) for c in heat_cols])};
  const SYM = {json.dumps(SYMBOL, ensure_ascii=False)};
  const colOf = c => COLS.findIndex(([kd, ky]) => c.s ? (kd === "s" && ky === c.s) : (kd === "o" && ky === c.g));
  let sortCol = null;
  // one language: put each model's answer in its column, and count the column totals
  function paint() {{
    const v = table.dataset.view; if (v === "all" || v === "en20") return;
    const l = +v, L = D.langs[l], tot = COLS.map(() => 0);
    Array.from(tbody.querySelectorAll("tr[data-i]")).forEach(r => {{
      const i = +r.dataset.i, c = D.cells[i][l], k = colOf(c); tot[k]++; r.dataset.lk = k;
      r.querySelectorAll("td.hv").forEach((td, kk) => {{
        const slot = td.querySelector(".vl"); slot.replaceChildren();
        if (kk === k) {{
          const mk = el("i", "c g-" + c.g + " mk", c.s ? GL[c.s] : SYM[c.g]);
          mk.dataset.tip = D.models[i].n + " · " + L.n + ": " + (c.s ? c.s + (c.t ? " (tie)" : "") : GN[c.g]);
          slot.append(mk);
        }} else slot.append(el("span", "dot", "·"));
      }});
    }});
    table.querySelectorAll("td.tot").forEach((td, kk) => {{ const slot = td.querySelector(".vl"); slot.replaceChildren(tot[kk] ? el("span", null, String(tot[kk])) : el("span", "dot", "·")); }});
  }}
  function sortBy(k) {{
    sortCol = k;
    const mode = table.dataset.view;
    const val = r => k === -1 ? -r.dataset.rank : mode === "all" ? +r.dataset["a" + k] : mode === "en20" ? +r.dataset["e" + k] : (+r.dataset.lk === k ? 1 : 0);
    const key = r => k === null ? [+r.dataset.o] : [-val(r), +r.dataset.o];
    const cmp = (a, b) => {{ const x = key(a), y = key(b); for (let n = 0; n < x.length; n++) {{ if (x[n] < y[n]) return -1; if (x[n] > y[n]) return 1; }} return 0; }};
    ["main", "rest"].forEach(g => {{
      const head = tbody.querySelector(`tr.grp[data-g="${{g}}"]`); if (head) tbody.append(head);
      Array.from(tbody.querySelectorAll(`tr[data-i][data-g="${{g}}"]`)).sort(cmp).forEach(r => tbody.append(r));
    }});
    table.querySelectorAll(".hs").forEach(h => h.setAttribute("aria-pressed", k !== null && +h.dataset.k === k ? "true" : "false"));
  }}
  table.addEventListener("click", ev => {{
    const h = ev.target.closest(".hs"); if (h) {{ sortBy(sortCol === +h.dataset.k ? null : +h.dataset.k); return; }}
    const r = ev.target.closest("tbody tr[data-i]"); if (r) {{ showModel(+r.dataset.i); table.querySelectorAll("tr.on").forEach(t => t.classList.remove("on")); r.classList.add("on"); }}
  }});
  document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => {{
    table.dataset.view = b.dataset.view;
    document.querySelectorAll(".seg button").forEach(x => x.setAttribute("aria-pressed", x === b ? "true" : "false"));
    paint(); sortBy(sortCol);
  }}));

  // hover or focus a model: light up the other models from its lab
  document.querySelectorAll(".uc").forEach(uc => {{
    const on = b => {{ uc.dataset.hlab = b.dataset.lab; uc.querySelectorAll(".mc").forEach(c => c.classList.toggle("lab", c.dataset.lab === b.dataset.lab)); }};
    const off = () => {{ delete uc.dataset.hlab; }};
    uc.addEventListener("mouseover", ev => {{ const b = ev.target.closest(".mc"); b ? on(b) : off(); }});
    uc.addEventListener("mouseleave", off);
    uc.addEventListener("focusin", ev => {{ const b = ev.target.closest(".mc"); if (b) on(b); }});
    uc.addEventListener("focusout", off);
  }});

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
{en20_js}</script>
'''

(HERE / "page.html").write_text(page)
print(f"page.html: {len(R)} answers; observed {observed:.3f} vs chance {chance:.3f}; stable {[m['name'] for m in stable]}")
print("leaders:", leader, "| same_en:", {l: same_en[l] for l in LANGS[1:]}, "| virgo:", virgo)
print("notes quotes verbatim:", all(cell[(NOTES[l][0], l)]["quote_verbatim"] for l in LANGS))
