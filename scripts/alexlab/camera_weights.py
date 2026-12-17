"""Audit only the two pinned LoRAs. Compute dot products without forming B @ A."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from assets import TABLE, check


def inner(a, b, c, d):
    """Frobenius inner product between B @ A and D @ C for low ranks."""
    if a.shape[0] != b.shape[1] or c.shape[0] != d.shape[1]:
        raise ValueError("Check adapter rank")
    return float(np.sum((a @ c.T) * (b.T @ d)))


def groups(phone, canon):
    keys = set(phone.keys())
    suffix = "lora_A.weight"
    prefix = sorted(k[:-len(suffix)] for k in keys if k.endswith(suffix))
    if (keys != set(canon.keys()) or len(prefix) != 256 or
            keys != {p+f"lora_{v}.weight" for p in prefix for v in "AB"}):
        raise ValueError("Check adapter pairs")
    bucket = defaultdict(list)
    for p in prefix:
        a, b, c, d = (f.get_tensor(p+f"lora_{v}.weight").astype(np.float64)
                      for f in (phone, canon) for v in "AB")
        if (a.shape != c.shape or b.shape != d.shape or a.shape[0] != 16
                or b.shape[1] != 16 or len(a.shape) != 2 or len(b.shape) != 2):
            raise ValueError("Check pinned ranks and target shapes")
        values = (inner(a,b,a,b), inner(c,d,c,d), inner(a,b,c,d))
        if not np.all(np.isfinite(values)):
            raise ValueError("Nonfinite adapter")
        bucket["all"].append(values)
        bucket[p.split(".")[1]].append(values)
    for k, values in bucket.items():
        aa, bb, ab = np.sum(values, axis=0)
        yield k, len(values), aa**.5, bb**.5, ab/(aa*bb)**.5


if __name__ == "__main__":
    from safetensors import safe_open
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models", type=Path)
    opt = p.parse_args()
    paths = []
    for key in ("krea_lenovo", "krea_canon"):
        record = TABLE[key]
        path = opt.models / record["destination"]
        check(path, record)
        paths.append(path)
    with safe_open(paths[0], framework="np") as phone, safe_open(paths[1], framework="np") as canon:
        for name, count, a, b, similarity in groups(phone, canon):
            print(name, count, "phone", round(a, 4), "Canon", round(b, 4),
                  "cosine", round(similarity, 5))
