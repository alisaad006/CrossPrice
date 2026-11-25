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

**Ensemble:** three intent networks and three slot networks are trained on the same data from different random
starts, and their probabilities are averaged. One network alone scores 98.9–100 % on the hard test set depending
on the seed; the average of three is 100 % and no longer depends on that luck.

**The data** (`api/assistant/data.py`): ~24,000 labelled questions generated from templates in three languages,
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
| Training time | ~95 s on a laptop CPU (3 + 3 networks) |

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
