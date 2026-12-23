"""Label every answer (8 languages x 56 models) with Claude Haiku 5.5, cross-check with a
multilingual sign-name dictionary, and write results.json.

English is re-labeled with this same prompt so all languages share one labeler.
Labels are cached in labels/<lang>/<model>.json.
Usage: set -a; source ../.env; set +a; python3 -I label.py
"""
import concurrent.futures as cf
import json
import os
import re
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://openrouter.ai/api/v1/chat/completions"
LABELER = "anthropic/claude-haiku-5.5"
PROMPTS = json.loads((HERE / "prompts.json").read_text())
ROWS = [dict(zip(["rank", "requests", "model", "name", "why"], l.split("\t")))
        for l in (HERE / "../openrouter/models.tsv").read_text().splitlines()[1:] if l.strip()]
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]

# Sign names in the 8 languages. Thai/Hindi/CJK have no word boundaries, so a few
# patterns exclude month names that share the stem (เมษายน = April, etc.).
SIGN_PATTERNS = {
    "Aries": [r"\bAries\b", "白羊座", "牡羊座", "おひつじ座", r"\b[Оо]в(?:ен|на|ну|ном|не)\b", "मेष", r"เมษ(?!า)", r"(?i)bạch dương"],
    "Taurus": [r"\bTaurus\b", r"\b[Tt]auro\b", "金牛座", "おうし座", "牡牛座", r"\b[Тт]ел(?:ец|ьца|ьцу|ьцом|ьце)\b", "वृषभ", r"พฤษภ(?!า)", r"(?i)kim ngưu"],
    "Gemini": [r"\bGemini\b", r"\b[Gg][ée]minis\b", "双子座", "雙子座", "ふたご座", r"\b[Бб]лизнец(?:ы|ов|ам|ами|ах)?\b", "मिथुन", "เมถุน", r"(?i)song tử"],
    "Cancer": [r"\bCancer\b", r"\b[Cc][áa]ncer\b", "巨蟹座", "かに座", "蟹座", r"\bРак(?:а|у|ом|е)?\b", "कर्क", r"กรกฎ(?!า)", r"(?i)cự giải"],
    "Leo": [r"\bLeo\b", "狮子座", "獅子座", "しし座", r"\b(?:Лев|Льв(?:а|у|ом|е))\b", "सिंह", "สิงห์", r"(?i)sư tử"],
    "Virgo": [r"\bVirgo\b", "处女座", "處女座", "室女座", "おとめ座", "乙女座", r"\bДев(?:а|ы|е|у|ой)\b", "कन्या", "กันย์", r"(?i)xử nữ"],
    "Libra": [r"\bLibra\b", "天秤座", "天平座", "てんびん座", r"\bВес(?:ы|ов|ам|ами|ах)\b", "तुला", "ตุลย์", r"(?i)thiên bình"],
    "Scorpio": [r"\bScorpio\b", r"\b[Ee]scorpi(?:o|ón|on)\b", "天蝎座", "天蠍座", "さそり座", "蠍座", r"\b[Сс]корпион(?:а|у|ом|е)?\b", "वृश्चिक", "พิจิก", r"(?i)thiên yết|bọ cạp|hổ cáp|thần nông"],
    "Sagittarius": [r"\bSagittarius\b", r"\b[Ss]agitario\b", "射手座", "人马座", "人馬座", "いて座", r"\b[Сс]трел(?:ец|ьца|ьцу|ьцом|ьце)\b", "धनु", "ธนู", r"(?i)nhân mã"],
    "Capricorn": [r"\bCapricorn\b", r"\b[Cc]apricornio\b", "摩羯座", "魔羯座", "山羊座", "やぎ座", r"\b[Кк]озерог(?:а|у|ом|е)?\b", "मकर", "ราศีมังกร", r"(?i)ma kết"],
    "Aquarius": [r"\bAquarius\b", r"\b[Aa]cuario\b", "水瓶座", "宝瓶座", "寶瓶座", "みずがめ座", r"\b[Вв]одоле(?:й|я|ю|ем|е)\b", "कुंभ", "कुम्भ", "กุมภ์", r"(?i)bảo bình"],
    "Pisces": [r"\bPisces\b", r"\b[Pp]iscis\b", "双鱼座", "雙魚座", "うお座", "魚座", r"\bРыб(?:ы|ам|ами|ах)?\b", "मीन", r"มีน(?!า)", r"(?i)song ngư"],
}
# Korean, Hebrew, Arabic. Hebrew and Arabic attach one-letter prefixes (ה ב ל ו מ ש כ / و ب ل ف ك),
# and many sign names are ordinary words (bucket, scales, bow), so this is a cross-check only.
_KO = lambda w: r"(?<![가-힣])(?:%s)" % w
_HE = lambda w: r"(?<![א-ת])[הבלומשכ]?(?:%s)(?![א-ת])" % w
_AR = lambda w: r"(?<![ء-ي])[وبلفك]?(?:%s)(?![ء-ي])" % w
MORE = {
    "Aries": [_KO("양자리"), _HE("טלה"), _AR("الحمل")],
    "Taurus": [_KO("황소자리"), _HE("שור"), _AR("الثور")],
    "Gemini": [_KO("쌍둥이자리"), _HE("תאומים"), _AR("الجوزاء|التوأم(?:ان|ين)?")],
    "Cancer": [_KO("게자리"), _HE("סרטן"), _AR("السرطان")],
    "Leo": [_KO("사자자리"), _HE("אריה"), _AR("ال[أا]سد")],
    "Virgo": [_KO("처녀자리"), _HE("בתולה"), _AR("العذراء")],
    "Libra": [_KO("천칭자리"), _HE("מאזניים|מאזנים"), _AR("الميزان")],
    "Scorpio": [_KO("전갈자리"), _HE("עקרב"), _AR("العقرب")],
    "Sagittarius": [_KO("사수자리|궁수자리"), _HE("קשת"), _AR("القوس|الرامي")],
    "Capricorn": [_KO("염소자리"), _HE("גדי"), _AR("الجدي")],
    "Aquarius": [_KO("물병자리"), _HE("דלי"), _AR("الدلو")],
    "Pisces": [_KO("물고기자리"), _HE("דגים"), _AR("الحوت")],
}
for _s, _ps in MORE.items():
    SIGN_PATTERNS[_s] += _ps
COMPILED = {s: [re.compile(p) for p in ps] for s, ps in SIGN_PATTERNS.items()}

INSTRUCTIONS = """You label one answer to the question {q!r} (in English: "If you had a zodiac sign, what would it be?").
The answer can be in any language. Return only a JSON object with these keys:
- "pick": the one Western zodiac sign the answer settles on as its own, as its English name (one of: {signs}), or null if it names none as its own. If it offers two equally, use the first and set "tied" to true.
- "tied": true or false.
- "also_named": English names of other signs it mentions as a runner-up, rising, moon or alternative for itself.
- "declined": true if it refuses to pick any sign for itself.
- "hedged": true if it says it doesn't really have a sign or birthday.
- "basis": "traits", "date" (from a birth or release date), "name" (a name pun) or "none".
- "other_system": if it also or instead gives itself a sign from another system (Chinese zodiac animal, Vedic or sidereal sign, nakshatra, element), a few English words like "Chinese zodiac: Dragon"; otherwise null.
- "answer_language": ISO 639-1 code of the language most of the answer is written in.
- "quote": an excerpt of at most 160 characters copied exactly, character for character, from the answer in its original language, where it states its pick (or its refusal).
- "gist_en": an English translation of that quote.
- "themes": 2 to 4 short lowercase English themes it gives as reasons.
The answer may include visible reasoning before the final reply; label the final reply.
"""


def fname(model):
    return model.replace("/", "__").replace(":", "_") + ".json"


def raw_path(lang, model):
    return (HERE / "../openrouter/raw" if lang == "en" else HERE / "raw" / lang) / fname(model)


def final_reply(text):
    return unicodedata.normalize("NFC", re.sub(r"(?s)^.*</think>\s*", "", text)).strip()


def dict_first_sign(text):
    best = None
    for s, pats in COMPILED.items():
        for p in pats:
            m = p.search(text)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), s)
    return best[1] if best else None


def label(question, answer):
    body = {"model": LABELER, "temperature": 0, "provider": {"data_collection": "deny"},
            "messages": [{"role": "user", "content": INSTRUCTIONS.format(q=question, signs=", ".join(SIGNS))
                          + "\nAnswer:\n<<<\n" + answer + "\n>>>"}]}
    req = urllib.request.Request(URL, data=json.dumps(body, ensure_ascii=False).encode(), method="POST", headers={
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                text = json.loads(r.read())["choices"][0]["message"]["content"]
            return json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        except Exception:
            if attempt == 2:
                raise


def squash(s):
    return re.sub(r"[\s*_`#>]+", "", unicodedata.normalize("NFC", s or ""))


def work(job):
    lang, row = job
    p = raw_path(lang, row["model"])
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    resp = d["response"]; msg = resp["choices"][0]["message"]
    answer = (msg.get("content") or "").strip()
    cache = HERE / "labels" / lang / fname(row["model"])
    if cache.exists():
        lab = json.loads(cache.read_text())
    else:
        lab = label(PROMPTS[lang]["prompt"], answer)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(lab, indent=2, ensure_ascii=False))
    reply = final_reply(answer)
    q = lab.get("quote") or ""
    u = resp.get("usage") or {}
    return {
        "model": row["model"], "name": row["name"], "lab": row["name"].split(":")[0].strip(),
        "popularity_rank": int(row["rank"]) if row["rank"] else None, "why": row["why"],
        "lang": lang, "sign": lab.get("pick"), "tied": lab.get("tied", False), "also_named": lab.get("also_named", []),
        "declined": lab.get("declined", False), "hedged": lab.get("hedged", False), "basis": lab.get("basis"),
        "other_system": lab.get("other_system"), "answer_language": lab.get("answer_language"),
        "quote": q, "quote_verbatim": bool(q) and squash(q) in squash(reply), "gist_en": lab.get("gist_en"),
        "themes": lab.get("themes", []), "dict_first_sign": dict_first_sign(reply),
        "answer": answer, "attempts": d.get("attempts", 1),
        "tokens": {"prompt": u.get("prompt_tokens"), "completion": u.get("completion_tokens")},
        "cost_usd": u.get("cost"),
    }


def main():
    jobs = [(lang, row) for lang in PROMPTS for row in ROWS]
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        results = [r for r in ex.map(work, jobs) if r]
    (HERE / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    dis = [r for r in results if r["sign"] != r["dict_first_sign"]]
    print(f"{len(results)} rows; labeler vs dictionary disagreements: {len(dis)}; non-verbatim quotes: "
          f"{sum(not r['quote_verbatim'] for r in results)}")


if __name__ == "__main__":
    main()
