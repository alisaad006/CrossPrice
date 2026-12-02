"""Build the data, train both networks from scratch, evaluate, save.

    python -m api.assistant.train            (from the project root; ~1-2 minutes on a laptop CPU)
Writes api/assistant/model.npz and api/assistant/model_report.json
"""
import json, os, random, time
import numpy as np
from .data import generate, INTENTS, TAGS, DOMAINS
from .model import Net, Assistant, sentence_features, token_features
from .eval_set import EVAL
from .eval_hard import DEV as HARD_DEV, TEST as HARD_TEST, DEV_BRANDS, TEST_BRANDS
from .eval_v2 import DEV_V2, TEST_V2
from .eval_laptops import DEV_LAPTOPS, TEST_LAPTOPS, check as check_laptop
from . import nlu

HERE = os.path.dirname(__file__)


def slot_f1(gold, pred):
    tp = fp = fn = 0
    for g, p in zip(gold, pred):
        gs = set(_spans(g)); ps = set(_spans(p))
        tp += len(gs & ps); fp += len(ps - gs); fn += len(gs - ps)
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    return 2 * prec * rec / max(prec + rec, 1e-9)


def _spans(tags):
    out, start, kind = [], None, None
    for i, t in enumerate(tags + ["O"]):
        if t == "O" or t.startswith("B-") or (t.startswith("I-") and t[2:] != kind):
            if kind is not None: out.append((start, i, kind))
            start, kind = (i, t[2:]) if t != "O" else (None, None)
    return out


def main(n=None, seed=7, members=None):
    # 26 Nov 2026: 64,000 questions (was 24,000) and 5 networks per ensemble (was 3)
    # 2 Dec 2026: 100,000 questions, 35% of them about laptops (so the phones keep about as many as before);
    # env vars let a quick run use less
    n = n or int(os.environ.get("ASSISTANT_TRAIN_N", 100000))
    members = members or int(os.environ.get("ASSISTANT_MEMBERS", 5))
    log = print
    t0 = time.time()
    data = generate(n, seed)
    random.Random(seed).shuffle(data)
    cut = int(len(data) * 0.9)
    train, test = data[:cut], data[cut:]
    log(f"questions: {len(train)} train / {len(test)} held-out")

    sf, sy = [sentence_features(d["tokens"]) for d in train], [INTENTS.index(d["intent"]) for d in train]
    tf, ty = [], []
    for d in train:
        for i, t in enumerate(d["tags"]):
            tf.append(token_features(d["tokens"], i)); ty.append(TAGS.index(t))
    intents, slots = [], []
    for k in range(members):                              # same data, different random start and order
        log(f"intent model {k + 1}/{members}:")
        intents.append(Net(INTENTS, seed=seed + 10 * k).fit(sf, sy, epochs=6, batch=64, seed=seed + 10 * k, log=log))
        log(f"slot model {k + 1}/{members}:")
        slots.append(Net(TAGS, emb=48, hidden=64, seed=seed + 10 * k + 1).fit(tf, ty, epochs=4, batch=256, seed=seed + 10 * k + 1, log=log))
    dy = [DOMAINS.index(d["domain"]) for d in train]
    domains = []
    for k in range(max(2, members - 2)):                  # an easy task: 3 networks are plenty
        log(f"domain model {k + 1}:")
        domains.append(Net(DOMAINS, emb=32, hidden=32, seed=seed + 10 * k + 2).fit(sf, dy, epochs=3, batch=64, seed=seed + 10 * k + 2, log=log))
    model = Assistant(intents, slots, domains)

    # held-out (generated, but never seen)
    pi = [model.predict(d["tokens"]) for d in test]
    acc = np.mean([p[0] == d["intent"] for p, d in zip(pi, test)])
    dom = np.mean([model.predict_domain(d["tokens"])[0] == d["domain"] for d in test if d["intent"] != "other"])
    f1 = slot_f1([d["tags"] for d in test], [p[2] for p in pi])
    # hand-written questions
    ok_int = ok_ent = 0; misses = []
    for q, want_intent, want in EVAL:
        r = nlu.parse(q, model)
        good_i = r["intent"] == want_intent
        good_e = all(r["entities"].get(k) == v for k, v in want.items())
        ok_int += good_i; ok_ent += good_e
        if not (good_i and good_e):
            misses.append({"q": q, "want": [want_intent, want], "got": [r["intent"], {k: v for k, v in r["entities"].items() if v}]})
    # harder hand-written set (eval_hard.py): DEV was used while improving the model, TEST never was
    hard = {}
    for name, items in (("dev", HARD_DEV), ("test", HARD_TEST), ("brands_dev", DEV_BRANDS), ("brands_test", TEST_BRANDS),
                        ("v2_dev", DEV_V2), ("v2_test", TEST_V2)):
        good = 0
        for q, want_intent, want in items:
            r = nlu.parse(q, model)
            ok = r["intent"] in (want_intent if isinstance(want_intent, tuple) else (want_intent,)) and \
                all(r["entities"].get(k) == v for k, v in want.items())
            good += ok
            if not ok and name in ("test", "brands_test", "v2_test"):
                misses.append({"q": q, "set": name, "want": [want_intent, want],
                               "got": [r["intent"], {k: v for k, v in r["entities"].items() if v}]})
        hard[name] = round(good / len(items), 4)
    for name, items in (("laptops_dev", DEV_LAPTOPS), ("laptops_test", TEST_LAPTOPS)):
        good = 0
        for q, want_intent, want in items:
            r = nlu.parse(q, model)
            ok = check_laptop(r, want_intent, want)
            good += ok
            if not ok and name == "laptops_test":
                misses.append({"q": q, "set": name, "want": [want_intent, want],
                               "got": [r["intent"], r["category"], {k: v for k, v in r["entities"].items() if v}]})
        hard[name] = round(good / len(items), 4)
    report = {"ensemble_members": members, "trained_on": len(train), "held_out": len(test), "held_out_intent_accuracy": round(float(acc), 4),
              "held_out_slot_f1": round(float(f1), 4), "hand_written_questions": len(EVAL),
              "hand_written_intent_accuracy": round(ok_int / len(EVAL), 4),
              "hand_written_entities_correct": round(ok_ent / len(EVAL), 4),
              "hard_questions": len(HARD_DEV) + len(HARD_TEST), "hard_dev_correct": hard["dev"], "hard_test_correct": hard["test"],
              "brand_questions": len(DEV_BRANDS) + len(TEST_BRANDS), "brands_dev_correct": hard["brands_dev"],
              "brands_test_correct": hard["brands_test"],
              "v2_questions": len(DEV_V2) + len(TEST_V2), "v2_dev_correct": hard["v2_dev"], "v2_test_correct": hard["v2_test"],
              "held_out_domain_accuracy": round(float(dom), 4),
              "laptop_questions": len(DEV_LAPTOPS) + len(TEST_LAPTOPS), "laptops_dev_correct": hard["laptops_dev"],
              "laptops_test_correct": hard["laptops_test"],
              "seconds": round(time.time() - t0, 1),
              "misses": misses}
    model.save(os.path.join(HERE, "model.npz"), {k: v for k, v in report.items() if k != "misses"})
    json.dump(report, open(os.path.join(HERE, "model_report.json"), "w"), ensure_ascii=False, indent=2)
    log(json.dumps({k: v for k, v in report.items() if k != "misses"}, indent=2))
    for m in misses: log("  miss:", json.dumps(m, ensure_ascii=False))
    return report


if __name__ == "__main__":
    main()
