"""Retrieve only requested public model files, never Python code or credentials."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from urllib.parse import quote

MODELS = Path("/workspace/ComfyUI/models")
TABLE = json.loads(Path(__file__).with_name("assets.json").read_text())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(path, record):
    if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
        raise ValueError(f"{path} differs from the pinned file. Existing weights left alone.")


def fetch(root, record, *, verify_only=False):
    target = root / record["destination"]
    tool = record["destination"] in ("alexlab/selfie_multiclass_256x256.onnx",
                                     "alexlab/modnet.onnx",
                                     "alexlab/garment/config.json","alexlab/garment/preprocessor_config.json",
                                     "alexlab/dpt/config.json","alexlab/dpt/preprocessor_config.json")
    if not target.resolve().is_relative_to(root.resolve()) or (target.suffix != ".safetensors" and not tool):
        raise ValueError("Invalid destination")
    if target.exists() or verify_only:
        check(target, record)
        print(f"Verified existing {target.name}", flush=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + ".partial")
    size = part.stat().st_size if part.exists() else 0
    if shutil.disk_usage(target.parent).free < (record["bytes"] - size + 8*1024**3):
        raise RuntimeError(f"Too little disk space for {target.name}")
    url = ("https://huggingface.co/" + quote(record["repo"]) + "/resolve/" +
           record["revision"] + "/" + quote(record["path"]))
    if size < record["bytes"]:
        print(f"Fetching {target.name} from byte {size} of {record['bytes']}", flush=True)
        subprocess.run(["curl", "--disable", "--fail", "--location", "--proto", "=https",
                        "--proto-redir", "=https", "--silent", "--show-error", "--retry", "2",
                        "--connect-timeout", "15", "--max-time", "7200",
                        "--speed-limit", "32768", "--speed-time", "90", "-C", "-",
                        "--output", str(part), url], check=True)
    check(part, record)
    if target.exists():
        raise FileExistsError(target)
    part.replace(target)
    print(f"Verified new {target.name}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("names", nargs="+", choices=list(TABLE))
    args = parser.parse_args()
    for name in dict.fromkeys(args.names):
        fetch(args.models, TABLE[name], verify_only=args.verify_only)
