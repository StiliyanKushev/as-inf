#!/usr/bin/env python3
"""Clientless backup and restore between RunPod and a LucidLink Filespace.

This uses LucidLink's Python SDK rather than a FUSE mount. Credentials are read
from the environment and are never written to disk by this script.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


DEFAULT_REMOTE_ROOT = "/as-inf-runpod"
PROFILE_PATHS = {
    "state": (
        ("/workspace/as-inf", "as-inf"),
        ("/workspace/ComfyUI/user/default/workflows", "ComfyUI/user/default/workflows"),
        ("/workspace/ComfyUI/input", "ComfyUI/input"),
        ("/workspace/ComfyUI/models/loras", "ComfyUI/models/loras"),
        ("/workspace/ComfyUI/models/detection", "ComfyUI/models/detection"),
    ),
    "outputs": (("/workspace/ComfyUI/output", "ComfyUI/output"),),
    "full": (
        ("/workspace/ComfyUI", "ComfyUI"),
        ("/workspace/ollama", "ollama"),
        ("/workspace/as-inf", "as-inf"),
    ),
}


def fail(message: str) -> "NoReturn":
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        fail(f"{name} is required")
    return value


def load_sdk():
    try:
        from lucidlink.fsspec import LucidLinkFileSystem
    except ImportError:
        fail('LucidLink SDK is missing; run: pip install "lucidlink[fsspec]"')
    return LucidLinkFileSystem


def remote_uri(relative: str) -> str:
    workspace = env("LUCIDLINK_WORKSPACE")
    filespace = env("LUCIDLINK_FILESPACE")
    root = os.environ.get("LUCIDLINK_ROOT", DEFAULT_REMOTE_ROOT).strip() or DEFAULT_REMOTE_ROOT
    root = "/" + root.strip("/")
    relative = relative.strip("/")
    suffix = f"/{relative}" if relative else ""
    return f"lucidlink://{workspace}/{filespace}{root}{suffix}"


def open_fs():
    cls = load_sdk()
    return cls(token=env("LUCIDLINK_SERVICE_ACCOUNT_TOKEN"), auto_mkdir=True)


def transfer_profile(fs, profile: str, direction: str) -> None:
    mappings = PROFILE_PATHS[profile]
    for local_name, remote_name in mappings:
        local = Path(local_name)
        remote = remote_uri(remote_name)
        if direction == "push":
            if not local.exists():
                print(f"skip missing local path: {local}")
                continue
            print(f"push {local} -> {remote}", flush=True)
            fs.put(str(local), remote, recursive=local.is_dir())
        else:
            local.parent.mkdir(parents=True, exist_ok=True)
            print(f"pull {remote} -> {local}", flush=True)
            fs.get(remote, str(local), recursive=True)
    if direction == "push":
        print("waiting for LucidLink sync", flush=True)
        fs.sync_all()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("push-profile", "pull-profile"):
        p = sub.add_parser(name)
        p.add_argument("profile", choices=sorted(PROFILE_PATHS))

    p = sub.add_parser("push")
    p.add_argument("local")
    p.add_argument("remote", help="path relative to LUCIDLINK_ROOT")

    p = sub.add_parser("pull")
    p.add_argument("remote", help="path relative to LUCIDLINK_ROOT")
    p.add_argument("local")

    p = sub.add_parser("list")
    p.add_argument("remote", nargs="?", default="", help="path relative to LUCIDLINK_ROOT")

    sub.add_parser("configuration")
    args = parser.parse_args()

    if args.command == "configuration":
        safe = {
            "workspace": os.environ.get("LUCIDLINK_WORKSPACE", ""),
            "filespace": os.environ.get("LUCIDLINK_FILESPACE", ""),
            "root": os.environ.get("LUCIDLINK_ROOT", DEFAULT_REMOTE_ROOT),
            "token_present": bool(os.environ.get("LUCIDLINK_SERVICE_ACCOUNT_TOKEN")),
            "profiles": PROFILE_PATHS,
        }
        print(json.dumps(safe, indent=2))
        return

    with open_fs() as fs:
        if args.command == "push-profile":
            transfer_profile(fs, args.profile, "push")
        elif args.command == "pull-profile":
            transfer_profile(fs, args.profile, "pull")
        elif args.command == "push":
            local = Path(args.local)
            if not local.exists():
                fail(f"local path does not exist: {local}")
            fs.put(str(local), remote_uri(args.remote), recursive=local.is_dir())
            fs.sync_all()
        elif args.command == "pull":
            local = Path(args.local)
            local.parent.mkdir(parents=True, exist_ok=True)
            fs.get(remote_uri(args.remote), str(local), recursive=True)
        elif args.command == "list":
            print(json.dumps(fs.ls(remote_uri(args.remote), detail=True), indent=2, default=str))


if __name__ == "__main__":
    main()
