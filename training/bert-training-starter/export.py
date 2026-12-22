"""Export a portable, self-checking bundle for text classification."""

import json

import numpy as np
import onnxruntime as ort
import torch
from dataset import encode
from tokenizers import Tokenizer
from transformers import BertForSequenceClassification


class Logits(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids, attention_mask):
        # Provide the additive mask explicitly to keep Python shape checks out of tracing.
        mask = (1.0 - attention_mask[:, None, None, :].float()) * torch.finfo(torch.float32).min
        return self.model(input_ids=input_ids, attention_mask=mask).logits


@torch.no_grad()
def export(out, labels, length, texts):
    bundle = out / "bundle"
    bundle.mkdir(exist_ok=True)
    tok = Tokenizer.from_file(str(out / "best" / "tokenizer.json"))
    tok.enable_padding(length=length, pad_id=tok.token_to_id("[PAD]"))
    tok.save(str(bundle / "tokenizer.json"))
    model = Logits(
        BertForSequenceClassification.from_pretrained(out / "best", attn_implementation="eager")
    ).eval()
    inputs = encode(tok, texts)
    path = bundle / "model.onnx"
    names = ["input_ids", "attention_mask"]
    torch.onnx.export(
        model,
        inputs,
        str(path),
        input_names=names,
        output_names=["logits"],
        dynamic_axes={key: {0: "batch"} for key in names + ["logits"]},
        opset_version=17,
        dynamo=False,
    )
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    expected = model.model(input_ids=inputs[0], attention_mask=inputs[1]).logits.numpy()
    for n in {1, len(texts)}:
        actual = session.run(None, {k: v[:n].numpy() for k, v in zip(names, inputs, strict=True)})[
            0
        ]
        np.testing.assert_allclose(actual, expected[:n], rtol=1e-3, atol=1e-4)
    manifest = dict(
        task="text-classification",
        labels=labels,
        max_length=length,
        examples=texts,
        expected=[labels[i] for i in expected.argmax(1)],
    )
    (bundle / "task.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print("ONNX parity OK", path)
