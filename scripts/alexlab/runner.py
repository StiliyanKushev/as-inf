"""Finite, serial ComfyUI experiments. No pod or billing credentials required."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    tmp.replace(path)


def graph_from_ui(workflow):
    """Export the AS-INF workflow using its named controls and actual link sources.

    This is specific to these checked-in, flat workflows. Never infer converted
    widget positions by zipping visible controls with all input sockets.
    """
    graph = {}
    links = {link[0]: link[1:5] for link in workflow["links"]}
    if len(links) != len(workflow["links"]):
        raise ValueError("Duplicate link id")
    nodes = {n["id"]: n for n in workflow["nodes"]}
    if len(nodes) != len(workflow["nodes"]):
        raise ValueError("Duplicate node id")
    for n in nodes.values():
        typ = n["type"]
        if typ in ("Note", "MarkdownNote"):
            continue
        if n.get("mode", 0):
            raise ValueError(f"Unsupported node mode for {n['id']}")
        values = n.get("widgets_values", [])
        fields = dict(n.get("widgets_values_named", {}))
        if typ == "LoadImage":
            fields = {"image": values[0]}
        elif typ == "ASInfSelectIdentityReference":
            fields = {"selected_view": values[0]}
        elif values and not fields:
            raise ValueError(f"Missing widget names for {typ}")
        for key in ["control_after_generate", "upload", "🔄 Reconnect", "rgthree_comparer"]:
            fields.pop(key, None)
        for index, inp in enumerate(n.get("inputs", [])):
            if inp.get("link") is None:
                continue
            link = inp["link"]
            source, port, dest, slot = links[link]
            if (dest, slot) != (n["id"], index) or link not in nodes[source]["outputs"][port]["links"]:
                raise ValueError(f"Inconsistent link {link} at node {n['id']}, slot {index}")
            fields[inp["name"]] = [str(source), port]
        graph[str(n["id"])] = {"class_type": typ, "inputs": fields}
    return graph


def prune(graph, outputs):
    """Save only required ancestors. This also keeps unused LLM branches out of PNGs."""
    live = set()
    todo = list(outputs)
    while todo:
        key = todo.pop()
        if key in live:
            continue
        live.add(key)
        for item in graph[key]["inputs"].values():
            if isinstance(item, list) and len(item) == 2 and isinstance(item[0], str):
                todo.append(item[0])
    return {k: v for k, v in graph.items() if k in live}


def check_name(text):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", text):
        raise ValueError(f"Unsafe name {text!r}")
    return text


def stage_graph(graph, rel, stages, extra=()):
    graph = dict(graph)
    if not stages and not extra:
        raise ValueError("A case needs a saved image or text result")
    for token in rel.split("/"):
        check_name(token)
    outputs = list(extra)
    keys = {}
    for idx, (name, source) in enumerate(stages.items(), 801):
        key = str(idx)
        if key in graph:
            raise ValueError(f"Save node collision at {key}")
        keys[key] = check_name(name)
        graph[key] = {"class_type": "SaveImage", "inputs": {
            "images": source, "filename_prefix": f"{rel}/{name}"
        }}
        outputs.append(key)
    return prune(graph, outputs), keys


class Session:
    def __init__(self, base_url, output, folder, batch, limit, seconds, *, cooldown=0):
        self.base = base_url.rstrip("/")
        self.output = Path(output).resolve()
        self.rel = Path(check_name(folder)) / check_name(batch)
        self.root = self.output / self.rel
        if not self.root.resolve().is_relative_to(self.output):
            raise ValueError("Batch must be a child of the configured output directory")
        if limit < 1 or seconds < 1:
            raise ValueError("Use a positive case limit and time budget")
        self.root.mkdir(parents=True, exist_ok=True)
        self.limit = limit
        if not isinstance(cooldown,int) or cooldown < 0:
            raise ValueError("Cooldown must be a nonnegative number of seconds")
        self.cooldown = cooldown
        self.ready_at = 0.
        self.stop_at = time.monotonic() + seconds
        self.count = 0

    def request(self, route, payload=None):
        data = None if payload is None else json.dumps(payload, allow_nan=False).encode()
        request = urllib.request.Request(self.base + route, data=data,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60) as f:
                return json.load(f)
        except urllib.error.HTTPError as error:
            msg = error.read().decode(errors="replace")
            raise RuntimeError(f"HTTP {error.code} {route}: {msg[:2000]}") from error

    def done(self, target, digest):
        path = target / "result.json"
        if not path.exists():
            return False
        previous = json.loads(path.read_text())
        if digest != previous["graph_sha256"]:
            raise ValueError(f"{target.name} changed. Choose a new case or batch name.")
        if previous.get("status") != "success" or not (previous.get("files") or previous.get("text")):
            raise ValueError(f"Unfinished result in {target}")
        if not all((target / x["file"]).resolve().parent == target and
                   (target / x["file"]).is_file() and sha(target / x["file"]) == x["sha256"]
                   for x in previous["files"].values()):
            raise IOError(f"Missing or changed images in {target}")
        return True

    def run(self, case, graph, stages, params, extra=()):
        case = check_name(case)
        folder = self.rel / case
        target = self.output / folder
        if target.resolve() != target:
            raise ValueError(f"Refusing a linked case path {target}")
        graph, keys = stage_graph(graph, folder.as_posix(), stages, extra)
        digest = hashlib.sha256(json.dumps(graph, sort_keys=True, allow_nan=False).encode()).hexdigest()
        if self.done(target, digest):
            print("verified", case, flush=True)
            return
        if self.cooldown and self.count and self.count < self.limit:
            remaining = self.ready_at - time.monotonic()
            if remaining > 0 and self.ready_at < self.stop_at:
                print(utc(),"Cooling down for",round(remaining),"seconds",flush=True)
                time.sleep(remaining)
            elif remaining > 0:
                raise SystemExit("Cooldown would exceed the batch time budget")
        if self.count >= self.limit or time.monotonic() >= self.stop_at:
            raise SystemExit("Stopped before submitting another case at the configured batch limit")
        if (target / "pending.json").exists():
            raise SystemExit(f"Review pending.json for {case} before resubmitting")
        queue = self.request("/queue")
        if queue.get("queue_pending") or queue.get("queue_running"):
            raise SystemExit("ComfyUI is busy, keeping the queue free for the operator.")
        save_json(target / "prompt.json", graph)
        started = time.monotonic()
        result = dict(case=case, params=params, graph_sha256=digest, started=utc())
        response = self.request("/prompt", {"prompt": graph, "client_id": "alex-lab-" + digest[:12]})
        prompt_id = response["prompt_id"]
        result["prompt_id"] = prompt_id
        self.count += 1
        save_json(target / "pending.json", result)
        if response.get("node_errors"):
            print("node validation", str(response["node_errors"])[:800], flush=True)
        print(utc(), "started", case, prompt_id, flush=True)
        self.collect(target, keys, result, extra)
        self.ready_at = time.monotonic() + self.cooldown

    def recover(self, case, prompt_id, params):
        """Recover a specifically identified request from this ComfyUI's live history."""
        target = self.root / check_name(case)
        graph = json.loads((target / "prompt.json").read_text())
        history = self.request("/history/" + check_name(prompt_id))[prompt_id]
        if history["prompt"][2] != graph:
            raise ValueError(f"{case} does not match the live job")
        digest = hashlib.sha256(json.dumps(graph, sort_keys=True, allow_nan=False).encode()).hexdigest()
        if self.done(target, digest):
            return
        times = [d["timestamp"] for event, d in history["status"]["messages"]
                 if event == "execution_start"]
        keys = {k: v["inputs"]["filename_prefix"].split("/")[-1] for k, v in graph.items()
                if v["class_type"] == "SaveImage"}
        start = datetime.fromtimestamp(times[0] / 1000, tz=timezone.utc)
        result = dict(case=case, params=params, graph_sha256=digest, started=start.isoformat(),
                      prompt_id=prompt_id, recovered=True)
        previews = tuple(k for k,v in graph.items() if v["class_type"]=="PreviewAny")
        self.collect(target, keys, result, previews)

    def collect(self, target, keys, result, extra):
        case, prompt_id = result["case"], result["prompt_id"]
        started = time.monotonic()
        while True:
            time.sleep(1.0)
            history = self.request("/history/" + prompt_id).get(prompt_id)
            if history:
                break
            if time.monotonic() - started > 1200:
                raise TimeoutError(f"Review ComfyUI for {prompt_id} before continuing")
        status = history.get("status", {})
        result["status"] = status.get("status_str")
        messages = status.get("messages", [])
        end = next((d.get("timestamp") for event, d in messages if event == "execution_success"), None)
        finished = datetime.fromtimestamp(end / 1000, tz=timezone.utc) if end else datetime.now(timezone.utc)
        result["seconds"] = round((finished - datetime.fromisoformat(result["started"])).total_seconds(), 2)
        result["finished"] = finished.isoformat()
        result["cached"] = [node for tag, info in messages if tag == "execution_cached"
                            for node in info.get("nodes", [])]
        if result["status"] != "success" or not status.get("completed"):
            result["errors"] = [{k: d.get(k) for k in ("node_id", "node_type", "exception_type",
                                                        "exception_message", "traceback")}
                                for tag, d in messages if tag == "execution_error"]
            save_json(target / "failed.json", result)
            (target / "pending.json").unlink(missing_ok=True)
            raise RuntimeError(str(result.get("errors"))[:1600])
        files = {}
        for node, name in keys.items():
            items = history["outputs"].get(node, {}).get("images", [])
            if len(items) != 1 or items[0]["type"] != "output":
                raise RuntimeError(f"Expected one saved image for {name}, got {items}")
            item = items[0]
            actual = (self.output / item["subfolder"] / item["filename"]).resolve()
            if actual.parent != target or not actual.is_file():
                raise RuntimeError(f"Unexpected output path {actual}")
            files[name] = dict(file=actual.name, sha256=sha(actual), bytes=actual.stat().st_size)
        result["files"] = files
        for key in extra:
            if "text" in history["outputs"].get(key, {}):
                result.setdefault("text", {})[key] = history["outputs"][key]["text"]
        if not files and not result.get("text"):
            raise RuntimeError("The workflow returned neither images nor text")
        save_json(target / "result.json", result)
        (target / "pending.json").unlink(missing_ok=True)
        print(utc(), "saved", case, result["seconds"], list(files), flush=True)
