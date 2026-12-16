"""Download selected publicly licensed iPhone captures for local measurements.

The originals stay separate from the references used to generate pictures.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlparse


def records(check_iso=False,*,people=False,shadows=False):
    if sum((check_iso,people,shadows))>1:
        raise ValueError("Choose one camera control group")
    name=("camera_shadows.json" if shadows else "camera_people.json" if people
          else "check_iso.json" if check_iso else "camera_controls.json")
    return json.loads(Path(__file__).with_name(name).read_text())


def target(root, item):
    if not re.fullmatch(r"(beach|plaza|stairs|low|high|snapshot|shade)-\d\d",item["id"]):
        raise ValueError("Invalid local label")
    url=urlparse(item["url"])
    ext=Path(url.path).suffix.lower()
    if (url.scheme!="https" or url.netloc!="upload.wikimedia.org"
            or not url.path.startswith("/wikipedia/commons/") or ext not in (".jpg",".jpeg",".png")):
        raise ValueError(item["url"])
    name=root / (item["id"]+ext)
    if name.is_symlink() or name.with_suffix(".part").is_symlink():
        raise ValueError("Refusing to overwrite a link")
    return name


def verified(path, item):
    if path.stat().st_size != item["size"]:
        raise ValueError(f"{path} file size changed")
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha1").hexdigest()!=item["sha"]:
            raise ValueError(f"{path} does not match the Commons SHA-1")
    return path


def fetch(root,item):
    path=target(root,item)
    if path.exists():
        return verified(path,item)
    part=path.with_suffix(".part")
    if part.exists():
        raise FileExistsError(f"Check previous partial download {part}")
    agent="AlexLabResearch/1.0 (Wikimedia Commons metadata study; project https://github.com/StiliyanKushev/as-inf)"
    try:
        job=subprocess.run(["curl","--disable","--proto","=https","--max-filesize",str(item["size"]),
                            "--silent","--show-error","--fail","--connect-timeout","10","--max-time","80",
                            "--user-agent",agent,"--output",str(part),"--write-out","%{http_code}",item["url"]],
                           capture_output=True,text=True)
        if job.stdout.strip()=="429":
            raise RuntimeError("Server requested a pause. Ending this pass.")
        if job.returncode:
            raise OSError(f"{item['id']} HTTP {job.stdout} ({job.returncode})")
        verified(part,item)
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)
        time.sleep(1.65)
    return path


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--verify-only",action="store_true")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--check-iso",action="store_true",help="Use the second group from different creators")
    group.add_argument("--people",action="store_true",help="Use the separate portrait comparison group")
    group.add_argument("--shadows",action="store_true",help="Use the separate daylight and shade comparison group")
    args=p.parse_args()
    args.folder.mkdir(exist_ok=True,parents=True)
    failed=[]
    for item in records(args.check_iso,people=args.people,shadows=args.shadows):
        try:
            path=(verified(target(args.folder,item),item) if args.verify_only else fetch(args.folder,item))
            print("Verified",path.name,flush=True)
        except (ValueError,OSError) as exc:
            failed.append(item["id"])
            print(str(exc),flush=True)
    if failed:
        raise SystemExit(f"Could not verify {failed}")
