"""Train a BERT cross-encoder using paired positives and negatives."""

import argparse
import json
import random
from pathlib import Path

import torch
from transformers import BertConfig, BertForSequenceClassification, BertTokenizer


def read(path):
    groups = []
    for number, line in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        row = json.loads(line)
        q, pos, neg = row["query"], row["positive"], row["negatives"]
        if (
            not isinstance(neg, list)
            or not neg
            or not all(isinstance(t, str) and t.strip() for t in [q, pos, *neg])
        ):
            raise ValueError(f"Expected nonempty query, positive and negatives at {path}:{number}")
        docs = [doc.strip() for doc in [pos, *neg]]
        if len(set(docs)) != len(docs):
            raise ValueError(f"Duplicate candidates at {path}:{number}")
        groups.append((q.strip(), docs))
    if not groups:
        raise ValueError("Empty dataset")
    return groups


def build(groups, pretrained):
    if pretrained:
        tokenizer = BertTokenizer.from_pretrained(pretrained, local_files_only=True)
        model = BertForSequenceClassification.from_pretrained(
            pretrained, local_files_only=True, num_labels=1, ignore_mismatched_sizes=True
        )
    else:
        chars = sorted({c for q, docs in groups for text in [q, *docs] for c in text})
        tokens = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", *chars]
        tokenizer = BertTokenizer(vocab={t: i for i, t in enumerate(tokens)})
        config = BertConfig(
            vocab_size=len(tokenizer),
            hidden_size=32,
            num_hidden_layers=2,
            intermediate_size=64,
            num_attention_heads=2,
            num_labels=1,
            max_position_embeddings=128,
            hidden_dropout_prob=0.0,
            attention_probs_dropout_prob=0.0,
        )
        model = BertForSequenceClassification(config)
    tokenizer.model_max_length = min(128, model.config.max_position_embeddings)
    return tokenizer, model


def score(tokenizer, model, pairs):
    queries, docs = zip(*pairs, strict=True)
    inputs = tokenizer(
        list(queries),
        list(docs),
        padding=True,
        truncation=True,
        max_length=tokenizer.model_max_length,
        return_tensors="pt",
    )
    return model(**inputs.to(model.device)).logits.squeeze(-1)


def rank_of_positive(scores):
    # The first candidate is relevant. Treat ties as losses.
    return 1 + sum(s >= scores[0] for s in scores[1:])


@torch.inference_mode()
def evaluate(groups, tokenizer, model):
    model.eval()
    ranks = []
    for query, docs in groups:
        values = score(tokenizer, model, [(query, d) for d in docs]).tolist()
        ranks.append(rank_of_positive(values))
    return {"mrr": sum(1 / r for r in ranks) / len(ranks), "hit@1": ranks.count(1) / len(ranks)}


def train(data, out, *, pretrained=None, epochs=20, batch_size=16, device="cpu", lr=None):
    if epochs < 1 or batch_size < 1 or (lr is not None and lr <= 0):
        raise ValueError("Invalid hyperparameters")
    if pretrained and (out / "best").resolve() == Path(pretrained).resolve():
        raise ValueError("Choose an output directory separate from the input model")
    torch.set_num_threads(2)
    torch.manual_seed(17)
    rng = random.Random(17)
    groups, valid = read(data / "train.jsonl"), read(data / "valid.jsonl")
    if {q for q, _ in groups} & {q for q, _ in valid}:
        raise ValueError("Repeated validation query")
    tokenizer, model = build(groups, pretrained)
    model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr or (2e-5 if pretrained else 0.002))
    triples = [(q, docs[0], neg) for q, docs in groups for neg in docs[1:]]
    best = -1
    out.mkdir(parents=True, exist_ok=True)
    for epoch in range(epochs):
        model.train()
        rng.shuffle(triples)
        for offset in range(0, len(triples), batch_size):
            batch = triples[offset : offset + batch_size]
            pairs = [(q, d) for q, pos, neg in batch for d in (pos, neg)]
            positive, negative = score(tokenizer, model, pairs).view(-1, 2).unbind(1)
            loss = torch.nn.functional.softplus(negative - positive).mean()
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        metrics = evaluate(valid, tokenizer, model)
        if metrics["mrr"] > best:
            best = metrics["mrr"]
            model.save_pretrained(out / "best")
            tokenizer.save_pretrained(out / "best")
            (out / "report.json").write_text(
                json.dumps({"epoch": epoch + 1, **metrics}, indent=2), encoding="utf8"
            )
    print((out / "report.json").read_text(encoding="utf8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--pretrained", type=Path)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float)
    parser.add_argument("--device", default="cpu")
    train(**vars(parser.parse_args()))
