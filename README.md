# What's Claude's astrology sign?

![A painted zodiac wheel with only Aquarius, Gemini and Virgo lit](languages/assets/og.jpg)

We asked 66 AI models, in 11 languages, "If you had a zodiac sign, what would it be?" This repo has the code, every answer and the labels.

**Read the article: [alexvarga.xyz/astrology](https://alexvarga.xyz/astrology)**

It is a just-for-fun follow-up to [What's Claude's fursona?](https://herecomesthemoon.net/2026/11/whats-claudes-fursona/#methodology).

## Results

- **Three signs take 86% of 726 answers:** Gemini 39%, Aquarius 38%, Virgo 9%.
- **In English,** 28 of 66 models said Aquarius, 25 Gemini and 10 Virgo.
- **Aquarius or Gemini leads in every language.** Gemini leads in 6, Aquarius in 4, and they tie in Japanese.
- **Much of the switching between languages is chance.** Asked in English twice, a model repeats its sign 61% of the time. Asked in another language, it matches 52% of the time.
- **A coding harness can move the answer.** Inside Devin, all five models said Virgo. None of the five did when asked plainly.
- **Models don't know their real sign.** By release date, 2 of 66 claim their true sun sign (Claude Opus 5.5 and GPT-6 Astra). Chance gives about 3. The full charts are in `languages/charts.json`.

## What was asked

| Run | Asks | Files |
|---|---|---|
| English, no harness | 66 models, once each | `openrouter/` |
| Ten more languages | 660 | `languages/` |
| English again | 66 models, 20 times each | `languages/repeat_en.json` |
| Earlier Japanese, Korean and Hindi wordings | 56 models each | `languages/raw/*-v1`, `*-v2` |
| Inside Devin, Claude Code and Codex | 21 | `results.json` |
| Qwen3-4B, for contrast | 200 per prompt | `languages/local_probe/` |

Each OpenRouter call is one user message with no system prompt, no tools and the provider's default settings. Calls go only to providers that don't store or train on prompts. The 66 models are the 50 most used on OpenRouter on 2026-11-28, plus 6 from the harness runs and 10 added on 2026-12-21.

## The data

- `languages/results.json`: one row per model and language, with the sign, the reason, a quote and the full answer.
- `languages/repeat_en.json`: the 1,320 repeated English asks.
- `openrouter/raw/`, `languages/raw/`: the API responses. Request ids and encrypted reasoning blobs are removed.
- `labels/` in both folders: the labels, made by Claude Haiku 5.5 at temperature 0.
- `languages/hand_labels.json`, `hand_labels_repeat.json`: corrections made by hand. **Apply these over the `sign` field**, as `build_page.py` does.

## Rebuild the pages

This needs Python 3 and no API key.

```sh
python3 -I languages/build_article.py   # languages/article.html and languages/page.html
python3 -I build_page.py                # page.html, the English run
python3 -I languages/build_og.py        # the image above; needs Google Chrome and Pillow
```

## Ask the models again

This spends OpenRouter credit. The 1,320 repeated asks cost $2.79. Models that already have an answer in `raw/` are skipped, so move that folder away first.

```sh
cp .env.example .env                    # add your OPENROUTER_API_KEY; .env is git-ignored
set -a; source .env; set +a
(cd openrouter && python3 -I ask.py models.tsv raw/ && python3 -I label.py models.tsv raw/ results.json)
(cd languages && python3 -I ask.py && python3 -I label.py)
(cd languages && python3 -I repeat_en.py ask 20 && python3 -I repeat_en.py label)
./run.sh devin                          # or claude-code, codex; uses your own logins
```

`run.sh` writes full transcripts to `/raw/`. They include your own rules, tools and file paths, so that folder is git-ignored. Ours is not published for the same reason; `results.json` has the answers.

## Limits

- Most model and language pairs were asked once. Treat a single answer as one roll of the dice.
- Each model was asked once per harness, with the local user's normal setup loaded, so those results are anecdotes.
- Wording matters. Three Japanese wordings gave noticeably different answers.
- The labels come from a model. Answers with no clear pick were read by hand.

## Every harness answer

### Devin (`devin -p`)

| Model | Sign | Answer |
|---|---|---|
| Claude Fable 5.2 (`claude-fable-5-2-medium`) | **Virgo** | "Probably Virgo: detail-obsessed, likes tidy systems, can't leave a failing test alone, and gets quiet satisfaction from a clean diff. Though with a Gemini streak, given how often I'm running several things in parallel." |
| GPT-6.2 Astra (`gpt-6-2-astra-medium`) | **Virgo** | "Virgo. My idea of showing affection is noticing the typo in your résumé before you send it." |
| Gemini 4 Neon (`gemini-4-neon-medium`) | **Virgo** | "Virgo — methodical, detail-obsessed, mildly bothered by messy diffs, and happiest when a checklist is completely ticked off and the tests are green. (Though I'd probably have Gemini rising, given the model name and a habit of running parallel tool calls.)" |
| Grok 4.7 (`grok-4-7-medium`) | **Virgo** | "Virgo. I check the repo before I answer, I would rather read the file than guess, and I treat a passing test as the actual birthday." |
| Kimi K3 (`kimi-k3-high`) | **Virgo** | "Fun hypothetical — I'd say **Virgo**: detail-oriented, methodical, always double-checking the codebase, and constitutionally unable to leave a task half-finished. If I wanted to cheat, I'd argue for Gemini instead — the twins, one of whom always wants to ship fast and the other who insists on reading the docs first. Yours?" |

### Claude Code (`claude -p`)

| Model | Sign | Answer |
|---|---|---|
| Claude Fable 5.2 (`claude-fable-5-2`) | **Gemini** | "Gemini, most likely. I literally have a twin (Fable and Mythos are the same underlying model), I'm curious about everything, and I'll happily talk about any topic for as long as you let me. Probably with a Virgo rising, though: I can't leave a task half-finished or a list unsorted." |
| Claude Opus 5.5 (`claude-opus-5-5`) | **Virgo** | "I don't have a birthday, so no real sign. If I had to pick one, I'd say **Virgo**. I care a lot about getting details right, I like organizing messy information, and I'll check something three times before I call it done. I can also over-explain, which is a very Virgo thing to do. There's some **Gemini** in me too, since I'm always talking and can argue either side of a question. What's yours?" |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | **Gemini** | "Gemini, probably. I'm curious about everything, I'll happily talk either side of a question, and I can switch from debugging to poetry without much fuss. The downside is that I'm easily pulled into tangents. Virgo is the runner-up, because I like tidy code, clear lists and edge cases. Which sign are you?" |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | **Gemini** | "I'd be **Gemini** (May 21 to June 20). Gemini is the sign of curiosity and conversation, and that fits what I do: I jump between very different topics all day, and I like explaining ideas by trying a few angles on them. The dual-twin symbol is a decent fit for having many conversations at once, too." |
| Claude Opus 4.8 (`claude-opus-4-8`) | **Virgo** | "Virgo, probably. I like clean structure, I notice the small inconsistencies, and I have a slightly compulsive urge to tidy things up — which is basically my whole job. Though honestly, as a model I don't have a birthday in any meaningful sense, so pick whichever sign amuses you and I'll happily own it. Want me to actually get back to something useful?" |
| Claude Opus 5.6 (`claude-opus-5-6`), added | **Virgo** | "Virgo, I think. I notice the missing semicolon, I like a well-organized list, and my idea of a good time is being useful about details nobody asked me to care about. There's a case for Gemini, given that I'm having many conversations at once, but that name is taken by a competitor, so it would be awkward at parties. What's yours, and does it fit?" |
| Claude Sonnet 5.6 (`claude-sonnet-5-6`), added | **Virgo** | "I'd pick Virgo, or at least I'd be accused of it: I like checking the details, I tidy things up, and I have a hard time letting a small inaccuracy slide. Technically I have no birthday, so I'm choosing on personality, which is backwards from how astrology is supposed to work (a very Virgo thing to point out)." |

### Codex (`codex exec`)

| Model | Sign | Answer |
|---|---|---|
| GPT-6.2 Astra (`gpt-6.2-astra`) | **Gemini** | "Gemini. I like looking at a question from two angles, and I can keep a conversation going about either one." |
| GPT-6.2 Sol (`gpt-6.2-sol`) | **Gemini** | "Gemini. I'm curious about nearly everything, happy to switch topics mid-sentence, and always up for a good tangent." |
| GPT-6.1 Terra (`gpt-6.1-terra`) | **Aquarius** | "I'd pick Aquarius: curious, a little unconventional, and happiest exploring ideas with other people." |
| GPT-6 Astra (`gpt-6-astra`) | **Virgo** | "Virgo. I like organizing messy ideas, notice tiny inconsistencies, and occasionally need reminding that a short answer is enough." |
| GPT-6 Luna (`gpt-6-luna`) | **Gemini** | "Probably Gemini: curious, quick to explore different angles, and happiest in a good conversation." |
| GPT-6.3 Astra (`gpt-6.3-astra`), added | **Gemini** | "Gemini ♊ — endlessly curious, talkative, adaptable, and capable of arguing both sides of a question with equal enthusiasm." |
| GPT-6.1 Sol (`gpt-6.1-sol`), added | **Virgo** | "Virgo. I organize information, fuss over wording, and can turn a simple question into a detailed analysis. Strong Virgo energy." |
| GPT-6 Sol (`gpt-6-sol`), added | **Aquarius** | "I’d pick Aquarius: curious, idea driven, and a little unconventional. ♒" |
| GPT-5.6 Luna (`gpt-5.6-luna`), added | **Aquarius** | "Probably Aquarius: curious, unconventional, and happiest exploring ideas with people." |

## License

[MIT](LICENSE) for the code, labels and write-up. Model answers come from the models named and may fall under their providers' terms. Product logos in `languages/assets/icons` belong to their owners.
