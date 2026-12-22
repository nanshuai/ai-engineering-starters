import json
from pathlib import Path

import torch
from tokenizers import (
    Tokenizer,
    models,
    normalizers,
    pre_tokenizers,
    processors,
    trainers,
)


def read_data(folder):
    seen = set()

    def read(name):
        rows = []
        for line in (Path(folder) / name).read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            text, label = row["text"].strip(), row["label"].strip()
            if not text or not label or text in seen:
                raise ValueError(f"Empty field or duplicated text in {name}")
            seen.add(text)
            rows.append((text, label))
        if not rows:
            raise ValueError(f"Empty {name}")
        return rows

    train, valid = read("train.jsonl"), read("valid.jsonl")
    labels = sorted({label for _, label in train})
    if len(labels) < 2 or any(label not in labels for _, label in valid):
        raise ValueError("Training labels must cover all classes")
    return train, valid, labels


def tokenizer_for(train):
    tok = Tokenizer(models.WordPiece(unk_token="[UNK]"))
    tok.normalizer = normalizers.BertNormalizer()
    tok.pre_tokenizer = pre_tokenizers.BertPreTokenizer()
    special = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"]
    tok.train_from_iterator(
        (t for t, _ in train),
        trainers.WordPieceTrainer(special_tokens=special, vocab_size=2000, show_progress=False),
    )
    tok.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]", special_tokens=[(s, tok.token_to_id(s)) for s in special[2:4]]
    )
    return tok


def encode(tok, texts):
    batch = tok.encode_batch(texts)
    return torch.tensor([x.ids for x in batch]), torch.tensor([x.attention_mask for x in batch])


def scores(gold, pred, n):
    f1 = []
    for label in range(n):
        tp = sum(a == b == label for a, b in zip(gold, pred, strict=True))
        f1.append(2 * tp / max(1, gold.count(label) + pred.count(label)))
    return {
        "accuracy": sum(a == b for a, b in zip(gold, pred, strict=True)) / len(gold),
        "macro_f1": sum(f1) / n,
    }
