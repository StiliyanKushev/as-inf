"""Stage the tested, isolated Krea block steering node before starting ComfyUI.

Only the named package is created. Existing files are verified in place. A
local copy of the exact four upstream files can replace network access.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

import steer_probe as probe


def prepare(core, local=None):
    custom = core.resolve() / "custom_nodes"
    target = custom / "alexlab_steer"
    if not custom.is_dir() or custom.is_symlink() or target.is_symlink():
        raise ValueError("Check isolated ComfyUI custom_nodes directory")
    base = f"https://raw.githubusercontent.com/Atlas3DSS/ComfyUI-Krea2-Steer/{probe.REV}/"
    with tempfile.TemporaryDirectory(dir=custom) as tmp:
        stage = Path(tmp)
        for name,(size,_) in probe.FILES.items():
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if local or target.exists():
                source = probe.checked(name, target if target.exists() else local)
                dest.write_bytes(source.read_bytes())
            else:
                subprocess.run(["curl", "--disable", "-fsS", "--proto", "=https",
                                "--max-time", "60", "--max-filesize", str(size),
                                "-o", str(dest), base+name], check=True)
            probe.checked(name, stage)
        adapter = Path(probe.__file__).read_bytes()
        (stage/"__init__.py").write_bytes(adapter)
        if target.exists():
            if (target/"__init__.py").read_bytes() != adapter:
                raise ValueError("Another version is installed")
            for p in target.rglob("*"):
                if p.is_symlink() or (p.is_file() and "__pycache__" not in p.parts
                                      and not (stage/p.relative_to(target)).is_file()):
                    raise ValueError(f"Unexpected file in test extension: {p.name}")
        else:
            stage.rename(target)
    return target, hashlib.sha256(adapter).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    print(*prepare(args.core,args.local),probe.REV)


if __name__ == "__main__":
    main()
