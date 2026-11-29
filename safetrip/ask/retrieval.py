"""Hybrid retrieval over the knowledge base: BM25 (folded + stemmed tokens) and dense
multilingual embeddings (EmbeddingGemma-300M, GGUF via llama.cpp), fused with Reciprocal Rank Fusion.
The dense index is pre-computed at build time (data/index/kb_embeddings.npy) so that runtime only
embeds the question."""
from __future__ import annotations

import json
import re
import math
import os
from collections import Counter
from pathlib import Path

from .text import _SUFFIXES, char_ngrams, fold, levenshtein, skeleton, stem, tokens

ROOT = Path(__file__).resolve().parents[2]
MODELS = Path(os.environ.get("SAFETRIP_MODELS", ROOT / "models"))
INDEX_DIR = ROOT / "data" / "index"
EMB_MODEL = "embeddinggemma-300m-q8_0.gguf"


class BM25:
    def __init__(self, docs: list[list[str]], k1=1.4, b=0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.N = len(docs)
        self.avg = sum(len(d) for d in docs) / max(self.N, 1)
        df = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in docs]

    def scores(self, q: list[str]) -> list[float]:
        out = []
        for i, tf in enumerate(self.tf):
            L = len(self.docs[i])
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * L / self.avg))
            out.append(s)
        return out


def analyze(text: str) -> list[str]:
    return [stem(t) for t in tokens(text)]


class Embedder:
    """EmbeddingGemma through llama-cpp-python. Optional: absent model -> BM25 only."""

    _inst = None

    def __init__(self, path: Path):
        from llama_cpp import Llama  # noqa: WPS433
        self.llm = Llama(model_path=str(path), embedding=True, n_ctx=512, n_threads=int(os.environ.get("SAFETRIP_THREADS", "4")),
                         verbose=False, pooling_type=1)

    @classmethod
    def get(cls):
        if cls._inst is None:
            p = MODELS / EMB_MODEL
            if os.environ.get("SAFETRIP_NO_EMB") or not p.exists():
                cls._inst = False
            else:
                try:
                    cls._inst = cls(p)
                except Exception:  # pragma: no cover - library missing
                    cls._inst = False
        return cls._inst or None

    def embed(self, texts: list[str], query: bool = False):
        import numpy as np
        prefix = "task: search result | query: " if query else "title: none | text: "
        vecs = []
        for t in texts:
            v = self.llm.embed(prefix + t)
            if v and isinstance(v[0], list):
                v = v[0]
            v = np.asarray(v, dtype="float32")
            n = float(np.linalg.norm(v)) or 1.0
            vecs.append(v / n)
        return np.vstack(vecs)


class KBIndex:
    """Documents are (place_id, field, lang, text) chunks of the knowledge base."""

    def __init__(self, places: dict, dense: bool = True):
        self.places = places
        self.docs = []
        for pid, rec in places.items():
            names = " ".join(n for v in (rec.get("names") or {}).values() for n in v) + " " + " ".join(rec.get("aliases", []))
            for fname, fval in (rec.get("fields") or {}).items():
                for lang in ("ru", "kk", "en"):
                    txt = fval.get(lang) if isinstance(fval, dict) else None
                    if txt:
                        self.docs.append({"place": pid, "field": fname, "lang": lang, "text": txt,
                                          "search": f"{names} {fname} {txt}"})
        self.bm25 = BM25([analyze(d["search"]) for d in self.docs])
        self.dense = None
        if dense:
            self._load_dense()
        # gazetteer
        self.gaz = []  # (skeleton, folded, place_id, original)
        for pid, rec in places.items():
            variants = set(rec.get("aliases", []))
            for v in (rec.get("names") or {}).values():
                variants.update(v)
            # "Qazaq Oil (Бейнеу)" is also called just "Qazaq Oil"; "Silk Way hotel (Beyneu)" -> "Silk Way hotel"
            variants.update(re.sub(r"\s*\([^)]*\)", "", v).strip() for v in list(variants))
            brand = ((rec.get("fields") or {}).get("brand") or {}).get("value")
            if brand:
                variants.add(brand)
            for v in variants:
                if v and len(fold(v)) >= 3:
                    self.gaz.append((skeleton(v), fold(v), pid, v))

    # ------------------------------------------------------------------ dense
    def _load_dense(self):
        emb = Embedder.get()
        if emb is None:
            return
        import numpy as np
        f = INDEX_DIR / "kb_embeddings.npy"
        meta = INDEX_DIR / "kb_embeddings.json"
        keys = [f"{d['place']}|{d['field']}|{d['lang']}|{hash_text(d['text'])}" for d in self.docs]
        if f.exists() and meta.exists() and json.loads(meta.read_text(encoding="utf-8")).get("keys") == keys:
            self.dense = np.load(f)
        else:
            self.dense = emb.embed([d["search"][:1500] for d in self.docs])
            try:
                INDEX_DIR.mkdir(parents=True, exist_ok=True)
                np.save(f, self.dense)
                meta.write_text(json.dumps({"model": EMB_MODEL, "keys": keys}), encoding="utf-8")
            except OSError:
                pass
        self.emb = emb

    def search(self, query: str, k: int = 8, use_dense: bool = True, field_filter=None, place_filter=None):
        bm = self.bm25.scores(analyze(query))
        idx = [i for i in range(len(self.docs))
               if (field_filter is None or self.docs[i]["field"] in field_filter)
               and (place_filter is None or self.docs[i]["place"] in place_filter)]
        r_bm = sorted(idx, key=lambda i: -bm[i])
        ranks = {i: 1.0 / (60 + r) for r, i in enumerate(r_bm) if bm[i] > 0}
        dense_scores = {}
        if use_dense and self.dense is not None:
            qv = self.emb.embed([query], query=True)[0]
            ds = self.dense @ qv
            r_d = sorted(idx, key=lambda i: -ds[i])
            for r, i in enumerate(r_d):
                ranks[i] = ranks.get(i, 0) + 1.0 / (60 + r)
                dense_scores[i] = float(ds[i])
        order = sorted(ranks, key=lambda i: -ranks[i])[:k]
        return [dict(self.docs[i], score=ranks[i], bm25=bm[i], dense=dense_scores.get(i)) for i in order]

    # ------------------------------------------------------------------ gazetteer
    def find_places(self, text: str, max_hits: int = 3):
        """Fuzzy place-name spotting: n-gram windows of the question vs all name variants."""
        toks = fold(text).split()
        hits = {}
        for n in (3, 2, 1):
            for i in range(len(toks) - n + 1):
                win = " ".join(toks[i:i + n])
                wsk = skeleton(win)
                if len(wsk) < 3:
                    continue
                if n > 1 and (toks[i] in EDGE_STOP or toks[i + n - 1] in EDGE_STOP):
                    continue  # "торыш фром", "ис форт шевченко": a window must not start or end on a function word
                if n == 1 and toks[i] in NOT_A_NAME:
                    continue
                wsk_st = skeleton(" ".join(stem(t) for t in toks[i:i + n]))
                for sk, fl, pid, orig in self.gaz:
                    if abs(len(sk) - len(wsk)) > 4:
                        continue
                    d = levenshtein(wsk, sk, 3)
                    if d > 0 and wsk_st != wsk and wsk_st == sk:
                        d = 0.5  # a case ending stripped; only an exact stem counts ("туркистан" is not "турыш"+"тан")
                    # also allow the window to carry a case suffix: "бозжыраға" -> "бозжыра"
                    if d > 0 and d != 0.5 and wsk.startswith(sk) and len(wsk) > len(sk):
                        rest = wsk[len(sk):]
                        if len(sk) < 5 or not (rest in SUF_SK or sk[-1] + rest in SUF_SK):
                            continue  # "сауран" is not "саура" + a case ending: another name
                        d = 0.5
                    tol = 0 if len(sk) <= 5 else (1 if len(sk) <= 8 else 2)  # one typo in a 5-letter name is another word (турып / турыш)
                    if d <= tol or d == 0.5:
                        score = len(sk) - d * 3 + n * 0.1
                        key = (pid, i, n)  # every matching span is kept: "Ақтаудан Форт-Шевченкоға" must give
                        if key not in hits or score > hits[key][0]:  # Aktau too, although "Шевченко" is also its old name
                            hits[key] = (score, orig, win, (i, i + n), d)
        # one span of the question names one place: a hit is dropped when its tokens overlap a stronger hit
        # (closer match first, then a primary place type over a service of the same name, e.g. the town
        # Fort-Shevchenko over "Fuel station (Fort-Shevchenko)")
        def rank(kv):
            (pid, _, _), (sc, orig, win, span, d) = kv
            typ = self.places[pid].get("type")
            return (-sc, d, 1 if typ in SERVICE_TYPES else 0, pid)
        ranked, taken, used = [], [], set()
        for (pid, _, _), (sc, orig, win, span, d) in sorted(hits.items(), key=rank):
            if pid in used:
                taken.append(span)  # a span that names an already chosen place is not given to a weaker look-alike
                continue
            if any(span[0] < b and a < span[1] for a, b in taken):
                continue
            used.add(pid)
            taken.append(span)
            ranked.append((pid, sc, orig, win))
        return self._compose(ranked)[:max_hits]

    def _compose(self, ranked):
        """"Qazaq Oil in Beyneu": a service name (brand) plus a settlement -> the record of that service in that
        settlement, when the base has exactly one such record."""
        if len(ranked) < 2:
            return ranked
        towns = [h for h in ranked if self.places[h[0]].get("type") in ("city", "settlement")]
        out = list(ranked)
        for h in ranked:
            rec = self.places[h[0]]
            if rec.get("type") not in SERVICE_TYPES:
                continue
            for t in towns:
                tnames = {fold(v) for v in sum((self.places[t[0]].get("names") or {}).values(), [])}
                brand = fold(h[2])
                cand = [pid for pid, r in self.places.items() if r.get("type") == rec.get("type")
                        and any(brand.split("(")[0].strip() in fold(v) for v in sum((r.get("names") or {}).values(), []))
                        and any(tn in fold(v) for v in sum((r.get("names") or {}).values(), []) for tn in tnames)]
                if len(cand) == 1:
                    out = [(cand[0], h[1] + t[1], h[2], h[3] + " " + t[3])] + [x for x in out if x not in (h, t)]
                    return out
        return out


# folded function words (ru / kk / en) that never start or end a place name
EDGE_STOP = set(fold("в во на до от из к ко по с со у за под над про и или а но the of to from in at is are a an "
                     "and or for how what where near дейін деин дейин мен пен және жане ба ма бе па ме ше").split())
# common words that coincide with a short alias: kk "бекеті" (station) vs the alias "Бекет"
# case endings after a name, in skeleton spelling, also doubled ("-сына", "-дағы"); "'s" folds to "с"
SUF_SK = {skeleton(a) for a in _SUFFIXES} | {skeleton(a + b) for a in _SUFFIXES for b in _SUFFIXES} | {"с"} | {skeleton(x) for x in ("дағы", "дегі", "тағы", "тегі", "ндағы", "ндегі", "ғы", "гі", "қы", "кі", "лық", "лік")}
NOT_A_NAME = set(fold("бекеті бекети бекет станция station").split())

SERVICE_TYPES = {"fuel", "medical", "emergency", "water", "lodging", "museum"}


def hash_text(t: str) -> str:
    import hashlib
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:12]


def ngram_sim(a: str, b: str) -> float:
    A, B = char_ngrams(skeleton(a)), char_ngrams(skeleton(b))
    return len(A & B) / max(len(A | B), 1)
