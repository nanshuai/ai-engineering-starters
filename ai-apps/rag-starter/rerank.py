"""Optional second stage. Keep the lexical score and provenance in every hit."""


def rerank(query, hits, folder, *, batch_size=16):
    if not hits:
        return []
    import torch
    from transformers import BertForSequenceClassification, BertTokenizer

    tokenizer = BertTokenizer.from_pretrained(folder, local_files_only=True)
    model = BertForSequenceClassification.from_pretrained(folder, local_files_only=True).eval()
    if model.config.num_labels != 1:
        raise ValueError("Expected a single score per query/document pair")
    ranked = []
    with torch.inference_mode():
        for offset in range(0, len(hits), batch_size):
            batch = hits[offset : offset + batch_size]
            inputs = tokenizer(
                [query] * len(batch),
                [d["text"] for d in batch],
                padding=True,
                truncation=True,
                max_length=min(tokenizer.model_max_length, model.config.max_position_embeddings),
                return_tensors="pt",
            )
            values = model(**inputs).logits.squeeze(-1)
            if not torch.isfinite(values).all():
                raise ValueError("Non-finite reranker output")
            ranked.extend(
                dict(doc, rerank_score=score)
                for doc, score in zip(batch, values.tolist(), strict=True)
            )
    return sorted(ranked, key=lambda doc: -doc["rerank_score"])
