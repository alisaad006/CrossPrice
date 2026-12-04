# CrossPrice assistant (Ask page · `/api/ask`)

A small language model **trained from scratch** on this project (NumPy only, no ML library, no outside AI service).
It understands price questions in Egyptian Arabic, English and Franco-Arabic, and answers **only from the Gold
serving tables**, so every price it says is a real price from today.

## What it understands

| Intent | Example | Answer from |
| --- | --- | --- |
| `cheapest` | أرخص آيفون 15 برو · cheapest iPhone 16 Pro 256GB | `v_latest_prices` |
| `price` | آيفون 16 بكام؟ · how much is the iPhone 17e | `v_latest_prices` |
| `compare` | أمازون ولا نون لآيفون 17 برو ماكس؟ | `v_latest_prices` |
| `history` | سعر آيفون 15 نزل ولا طلع؟ · price history iPhone 16 | `v_price_history` |
| `deals` | إيه أحسن العروض النهارده؟ | `v_price_comparison` |
| `browse` | معايا 40 ألف أجيب إيه؟ · iphones under 30k | `v_latest_prices` |
| `other` | ازيك · hello · questions outside prices | a short help message |

From the same sentence it also pulls out the **phone** (model), **storage**, **condition**, **store** and **budget**.
Follow-ups work: after “أرخص آيفون 17 برو ماكس”, asking “وتاريخ سعره؟” uses the same phone.

## How it works

```
question ─► normalise (Arabic letters, ١٢٣ → 123, iphone17 → iphone 17, 15promax → 15 pro max, للايفون → ايفون) ─► words
words ─► 3 Intent networks (averaged) ─► cheapest / price / compare / history / deals / browse / other
words ─► 3 Slot networks (averaged)  ─► a tag per word: B-MODEL I-MODEL B-STORAGE I-STORAGE B-COND B-STORE B-PRICE …
tags  ─► small readers ─► model="iPhone 17 Pro Max", storage_gb=256, condition="new", max_price=40000
intent + values ─► answer.py ─► SQL tables via the API repository ─► text + offer cards
```

**The networks** (`api/assistant/model.py`): hashed features (words, word pairs, character 2–4-grams, neighbouring
words, number shapes) → embedding bag (average, 48 dims) → hidden layer (64, ReLU) → softmax.
Character n-grams make it tolerant to spelling: “iphon”, “ايفن” and “آيفون” share most features.
Training is written by hand: forward pass, backpropagation (checked against numerical gradients in the tests),
Adam optimiser, mini-batches, feature dropout.

**Ensemble:** five intent networks and five slot networks (three before v3.7.0) are trained on the same data from different random
starts, and their probabilities are averaged. One network alone scores 98.9–100 % on the hard test set depending
on the seed; the average is 100 % and no longer depends on that luck.

**The data** (`api/assistant/data.py`): 64,000 labelled questions (24,000 before v3.7.0) generated from templates in three languages,
with every phone in the catalogue, storage sizes, conditions, stores, budgets, polite words and random typos.
Several ways to ask each thing (Egyptian, English, Franco), the condition before or after the phone, stores with or
without "on/في", and a large mix of chit-chat for "other" (some of it with words like كام and النهارده).

## Results (`api/assistant/model_report.json`)

| | |
| --- | --- |
| Held-out generated questions (2,400) | intent accuracy 99.96 % · slot F1 99.97 % |
| Hand-written questions, first set (60, `eval_set.py`) | intent 100 % · entities 100 % |
| **Hard hand-written questions, test half (88, `eval_hard.py`)** | **100 %** intent and entities (was 88.6 % before v3.3.0) |
| Hard hand-written questions, dev half (88) | 100 % (used while improving, so not an honest score) |
| **Other brands, test half (25, `eval_hard.py`)** | **100 %** |
| **Third set, test half (88, `eval_v2.py`), incl. 25 phones never seen in training** | **97.7 %** (was 86.4 %) · new phones 25 / 25 |
| Third set, dev half (89) | 100 % (was 91.0 %; used while improving) |
| Training time | ~8 min on one CPU core (5 + 5 networks, 57,600 questions); runs while `docker compose build api` |

**How the accuracy was raised (v3.3.0).** The first 60 questions said 100 %, so a harder set of 176 was written to
look like what people really type: slang, typos, glued words (“15promax”, “للايفون”), Arabic digits, chit-chat.
It was split in two before any change: misses in the **dev** half were read and fixed in general ways (normaliser,
more templates, more chit-chat, ensemble); the **test** half was only measured at the end. Test: 88.6 % → 100 %.

The sets are still small and written by us; real users will find phrasings they miss. When that happens, add the
phrasing to a template in `data.py` (or as a test question in `eval_hard.py`) and retrain.

## Other brands (v3.4.0)

“ارخص سامسونج a56”, “redmi note 14 pro+ price”, “هواوي نوفا 13i بكام”, “cheapest xiaomi”, “موبايلات اوبو تحت 15 الف”.

- The generator writes questions about ~70 Android phones as well as iPhones, in English, Arabic spelling
  (“ريدمي نوت 14 برو بلس”) and Franco, with or without the brand word (“a56”, “reno 14”), plus brand-only questions.
- The words the slot network marks as the phone are turned into a name with **the same rules Silver uses on store
  titles** (`transform/cleaning.py`, copied into the API image), so “جالاكسي s25 الترا” becomes `Galaxy S25 Ultra`,
  exactly the name in the warehouse.
- `answer.py` then points that name at today's catalogue: the same name, or the family that starts with it
  (“Redmi Note 14” → Note 14, Note 14 Pro, Note 14 Pro+). A brand word alone (“سامسونج”) filters by brand.
- Test: 50 more hand-written questions about the new brands, split dev 25 / test 25 the same way: 100 % / 100 %.

## Run / retrain

```powershell
python -m api.assistant.train          # from the project root; writes api/assistant/model.npz + model_report.json
docker compose up -d --build api       # the Docker build trains the model itself (fixed seed)
```

`model.npz` is not in git (it is rebuilt from the code). Tests: `tests/test_assistant.py`.

## Limits

- Nine brands: Apple, Samsung, Xiaomi (Redmi, Poco), Oppo, Huawei, Honor, Realme, Vivo, Infinix. Others (Pixel,
  Nokia, Tecno ...) get a polite “we don't cover that brand yet”.
- One phone per question (“15 or 16?” answers about one of them).
- It does not chat about other topics; it is a price assistant.


## Bigger training (v3.7.0, 26 Nov 2026)

The first two sets had both reached 100 %, so they could no longer show whether a change helped. A third set of 177
questions (`eval_v2.py`) was written first, before any change, and split the same way (dev to improve, test only
measured). It found two real gaps:

- **Phone names.** The generator only knew ~80 Android phones, but the site sold 184 models on 25 Nov: 125 of them
  (68 %) had never appeared in training. Training now uses the real catalogue (`catalog.py`) plus names generated in
  each brand's pattern (`SYNTH` in `data.py`: "Galaxy A58", "Redmi Note 18 Pro", "Honor X9e Plus"...), so the model
  learns how a name is built instead of a list. **25 real phones are kept out of training on purpose**
  (`HELD_OUT_MODELS`) and appear only in the test half: all 25 are read correctly.
- **Phrasing.** Model letters said in Arabic ("جالكسي اس 26 بلس", "بوكو اف 8 برو"), Android budgets from 3,000 and
  "15k" / "7 alaf", price ranges ("من 10 لحد 20 الف" sets min and max), "مستعمله" / "متجدده", brand deals
  ("فيه خصومات علي سامسونج"), and questions about the site itself ("what is crossprice", "بتوصلوا البيت").

| | before | after |
| --- | --- | --- |
| Third set, test half (88) | 86.4 % | **97.7 %** |
| Third set, dev half (89) | 91.0 % | 100 % |
| Every older set | 100 % | 100 % |

96,000 questions scored the same as 64,000 and took 50 % longer, so 64,000 is the default
(`ASSISTANT_TRAIN_N` and `ASSISTANT_MEMBERS` change it for a quick run).
The two test misses were left as they are, so the test half stays honest: "ف اي" for FE, and "زيرو" in
"انفينكس زيرو 40" read as the condition "new".

## Laptops (v3.18.0, 2 Dec 2026)

The assistant answers about laptops too, from Gold namespace `gold_laptops` (`/api/ask` picks the repository by the
question's category; the WhatsApp bot reads `snapshot.json["laptops"]`).

- **Three new slot tags** the slot networks learn: `CPU` ("i7 13620h", "كور الترا 7", "رايزن 7", "m4 pro"), `GPU`
  ("rtx 4060", "كارت شاشه 3050") and `RAM` ("16gb ram", "رامات 16"). `MODEL` is the brand + family here
  ("لينوفو ليجن", "ماك بوك اير", "hp victus").
- **A new network, the domain classifier** (3 networks in the ensemble): phones or laptops? A laptop word decides
  at once (`laptops.is_laptop_question`: لابتوب, macbook, rtx, ryzen, core i7, a laptop family ...); a phone word
  (موبايل, ايفون, galaxy ...) too; otherwise the domain networks. A follow-up without product words of its own stays
  in the category of the previous answer (`?category=laptops`).
- **Training data**: `data_laptops.py` builds laptop questions in Arabic, English and Franco from the patterns of the
  real catalog (577 laptops on 1-2 Dec 2026): 42 families, 15 brands, Intel / Core Ultra / Ryzen / Apple M chips,
  RTX / GTX cards, memory, SSD, uses (gaming, design, study). 35% of the 100,000 training questions are laptops,
  so the phones keep about as many questions as before.
- **Answers** (`answer_laptops.py`): cheapest (new first, a cheaper refurbished one mentioned), price (up to 5
  configurations), Amazon vs Noon (laptops on both stores first), price history, deals, browse by budget / use.
  A gaming question keeps laptops with an RTX/GTX card or a gaming family. If nothing matches exactly, storage,
  memory, the graphics number, the processor number, condition and store are relaxed in that order, and the answer
  says what was relaxed. `laptops.offer_specs()` reads family / processor / graphics / memory out of the Gold name.
- **Hand-written test** `eval_laptops.py`: 35 dev + 38 test questions (with phone questions that must stay phones).

| | before (phones only) | v3.18.0 |
|---|---|---|
| held-out intent accuracy | 0.9991 | 0.9996 |
| held-out slot F1 | 0.9988 | 0.9987 |
| domain accuracy (held-out) | – | 0.9995 |
| laptop questions dev / test | – | 1.00 / 1.00 |
| phone hard / brand sets | 1.00 / 1.00 | 1.00 / 1.00 |
| phone v2 dev / test | 1.00 / 0.977 | 1.00 / 0.977 |

Training takes about 15 minutes on a laptop CPU (`docker compose up -d --build api` trains it in the image).

## Questions outside phones and laptops (v3.19.0, 4 Dec 2026)

Found by the full project test on 3 Dec. `nlu.parse` now sets `parsed["special"]` before the answer is built:

| question | before | now |
|---|---|---|
| "شكرا", "thanks" | the greeting again | "You're welcome! …" |
| "ارخص تابلت", "سماعة ايربودز", "ساعة سمارت" | a phone | "We don't compare tablets / headphones / watches yet …" |
| "asdkjh qwe zzz" (no word the model was trained on) | 241 phones | "I didn't understand that …" with examples |
| "ارخص ايفون 99" (a model that does not exist) | iPhone 13 | "I couldn't find «ايفون 99» …" |
| "macbook pro m9" | MacBook Pro, no note | MacBook Pro, says there is no m9 processor |
| "ارخص لابتوب ب 500 جنيه" | under 500,000 | under 500 (a number under 1,000 followed by جنيه is pounds) |
| "ايفون 16" | iPhone 16 or Realme 16 (set order) | iPhone 16: the brand decides, and the pick is sorted |
| same price on both stores | "you save EGP 0" | "has the same price" |
| "افضل لابتوب" | the cheapest, silently | the cheapest, with "sorted by price, not by quality" |

Also: every phone answer carries `"category": "mobiles"`; `?category=` is not case-sensitive; `/api/ask` allows
`ASK_PER_MINUTE` (default 30) questions per client per minute and answers 429 after that. Tests:
`tests/test_fixes_v319.py`. The eval sets are unchanged (laptops 1.00/1.00, phones as in v3.18.0).
