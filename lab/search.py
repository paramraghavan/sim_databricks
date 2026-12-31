"""Finds lessons by meaning and by words, without the internet.

content/words.npz has one vector of 128 numbers for each of 27,571 word pieces. They were calculated once with the
language model all-MiniLM-L6-v2 (Apache License 2.0). A text is the average of its word pieces, and rare words count
more. So "undo" is close to "restore". The score is this closeness plus a normal keyword score (BM25).
"""
import json
import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from . import store

CONTENT = store.ROOT / "content"
PARTS = {"known": "idea", "idea": "idea", "steps": "do", "more": "more", "code": "code", "try": "try", "questions": "ask"}
plain = lambda t: re.sub(r"\s+", " ", re.sub(r"!\[[^\]]*\]\([^)]*\)|\]\([^)]*\)|-{3,}|(?m:^(?:Do|Happens|Where|Why): )|[`*|#\[\]]", " ", t)).strip()
stem = lambda t: [re.sub(r"(ing|ed|es|s)$", "", w) for w in re.findall(r"[a-z0-9_]+", t.lower())]


@lru_cache
def index():
    z = np.load(CONTENT / "words.npz")
    words = {w: i for i, w in enumerate(z["words"].tobytes().decode().split("\n"))}
    docs = []
    for x in json.loads((CONTENT / "lessons.json").read_text("utf8")):
        docs.append((x["id"], "", "", x["goal"], f"{x['title']}. {x['goal']}"))
        for part in re.split(r"(?m)^=== ", (CONTENT / "teach" / f"{x['id']}.md").read_text("utf8"))[1:]:
            name, body = part.split("\n", 1)
            for item in re.split(r"(?m)^#{2,3} ", body):
                title, _, text = item.partition("\n")
                if len(text := plain(text)) > 40:
                    docs.append((x["id"], PARTS[name.strip()], plain(title) if not title.startswith("|") else "", text[:150], f"{x['title']}. {plain(title)} {text[:1500]}"))
    pieces = [cut(d[4], words) for d in docs]
    n, seen = len(docs), Counter(p for ps in pieces for p in ps)
    weight = np.array([math.log(1 + n / (1 + seen.get(i, 0))) for i in range(len(words))])
    vectors = z["vectors"].astype(np.float32) * weight[:, None].astype(np.float32)
    counts = [Counter(stem(d[4])) for d in docs]
    return words, vectors, docs, np.array([mean(p, vectors) for p in pieces]), counts, Counter(w for c in counts for w in c), sum(sum(c.values()) for c in counts) / n


def cut(text, words):
    """Splits words that the list doesn't know into the longest pieces that it does."""
    out = []
    for w in re.findall(r"[a-z]+|[0-9]+|[_@#%=*<>|&$+-]", text.lower()):
        a = 0
        while a < len(w):
            for b in range(len(w), a, -1):
                p = ("##" if a else "") + w[a:b]
                if p in words:
                    out.append(words[p])
                    a = b
                    break
            else:
                a += 1
    return out


def mean(pieces, vectors):
    v = vectors[pieces].sum(0) if pieces else np.zeros(vectors.shape[1], np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


def find(question, most=6):
    words, vectors, docs, D, counts, seen, usual = index()
    question = question[:300]
    if not (pieces := cut(question, words)):
        return []
    n, key = len(docs), np.zeros(len(docs))
    for w in set(stem(question)):
        rare = math.log(1 + (n - seen[w] + .5) / (seen[w] + .5))
        for i, c in enumerate(counts):
            if w in c:
                key[i] += rare * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * sum(c.values()) / usual))
    score, best = D @ mean(pieces, vectors) + .4 * key / (key.max() + 1e-9), {}
    for i in np.argsort(-score):
        lid, part, title, text, _ = docs[i]
        if lid not in best:
            best[lid] = {"id": lid, "part": part, "title": title, "text": text, "score": round(float(score[i]), 3)}
        if len(best) == most:
            break
    top = max(b["score"] for b in best.values())
    return [b for b in best.values() if b["score"] > max(.3, .6 * top)]
