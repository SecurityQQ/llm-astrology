"""Swap in a new wording for some languages, archiving the current one. Makes no API calls.

For each language in new_wordings.json (or the codes given on the command line):
  raw/<lang>/ and labels/<lang>/  ->  raw/<lang>-vN/ and labels/<lang>-vN/
  hand_labels.json rows for <lang> -> lang "<lang>-vN"
  prompts.json[<lang>]            -> prompts_archived.json["<lang>-vN"]; new prompt goes in
N is the next free version number. Afterwards run ask.py and label.py, which then ask
and label only the emptied languages (one ask per model, as before).
Usage: python3 -I redo_wording.py [lang ...]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW = json.loads((HERE / "new_wordings.json").read_text())
langs = sys.argv[1:] or list(NEW)
prompts = json.loads((HERE / "prompts.json").read_text())
archived = json.loads((HERE / "prompts_archived.json").read_text())
hand = json.loads((HERE / "hand_labels.json").read_text())

for lang in langs:
    n = 1
    while f"{lang}-v{n}" in archived or (HERE / "raw" / f"{lang}-v{n}").exists():
        n += 1
    tag = f"{lang}-v{n}"
    for d in ("raw", "labels"):
        src = HERE / d / lang
        if src.exists():
            src.rename(HERE / d / tag)
    moved = 0
    for o in hand["overrides"]:
        if o["lang"] == lang:
            o["lang"] = tag
            moved += 1
    archived[tag] = {**prompts[lang], "replaced_by": NEW[lang]["prompt"], "why_replaced": NEW[lang]["why"]}
    prompts[lang] = {**prompts[lang], "prompt": NEW[lang]["prompt"], "source": "Claude, approved by the user: " + NEW[lang]["why"]}
    print(f"{lang}: archived as {tag} ({moved} hand labels moved); new prompt: {NEW[lang]['prompt']}")

(HERE / "prompts.json").write_text(json.dumps(prompts, indent=2, ensure_ascii=False) + "\n")
(HERE / "prompts_archived.json").write_text(json.dumps(archived, indent=2, ensure_ascii=False) + "\n")
(HERE / "hand_labels.json").write_text(json.dumps(hand, indent=2, ensure_ascii=False) + "\n")
