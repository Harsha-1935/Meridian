"""Optional local inference; no network calls during screening."""

import os, hashlib
from functools import lru_cache
from pathlib import Path
import numpy as np

FILES = {
    "model.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
}


def directory():
    return Path(os.getenv("MERIDIAN_MODEL_DIR", ".cache/minilm"))


def verify(name, content):
    if hashlib.sha256(content).hexdigest() != FILES[name][1]:
        raise ValueError("Model checksum mismatch")
    return content


@lru_cache(maxsize=1)
def load(folder):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    data = {name: verify(name, (folder / name).read_bytes()) for name in FILES}
    tokenizer = Tokenizer.from_str(data["tokenizer.json"].decode())
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    return tokenizer, ort.InferenceSession(
        data["model.onnx"], opts, providers=["CPUExecutionProvider"]
    )


def embed(t, tokenizer, session):
    enc = tokenizer.encode(t)
    ids = np.array([enc.ids], dtype=np.int64)
    inputs = dict(
        input_ids=ids,
        attention_mask=np.ones_like(ids),
        token_type_ids=np.zeros_like(ids),
    )
    vec = session.run(None, {i.name: inputs[i.name] for i in session.get_inputs()})[0][
        0
    ].mean(axis=0)
    return vec / np.linalg.norm(vec)


def compare(job, texts):
    model = load(directory())
    v = embed(job, *model)
    return [
        round(float(np.clip(v @ embed(t, *model), 0, 1)) * 100, 2) if t else None
        for t in texts
    ]


if __name__ == "__main__":
    from urllib.request import urlopen

    directory().mkdir(exist_ok=True, parents=True)
    for name, (remote, _) in FILES.items():
        with urlopen(
            "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/"
            + remote,
            timeout=90,
        ) as f:
            (directory() / name).write_bytes(verify(name, f.read()))
    print("MiniLM verified", compare("test", ["test"]))
