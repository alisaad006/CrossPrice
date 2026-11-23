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
question ─► normalise (Arabic letters, ١٢٣ → 123, iphone17 → iphone 17) ─► words
words ─► Intent network ─► cheapest / price / compare / history / deals / browse / other
words ─► Slot network  ─► a tag per word: B-MODEL I-MODEL B-STORAGE I-STORAGE B-COND B-STORE B-PRICE …
tags  ─► small readers ─► model="iPhone 17 Pro Max", storage_gb=256, condition="new", max_price=40000
intent + values ─► answer.py ─► SQL tables via the API repository ─► text + offer cards
```

**The networks** (`api/assistant/model.py`): hashed features (words, word pairs, character 2–4-grams, neighbouring
words, number shapes) → embedding bag (average, 48 dims) → hidden layer (64, ReLU) → softmax.
Character n-grams make it tolerant to spelling: “iphon”, “ايفن” and “آيفون” share most features.
Training is written by hand: forward pass, backpropagation (checked against numerical gradients in the tests),
Adam optimiser, mini-batches, feature dropout.

**The data** (`api/assistant/data.py`): ~24,000 labelled questions generated from templates in three languages,
with every phone in the catalogue, storage sizes, conditions, stores, budgets, polite words and random typos.

## Results (`api/assistant/model_report.json`)

| | |
| --- | --- |
| Held-out generated questions (2,400) | intent accuracy 99.8 % · slot F1 99.9 % |
| Hand-written questions not made by the generator (60) | intent 100 % · entities 100 % |
| Training time | ~35 s on a laptop CPU |

The hand-written set is small; real users will find phrasings it misses. When that happens, add the phrasing to a
template in `data.py` (or to `eval_set.py` as a test) and retrain.

## Run / retrain

```powershell
python -m api.assistant.train          # from the project root; writes api/assistant/model.npz + model_report.json
docker compose up -d --build api       # the Docker build trains the model itself (fixed seed)
```

`model.npz` is not in git (it is rebuilt from the code). Tests: `tests/test_assistant.py`.

## Limits

- iPhones only (other brands get a polite “iPhones only for now”).
- One phone per question (“15 or 16?” answers about one of them).
- It does not chat about other topics; it is a price assistant.
