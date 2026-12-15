"""Start a private ComfyUI server only inside a verified, memory-limited scope.

The caller launches a foreground process with systemd-run --user --scope.
This helper does not create services, install files or change machine settings.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import runpy
import sys

GIB=1<<30


def verify_scope(scope: Path, pid: int, available_kib: int):
    def value(key):
        return int((scope/key).read_text().strip())
    if not scope.name.startswith("alexlab-") or scope.suffix!=".scope":
        raise RuntimeError("Use a separate alexlab-*.scope")
    if str(pid) not in (scope/"cgroup.procs").read_text().split():
        raise RuntimeError("The server is outside the requested scope")
    peak=value("memory.max")
    high=value("memory.high")
    if not 0<high<peak<=24*GIB or value("memory.swap.max")!=0:
        raise RuntimeError("Check memory.high, memory.max (at most 24 GiB) and zero swap")
    if value("memory.oom.group")!=1:
        raise RuntimeError("Use OOMPolicy=kill for this private server scope")
    if available_kib*1024<peak+15*GIB:
        raise RuntimeError("Insufficient free headroom for the desktop")
    return peak,high


def ram_available():
    return int(next(l for l in Path("/proc/meminfo").read_text().splitlines()
                    if l.startswith("MemAvailable:")).split()[1])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope-path",type=Path,required=True)
    parser.add_argument("--core",type=Path,required=True)
    parser.add_argument("--check-only",action="store_true")
    parser.add_argument("flags",nargs=argparse.REMAINDER)
    args=parser.parse_args()
    scope=args.scope_path.resolve(strict=True)
    peak,high=verify_scope(scope,os.getpid(),ram_available())
    print("Guard",scope.name,"pid",os.getpid(),"high",high//GIB,"max",peak//GIB,
          "GiB, swap disabled for the server",flush=True)
    core=args.core.resolve(strict=True)
    os.chdir(core)
    sys.path.insert(0,str(core))
    # A cgroup namespace can report a relative path outside the container.
    # Make the lab server use the same verified limit when deciding what to cache.
    import comfy.system_memory as system_memory
    if system_memory.cgroup_memory_limit()!=peak:
        system_memory._cgroup_dirs=[str(scope)]
    if system_memory.cgroup_memory_limit()!=peak:
        raise RuntimeError("ComfyUI could not read its memory cap")
    if args.check_only:
        return
    if not args.flags or args.flags[0]!="--":
        parser.error("Pass additional main.py flags after --")
    if any(v.split("=",1)[0] in ("--listen","--reserve-vram","--vram-headroom") for v in args.flags[1:]):
        parser.error("Use this launcher with its built-in local interface and VRAM reserves")
    sys.argv=["main.py","--disable-pinned-memory","--disable-async-offload",
              "--fast-disk","--reserve-vram","2.5","--vram-headroom","2.5",
              "--offline","--disable-auto-launch",
              "--listen","127.0.0.1",*args.flags[1:]]
    runpy.run_path("main.py",run_name="__main__")


if __name__=="__main__":
    main()
