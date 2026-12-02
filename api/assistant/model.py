"""The neural networks, written from scratch with NumPy (no ML library).

Both networks have the same shape (like fastText, plus one hidden layer):

    hashed features ──► embedding bag (average) ──► hidden layer (ReLU) ──► softmax over labels

  IntentModel : features of the whole question  → one of 7 intents
  SlotModel   : features of one word + its neighbours → its BIO tag (B-MODEL, I-STORAGE, …)

Features are hashed into a fixed table (the "hashing trick"), so unseen words still get
character n-gram features: "iphoon" shares most n-grams with "iphone".
Training: mini-batch gradient descent with Adam; gradients are computed by hand (backprop).
"""
import json, zlib
import numpy as np

DIM = 1 << 15          # hash buckets


def h(s: str) -> int:
    return zlib.crc32(s.encode("utf-8")) & (DIM - 1)


def _shape(t: str) -> str:
    if t.isdigit():
        return f"num{min(len(t), 6)}"
    if any("؀" <= c <= "ۿ" for c in t):
        return "ar"
    if any(c.isdigit() for c in t):
        return "mix"
    return "lat"


def _ngrams(t: str, prefix: str, lo=2, hi=4):
    w = f"<{t}>"
    return [f"{prefix}{w[i:i + n]}" for n in range(lo, hi + 1) for i in range(len(w) - n + 1)]


def sentence_features(tokens):
    f = ["bias"]
    for i, t in enumerate(tokens):
        f.append("w:" + t)
        f.append("s:" + _shape(t))
        f += _ngrams(t, "c:", 3, 4)
        if i + 1 < len(tokens):
            f.append(f"b:{t}_{tokens[i + 1]}")
    return [h(x) for x in f]


def token_features(tokens, i):
    t = tokens[i]
    get = lambda k: tokens[k] if 0 <= k < len(tokens) else ("<s>" if k < 0 else "</s>")
    f = ["bias", "w0:" + t, "s0:" + _shape(t), "w-1:" + get(i - 1), "w+1:" + get(i + 1), "w-2:" + get(i - 2), "w+2:" + get(i + 2),
         "s-1:" + _shape(get(i - 1)), "s+1:" + _shape(get(i + 1)), f"p:{get(i - 1)}_{t}", f"n:{t}_{get(i + 1)}",
         "s-1s0:" + _shape(get(i - 1)) + _shape(t), "s0s+1:" + _shape(t) + _shape(get(i + 1))]
    f += _ngrams(t, "c0:", 2, 4)
    f += _ngrams(get(i - 1), "c-1:", 3, 3) + _ngrams(get(i + 1), "c+1:", 3, 3)
    return [h(x) for x in f]


class Net:
    """embedding bag → ReLU hidden layer → softmax."""

    def __init__(self, labels, emb=48, hidden=64, seed=0):
        rng = np.random.default_rng(seed)
        self.labels = list(labels)
        k = len(labels)
        self.p = {"E": (rng.standard_normal((DIM, emb)) * 0.05).astype(np.float32),
                  "W1": (rng.standard_normal((emb, hidden)) * np.sqrt(2 / emb)).astype(np.float32),
                  "b1": np.zeros(hidden, np.float32),
                  "W2": (rng.standard_normal((hidden, k)) * np.sqrt(1 / hidden)).astype(np.float32),
                  "b2": np.zeros(k, np.float32)}

    # ---------------------------------------------------------------- forward
    def _bag(self, feats):
        ids = np.concatenate([np.asarray(f, np.int64) for f in feats])
        counts = np.array([len(f) for f in feats], np.float32)
        offsets = np.concatenate([[0], np.cumsum(counts[:-1])]).astype(np.int64)
        x = np.add.reduceat(self.p["E"][ids], offsets, axis=0) / counts[:, None]
        return x, ids, counts

    def forward(self, feats):
        x, ids, counts = self._bag(feats)
        z1 = x @ self.p["W1"] + self.p["b1"]
        a1 = np.maximum(z1, 0)
        z2 = a1 @ self.p["W2"] + self.p["b2"]
        z2 -= z2.max(1, keepdims=True)
        prob = np.exp(z2); prob /= prob.sum(1, keepdims=True)
        return prob, (x, ids, counts, z1, a1)

    def predict(self, feats):
        prob, _ = self.forward(feats)
        return prob

    # ---------------------------------------------------------------- training
    def fit(self, feats, y, epochs=8, batch=64, lr=0.01, l2=1e-6, drop=0.15, seed=0, log=None):
        rng = np.random.default_rng(seed)
        y = np.asarray(y)
        m = {k: np.zeros_like(v) for k, v in self.p.items()}
        v_ = {k: np.zeros_like(v) for k, v in self.p.items()}
        b1, b2, eps, step = 0.9, 0.999, 1e-8, 0
        n = len(feats)
        for ep in range(epochs):
            order = rng.permutation(n); total = 0.0
            for s in range(0, n, batch):
                idx = order[s:s + batch]
                fb = []
                for i in idx:                                   # feature dropout = robustness to missing words
                    f = feats[i]
                    keep = [x for x in f if rng.random() > drop] or f[:1]
                    fb.append(keep)
                prob, (x, ids, counts, z1, a1) = self.forward(fb)
                yb = y[idx]; B = len(idx)
                total += -np.log(prob[np.arange(B), yb] + 1e-9).sum()
                # backprop
                d2 = prob.copy(); d2[np.arange(B), yb] -= 1; d2 /= B
                g = {"W2": a1.T @ d2, "b2": d2.sum(0)}
                da1 = d2 @ self.p["W2"].T
                dz1 = da1 * (z1 > 0)
                g["W1"] = x.T @ dz1; g["b1"] = dz1.sum(0)
                dx = (dz1 @ self.p["W1"].T) / counts[:, None]
                rows = np.repeat(dx, counts.astype(np.int64), axis=0)
                uniq, inv = np.unique(ids, return_inverse=True)
                gE = np.zeros((len(uniq), dx.shape[1]), np.float32); np.add.at(gE, inv, rows)
                step += 1
                for k in ("W1", "b1", "W2", "b2"):
                    gk = g[k] + l2 * self.p[k]
                    m[k] = b1 * m[k] + (1 - b1) * gk; v_[k] = b2 * v_[k] + (1 - b2) * gk * gk
                    mh = m[k] / (1 - b1 ** step); vh = v_[k] / (1 - b2 ** step)
                    self.p[k] -= (lr * mh / (np.sqrt(vh) + eps)).astype(np.float32)
                # sparse (lazy) Adam for the embedding table: only rows that were used
                mE, vE = m["E"][uniq], v_["E"][uniq]
                mE = b1 * mE + (1 - b1) * gE; vE = b2 * vE + (1 - b2) * gE * gE
                m["E"][uniq], v_["E"][uniq] = mE, vE
                self.p["E"][uniq] -= (lr * (mE / (1 - b1 ** step)) / (np.sqrt(vE / (1 - b2 ** step)) + eps)).astype(np.float32)
            if log:
                log(f"  epoch {ep + 1}/{epochs}  loss {total / n:.4f}")
        return self

    # ---------------------------------------------------------------- save / load
    def state(self, prefix):
        return {f"{prefix}.{k}": (v.astype(np.float16) if k == "E" else v) for k, v in self.p.items()}

    @classmethod
    def from_state(cls, arrays, prefix, labels):
        net = cls.__new__(cls)
        net.labels = list(labels)
        net.p = {k: arrays[f"{prefix}.{k}"].astype(np.float32) for k in ("E", "W1", "b1", "W2", "b2")}
        return net


class Assistant:
    """Intent model(s) + slot model(s). With several of each (an ensemble trained from different random starts),
    their probabilities are averaged: the answer no longer depends on the luck of one training run."""

    def __init__(self, intent, slot, domain=None):
        self.intents = intent if isinstance(intent, list) else [intent]
        self.slots = slot if isinstance(slot, list) else [slot]
        self.intent, self.slot = self.intents[0], self.slots[0]        # labels live here
        # domain networks (2 Dec 2026): is the question about phones or laptops? (None in older model files)
        self.domains = domain if isinstance(domain, list) else ([domain] if domain is not None else [])

    def predict_domain(self, tokens):
        """-> ("mobiles" | "laptops", probability), or (None, 0.0) for a model file without domain networks."""
        if not self.domains or not tokens:
            return None, 0.0
        p = np.mean([m.predict([sentence_features(tokens)])[0] for m in self.domains], axis=0)
        k = int(p.argmax())
        return self.domains[0].labels[k], float(p[k])

    def predict(self, tokens):
        if not tokens:
            return "other", 1.0, []
        sf = [sentence_features(tokens)]
        pi = np.mean([m.predict(sf)[0] for m in self.intents], axis=0)
        k = int(pi.argmax())
        tf = [token_features(tokens, i) for i in range(len(tokens))]
        ps = np.mean([m.predict(tf) for m in self.slots], axis=0)
        tags = [self.slot.labels[int(j)] for j in ps.argmax(1)]
        for i, t in enumerate(tags):                      # I- without a B- before it → B-
            if t.startswith("I-") and (i == 0 or tags[i - 1][2:] != t[2:]):
                tags[i] = "B-" + t[2:]
        return self.intent.labels[k], float(pi[k]), tags

    def save(self, path, meta):
        arrays = {}
        for i, m in enumerate(self.intents): arrays.update(m.state(f"intent{i}"))
        for i, m in enumerate(self.slots): arrays.update(m.state(f"slot{i}"))
        for i, m in enumerate(self.domains): arrays.update(m.state(f"domain{i}"))
        meta = dict(meta, intent_labels=self.intent.labels, slot_labels=self.slot.labels, dim=DIM,
                    members=[len(self.intents), len(self.slots)], domain_members=len(self.domains),
                    domain_labels=self.domains[0].labels if self.domains else [])
        np.savez_compressed(path, meta=np.frombuffer(json.dumps(meta).encode(), np.uint8), **arrays)

    @classmethod
    def load(cls, path):
        a = np.load(path)
        meta = json.loads(bytes(a["meta"]).decode())
        assert meta["dim"] == DIM, "model was trained with another hash size"
        if "members" not in meta:                         # a model file from before the ensemble
            return cls(Net.from_state(a, "intent", meta["intent_labels"]), Net.from_state(a, "slot", meta["slot_labels"])), meta
        ni, ns = meta["members"]
        nd = meta.get("domain_members", 0)
        return cls([Net.from_state(a, f"intent{i}", meta["intent_labels"]) for i in range(ni)],
                   [Net.from_state(a, f"slot{i}", meta["slot_labels"]) for i in range(ns)],
                   [Net.from_state(a, f"domain{i}", meta["domain_labels"]) for i in range(nd)]), meta
