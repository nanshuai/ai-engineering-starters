"""Character dual encoder with in-batch and optional explicit negatives."""

import argparse
import json
import random
from pathlib import Path

import torch
import torch.nn.functional as F


def read(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    if not rows:
        raise ValueError("Empty dataset")
    for row in rows:
        if (
            not row["query"].strip()
            or not row["positive"].strip()
            or row["positive"] == row.get("negative")
        ):
            raise ValueError("Invalid pair")
    return rows


def encode(texts, model, vocab):
    ids = [[vocab[c] for c in text.casefold() if c in vocab] or [0] for text in texts]
    tokens = torch.nn.utils.rnn.pad_sequence([torch.tensor(x) for x in ids], batch_first=True)
    return F.normalize(model(tokens.to(model.weight.device)).sum(1), dim=1)


def batch_loss(rows, model, vocab):
    docs = list(
        dict.fromkeys(
            [x["positive"] for x in rows] + [x["negative"] for x in rows if x.get("negative")]
        )
    )
    if len(docs) < 2:
        raise ValueError("Need a negative document")
    queries = encode([x["query"] for x in rows], model, vocab)
    scores = queries @ encode(docs, model, vocab).T / 0.07
    targets = torch.tensor([docs.index(x["positive"]) for x in rows], device=scores.device)
    return F.cross_entropy(scores, targets)


@torch.no_grad()
def evaluate(valid, docs, model, vocab):
    vectors = encode(docs, model, vocab)
    queries = encode([r["query"] for r in valid], model, vocab)
    ranks = []
    for row, q in zip(valid, queries, strict=True):
        scores = vectors @ q
        # Rank ties conservatively, including all-OOV queries.
        ranks.append(int((scores >= scores[docs.index(row["positive"])]).sum()))
    return {
        "recall@1": ranks.count(1) / len(ranks),
        "recall@3": sum(r <= 3 for r in ranks) / len(ranks),
        "mrr": sum(1 / r for r in ranks) / len(ranks),
    }


def train(data, out, epochs=20, batch_size=16, device="cpu"):
    if batch_size < 2 or epochs < 1:
        raise ValueError("Invalid training configuration")
    torch.manual_seed(7)
    torch.set_num_threads(2)
    rng = random.Random(7)
    rows, valid = read(data / "train.jsonl"), read(data / "valid.jsonl")
    if {x["query"] for x in rows} & {x["query"] for x in valid}:
        raise ValueError("Overlapping train and validation queries")
    docs = sorted({x[k] for x in rows + valid for k in ("positive", "negative") if x.get(k)})
    chars = sorted(
        {
            c
            for r in rows
            for k in ("query", "positive", "negative")
            for c in r.get(k, "").casefold()
        }
    )
    vocab = {c: i + 1 for i, c in enumerate(chars)}
    model = torch.nn.Embedding(len(chars) + 1, 32, padding_idx=0).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.05)
    out.mkdir(exist_ok=True, parents=True)
    best = -1
    for epoch in range(epochs):
        rng.shuffle(rows)
        for i in range(0, len(rows), batch_size):
            batch = rows[i : i + batch_size]
            if len(batch) == 1 and len(rows) > 1:
                batch = batch + [rows[0]]
            opt.zero_grad()
            loss = batch_loss(batch, model, vocab)
            loss.backward()
            opt.step()
        metrics = evaluate(valid, docs, model, vocab)
        if metrics["mrr"] >= best:
            best = metrics["mrr"]
            vectors = {c: model.weight[i].detach().cpu().tolist() for c, i in vocab.items()}
            (out / "vectors.json").write_text(
                json.dumps({"format": "char-sum-v1", "vectors": vectors}, ensure_ascii=False),
                encoding="utf8",
            )
            (out / "report.json").write_text(
                json.dumps(dict(epoch=epoch + 1, **metrics), indent=2), encoding="utf8"
            )
    print((out / "report.json").read_text(encoding="utf8"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--output", type=Path, default=Path("output"))
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--epochs", type=int, default=20)
    p.add_argument("--device", default="cpu")
    args = p.parse_args()
    train(args.data, args.output, args.epochs, args.batch_size, args.device)
