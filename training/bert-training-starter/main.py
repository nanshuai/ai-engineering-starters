"""Train a small offline BERT or fine-tune a local BERT checkpoint."""

import argparse
import hashlib
import json
import random
from pathlib import Path

import torch
from dataset import encode, read_data, scores, tokenizer_for
from transformers import AutoTokenizer, BertConfig, BertForSequenceClassification


def build(train, labels, pretrained, length):
    if pretrained:
        tok = AutoTokenizer.from_pretrained(
            pretrained, local_files_only=True, use_fast=True
        ).backend_tokenizer
        model = BertForSequenceClassification.from_pretrained(
            pretrained,
            local_files_only=True,
            num_labels=len(labels),
            ignore_mismatched_sizes=True,
            attn_implementation="eager",
        )
    else:
        tok = tokenizer_for(train)
        config = BertConfig(
            vocab_size=tok.get_vocab_size(),
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=1,
            num_attention_heads=2,
            num_labels=len(labels),
            max_position_embeddings=length,
            attn_implementation="eager",
        )
        model = BertForSequenceClassification(config)
    if length > model.config.max_position_embeddings:
        raise ValueError("Requested length exceeds model capacity")
    tok.enable_truncation(max_length=length)
    tok.enable_padding(pad_id=tok.token_to_id("[PAD]"))
    return tok, model


@torch.no_grad()
def evaluate(model, valid, labels, tok, batch_size, device):
    model.eval()
    pred = []
    for i in range(0, len(valid), batch_size):
        ids, mask = encode(tok, [t for t, _ in valid[i : i + batch_size]])
        logits = model(input_ids=ids.to(device), attention_mask=mask.to(device)).logits
        pred.extend(logits.argmax(-1).tolist())
    gold = [labels.index(y) for _, y in valid]
    errors = [
        dict(text=t, expected=y, actual=labels[p])
        for (t, y), p in zip(valid, pred, strict=True)
        if y != labels[p]
    ]
    return scores(gold, pred, len(labels)), errors


def train(args):
    torch.set_num_threads(2)
    torch.manual_seed(args.seed)
    train, valid, labels = read_data(args.data)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    tok, model = build(train, labels, args.pretrained, args.length)
    device = torch.device(args.device)
    model.to(device)
    lr = args.lr or (3e-5 if args.pretrained else 0.005)
    opt = torch.optim.AdamW(model.parameters(), lr=lr)
    ckpt = out / "last.pt"
    signature = hashlib.sha256(
        json.dumps(
            [
                train,
                valid,
                args.pretrained,
                args.length,
                args.seed,
                args.batch_size,
                lr,
                tok.get_vocab(),
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    start, best = 0, -1
    if args.resume:
        state = torch.load(ckpt, map_location="cpu", weights_only=True)
        if signature != state["signature"]:
            raise ValueError("Resume requires identical data and training configuration")
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        start, best = state["epoch"], state["best"]
    for epoch in range(start, args.epochs):
        torch.manual_seed(args.seed + epoch)
        order = list(range(len(train)))
        random.Random(args.seed + epoch).shuffle(order)
        model.train()
        for i in range(0, len(train), args.batch_size):
            texts, targets = zip(*(train[j] for j in order[i : i + args.batch_size]), strict=True)
            ids, mask = encode(tok, list(texts))
            y = torch.tensor([labels.index(t) for t in targets], device=device)
            opt.zero_grad()
            loss = model(input_ids=ids.to(device), attention_mask=mask.to(device), labels=y).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
            opt.step()
        metrics, errors = evaluate(model, valid, labels, tok, args.batch_size, device)
        print({"epoch": epoch + 1, **metrics})
        if metrics["macro_f1"] >= best:
            best = metrics["macro_f1"]
            model.save_pretrained(out / "best")
            tok.save(str(out / "best" / "tokenizer.json"))
            (out / "report.json").write_text(
                json.dumps(
                    dict(epoch=epoch + 1, labels=labels, errors=errors, **metrics),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf8",
            )
        torch.save(
            dict(
                epoch=epoch + 1,
                best=best,
                signature=signature,
                model=model.state_dict(),
                optimizer=opt.state_dict(),
            ),
            out / "last.tmp",
        )
        (out / "last.tmp").replace(ckpt)
    if not args.no_export:
        from export import export

        export(out, labels, args.length, [t for t, _ in valid[:3]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--output", type=Path, default=Path("output"))
    p.add_argument("--pretrained", help="Local BERT directory")
    p.add_argument("--device", default="cpu")
    p.add_argument("--length", type=int, default=64)
    p.add_argument("--batch-size", type=int, default=4)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--lr", type=float)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--no-export", action="store_true")
    args = p.parse_args()
    if min(args.epochs, args.batch_size) < 1 or args.length < 3:
        p.error("Invalid epochs, batch size or length")
    train(args)
