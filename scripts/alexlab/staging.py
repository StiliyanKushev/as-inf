"""Optional one-time copy of the active weights to pod-local RAM.

The normal source and destination for ComfyUI outputs is still the network
volume. This utility never changes the source files, including on failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time

from assets import TABLE, MODELS, check

MODELS_EXTRA = {
    # Git LFS objects in models/loras, not older copies of the same name.
    "alex": ("loras/alexsparks.safetensors", "072f0184a52cc00de330e7f863951d44120a2412a9369d8ba0c76118d2e345ad"),
    "alex_krea": ("loras/alexsparks_krea2.safetensors", "0e32c5d0535cb778859c25ffd4bbdc6af944709d20bbcaaca1ad0d54149061d9"),
    "klein": ("diffusion_models/flux-2-klein-9b.safetensors", "0975d6b77b5f510b99547d6724a208e36527df654e8f6134f59ece3f9f30da58"),
    "klein_text": ("text_encoders/qwen_3_8b_fp4mixed.safetensors", "bbf16f981d98e16d080c566134814c4e9f6aadd0d0e1383c60bc44ba939d760d"),
    "klein_vae": ("vae/flux2-vae.safetensors", "d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5"),
}


def copy_weights(source, dest, entry):
    """Stream and hash in one pass. ComfyUI must never see a partial file."""
    subpath = entry["destination"]
    a, b = source / subpath, dest / subpath
    if not b.resolve().is_relative_to(dest.resolve()) or b.resolve() == a.resolve():
        raise ValueError(f"Bad cache path {b}")
    if b.exists():
        check(b, entry)
        print(f"Present {b.name}", flush=True)
        return
    if a.stat().st_size != entry["bytes"]:
        raise ValueError(f"Unexpected size of {a}")
    if shutil.disk_usage(dest).free < entry["bytes"] + 4*1024**3:
        raise IOError("Cache would leave less than 4 GiB free")
    part = b.with_suffix(".partial")
    b.parent.mkdir(parents=True, exist_ok=True)
    t0 = last = time.monotonic()
    size = 0
    digest = hashlib.sha256()
    print(f"Staging {b.name} ({entry['bytes']} bytes)", flush=True)
    with a.open("rb") as f, part.open("xb") as out:
        while chunk := f.read(4*1024**2):
            out.write(chunk)
            digest.update(chunk)
            size += len(chunk)
            if time.monotonic() - last >= 15:
                last = time.monotonic()
                print(f"{b.name} {size / entry['bytes']:.1%} at {size/(last-t0)/1e6:.1f} MB/s", flush=True)
    if size != entry["bytes"] or digest.hexdigest() != entry["sha256"]:
        raise ValueError(f"{a} failed verification")
    part.replace(b)
    print(f"Verified {b.name} in {time.monotonic()-t0:.1f} s", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=MODELS)
    parser.add_argument("--dest", type=Path, default=Path("/dev/shm/alexlab_models"))
    parser.add_argument("names", nargs="+", choices=list(TABLE)+list(MODELS_EXTRA))
    opt = parser.parse_args()
    opt.dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in dict.fromkeys(opt.names):
        if name in TABLE:
            record = TABLE[name]
        else:
            sub, sha = MODELS_EXTRA[name]
            record = dict(destination=sub, sha256=sha, bytes=(opt.source / sub).stat().st_size)
        copy_weights(opt.source, opt.dest, record)
    paths = {k:k for k in ("diffusion_models", "text_encoders", "vae", "loras")}
    for path in paths:
        (opt.dest / path).mkdir(exist_ok=True)
    # JSON is a valid subset of YAML. is_default puts these directories first.
    spec = {"alexlab": dict(base_path=str(opt.dest.absolute()), is_default=True, **paths)}
    (opt.dest / "paths.yaml").write_text(json.dumps(spec, indent=2) + "\n")
    print("--extra-model-paths-config", opt.dest / "paths.yaml")


if __name__ == "__main__":
    main()
