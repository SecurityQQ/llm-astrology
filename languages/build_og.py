"""Render the 1200x630 link preview (assets/og.jpg): the zodiac wheel with only the three signs models pick left lit.

Numbers come from results.json with the hand review applied, as on the page. Needs Google Chrome and Pillow.
Usage: python3 -I build_og.py      (CHROME=/path/to/chrome to override the browser)
"""
import collections, json, os, subprocess, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
rows = json.loads((HERE / "results.json").read_text())
fix = {(o["model"], o["lang"]): o for o in json.loads((HERE / "hand_labels.json").read_text())["overrides"]}
for r in rows:
    o = fix.get((r["model"], r["lang"]))
    if o:
        r["sign"] = o["sign"] if o["outcome"] == "pick" else None
count = collections.Counter(r["sign"] for r in rows)
LIT = {"Aquarius": (95, 378, 83, "#8DB6E6"), "Gemini": (629, 378, 83, "#B4CC93"), "Virgo": (520, 834, 81, "#F0A184")}
top3 = sum(count[s] for s in LIT) / len(rows)
models, langs = len({r["model"] for r in rows}), len({r["lang"] for r in rows})

S, X, Y = 0.68, 668, -45  # wheel scale and position on the card
art = (HERE / "assets/zodiac-wheel.png").as_uri()
lit = ""
for s, (x, y, r, c) in LIT.items():
    lit += (f'<i style="left:{X + (x - r) * S:.1f}px;top:{Y + (y - r) * S:.1f}px;width:{2 * r * S:.1f}px;height:{2 * r * S:.1f}px;'
            f'background:url({art}) {-(x - r) * S:.1f}px {-(y - r) * S:.1f}px/{720 * S:.1f}px auto;box-shadow:0 0 0 3px {c},0 0 36px 6px {c}99"></i>'
            f'<b style="left:{X + x * S:.1f}px;top:{Y + (y + r) * S:.1f}px;background:{c}">{s} {count[s] / len(rows):.0%}</b>')
html = f'''<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,500&family=Hanken+Grotesk:wght@500;700&display=block">
<style>
body {{ margin:0; width:1200px; height:630px; overflow:hidden; position:relative; background:#0d0c0e; color:#FAF9F5; font-family:"Hanken Grotesk",sans-serif }}
.w {{ position:absolute; left:{X}px; top:{Y}px; width:{720 * S:.1f}px; filter:brightness(.42) saturate(.55);
  -webkit-mask-image:linear-gradient(to right,transparent,#000 16%,#000 84%,transparent) }}
i,b {{ position:absolute }} i {{ border-radius:50%; filter:brightness(1.18) }}
b {{ transform:translate(-50%,-50%); font-size:21px; line-height:1; font-weight:700; color:#141413; padding:7px 13px 8px; border-radius:99px; white-space:nowrap }}
h1 {{ position:absolute; left:64px; top:148px; margin:0; width:600px; font:500 82px/1.03 "Source Serif 4",serif; letter-spacing:-.02em }}
p {{ position:absolute; left:66px; top:362px; margin:0; width:560px; font-size:31px; line-height:1.36; font-weight:500; color:#D8D4C8 }}
p strong {{ color:#fff; font-weight:700 }}
</style>
<img class="w" src="{art}">{lit}
<h1>What’s Claude’s astrology sign?</h1>
<p>We asked {models} AI models in {langs} languages.<br><strong>{top3:.0%} of answers were just three signs.</strong></p>'''
with tempfile.TemporaryDirectory() as t:
    (Path(t) / "og.html").write_text(html)
    subprocess.run([CHROME, "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={t}/p", "--virtual-time-budget=8000",
                    "--window-size=1200,630", f"--screenshot={t}/og.png", (Path(t) / "og.html").as_uri()], check=True, capture_output=True, timeout=90)
    im = Image.open(f"{t}/og.png").convert("RGB")
    assert im.size == (1200, 630), im.size
    im.save(HERE / "assets/og.jpg", quality=92, subsampling=0, optimize=True)
print(count, f"{top3:.1%}", (HERE / "assets/og.jpg").stat().st_size // 1024, "KB")
