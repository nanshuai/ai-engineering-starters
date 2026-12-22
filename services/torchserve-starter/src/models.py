"""Model adapters with no TorchServe imports. Both accept and return lists."""

import json

import numpy as np
import torch


def session_for(path, gpu_id):
    import onnxruntime as ort

    providers = ["CPUExecutionProvider"]
    if (
        gpu_id is not None
        and gpu_id >= 0
        and "CUDAExecutionProvider" in ort.get_available_providers()
    ):
        providers.insert(0, ("CUDAExecutionProvider", {"device_id": gpu_id}))
    return ort.InferenceSession(str(path), providers=providers)


def numeric(path, gpu_id):
    if path.suffix == ".onnx":
        session = session_for(path, gpu_id)
        name = session.get_inputs()[0].name

        def infer(rows):
            return session.run(None, {name: np.asarray(rows, dtype=np.float32)})[0].tolist()

        return infer

    device = (
        f"cuda:{gpu_id}"
        if gpu_id is not None and gpu_id >= 0 and torch.cuda.is_available()
        else "cpu"
    )
    model = torch.jit.load(str(path), map_location=device).eval()

    @torch.inference_mode()
    def infer(rows):
        return model(torch.tensor(rows, dtype=torch.float32, device=device)).cpu().tolist()

    return infer


def classifier(path, gpu_id):
    from tokenizers import Tokenizer

    meta = json.loads(path.with_name("task.json").read_text(encoding="utf8"))
    if meta["task"] != "text-classification":
        raise ValueError("Unsupported task")
    tokenizer = Tokenizer.from_file(str(path.with_name("tokenizer.json")))
    session = session_for(path, gpu_id)

    def predict(rows):
        encoded = tokenizer.encode_batch(rows)
        logits = session.run(
            None,
            {
                "input_ids": np.array([x.ids for x in encoded], dtype=np.int64),
                "attention_mask": np.array([x.attention_mask for x in encoded], dtype=np.int64),
            },
        )[0]
        if not np.isfinite(logits).all() or logits.shape != (len(rows), len(meta["labels"])):
            raise ValueError("Invalid classifier output")
        return [meta["labels"][i] for i in logits.argmax(1)]

    return predict
