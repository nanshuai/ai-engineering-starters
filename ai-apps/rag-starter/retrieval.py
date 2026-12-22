import json
import math
import re
from collections import Counter


def chunks(folder, size=360, overlap=40):
    if not 0 <= overlap < size:
        raise ValueError("Expected 0 <= overlap < size")
    for file in sorted(folder.rglob("*")):
        if file.suffix.lower() not in (".txt", ".md") or not file.is_file() or file.is_symlink():
            continue
        text = file.read_text(encoding="utf8").strip()
        for offset in range(0, len(text), size - overlap):
            yield {
                "source": file.relative_to(folder).as_posix(),
                "offset": offset,
                "text": text[offset : offset + size],
            }
            if offset + size >= len(text):
                break


def terms(text):
    for word in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", text.casefold()):
        if word.isascii() or len(word) == 1:
            yield word
        else:
            yield from (word[i : i + 2] for i in range(len(word) - 1))


def encoder(path):
    raw = json.loads(path.read_text(encoding="utf8"))
    if raw["format"] != "char-sum-v1":
        raise ValueError("Unknown embedding format")
    vectors = raw["vectors"]

    def embed(text):
        total = [
            sum(col)
            for col in zip(*(vectors[c] for c in text.casefold() if c in vectors), strict=True)
        ]
        norm = math.sqrt(sum(x * x for x in total)) or 1
        return [x / norm for x in total]

    return embed


class Index:
    """BM25 candidates with optional dense retrieval and a phrase bonus."""

    def __init__(self, documents, embed=None):
        self.docs = list(documents)
        self.counts = [Counter(terms(d["text"])) for d in self.docs]
        self.df = Counter(t for row in self.counts for t in row)
        self.avg = sum(row.total() for row in self.counts) / max(1, len(self.docs)) or 1
        self.embed = embed
        self.vectors = [embed(d["text"]) if embed else [] for d in self.docs]

    def search(self, query, k=3):
        if not query.strip() or k < 1:
            raise ValueError("Provide a question and positive k")
        query_terms = set(terms(query))
        q = self.embed(query) if self.embed else []
        ranked = []
        for row, doc, v in zip(self.counts, self.docs, self.vectors, strict=True):
            lexical = 0
            for term in query_terms.intersection(row):
                idf = math.log((len(self.docs) + 1) / (self.df[term] + 0.5))
                lexical += (
                    idf
                    * row[term]
                    * 2.2
                    / (row[term] + 1.2 * (0.25 + 0.75 * row.total() / self.avg))
                )
            dense = sum(a * b for a, b in zip(q, v, strict=False))
            if not lexical and dense < 0.55:
                continue
            score = lexical + max(0, dense) + int(query.casefold() in doc["text"].casefold())
            ranked.append(dict(doc, score=round(score, 5)))
        return sorted(ranked, key=lambda d: -d["score"])[:k]
