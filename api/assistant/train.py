"""Build the data, train both networks from scratch, evaluate, save.

    python -m api.assistant.train            (from the project root; ~1-2 minutes on a laptop CPU)
Writes api/assistant/model.npz and api/assistant/model_report.json
"""
import json, os, random, time
import numpy as np
from .data import generate, INTENTS, TAGS
from .model import Net, Assistant, sentence_features, token_features
from .eval_set import EVAL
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


def main(n=24000, seed=7):
    log = print
    t0 = time.time()
    data = generate(n, seed)
    random.Random(seed).shuffle(data)
    cut = int(len(data) * 0.9)
    train, test = data[:cut], data[cut:]
    log(f"questions: {len(train)} train / {len(test)} held-out")

    log("intent model:")
    intent = Net(INTENTS, seed=seed).fit([sentence_features(d["tokens"]) for d in train],
                                         [INTENTS.index(d["intent"]) for d in train], epochs=6, batch=64, log=log)
    log("slot model:")
    tf, ty = [], []
    for d in train:
        for i, t in enumerate(d["tags"]):
            tf.append(token_features(d["tokens"], i)); ty.append(TAGS.index(t))
    slot = Net(TAGS, emb=48, hidden=64, seed=seed + 1).fit(tf, ty, epochs=4, batch=256, log=log)
    model = Assistant(intent, slot)

    # held-out (generated, but never seen)
    pi = [model.predict(d["tokens"]) for d in test]
    acc = np.mean([p[0] == d["intent"] for p, d in zip(pi, test)])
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
    report = {"trained_on": len(train), "held_out": len(test), "held_out_intent_accuracy": round(float(acc), 4),
              "held_out_slot_f1": round(float(f1), 4), "hand_written_questions": len(EVAL),
              "hand_written_intent_accuracy": round(ok_int / len(EVAL), 4),
              "hand_written_entities_correct": round(ok_ent / len(EVAL), 4), "seconds": round(time.time() - t0, 1),
              "misses": misses}
    model.save(os.path.join(HERE, "model.npz"), {k: v for k, v in report.items() if k != "misses"})
    json.dump(report, open(os.path.join(HERE, "model_report.json"), "w"), ensure_ascii=False, indent=2)
    log(json.dumps({k: v for k, v in report.items() if k != "misses"}, indent=2))
    for m in misses: log("  miss:", json.dumps(m, ensure_ascii=False))
    return report


if __name__ == "__main__":
    main()
