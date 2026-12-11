#!/usr/bin/env python3
"""Run a resumable 100-configuration, three-seed Krea2 settings sweep.

This consumes an API-format graph captured from a successful ComfyUI history
entry. It fixes the image/reference/prompt inputs, varies generation controls,
and records configuration, runtime, output path, and objective pixel metrics.
"""

from __future__ import annotations

import copy
import itertools
import json
import os
import random
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image


BASE_URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188")
OUTPUT_ROOT = Path(
    os.environ.get(
        "SWEEP_OUTPUT_ROOT",
        "/workspace/ComfyUI/output/Krea2SettingsSweep_100x3_red_dress",
    )
)
MAX_RUNTIME_SECONDS = int(os.environ.get("MAX_RUNTIME_SECONDS", str(5 * 60 * 60)))
SEEDS = [27012026, 13042024, 31102025]
MATRIX_SEED = 20261211


def get_json(path: str) -> dict:
    with urllib.request.urlopen(BASE_URL + path, timeout=30) as response:
        return json.load(response)


def post_json(path: str, payload: dict) -> dict:
    request = urllib.request.Request(
        BASE_URL + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def latest_corrected_graph(history: dict) -> tuple[dict, str]:
    items = list(history.items())
    for _, item in reversed(items):
        graph = item.get("prompt", [None, None, {}])[2]
        prefix = graph.get("39", {}).get("inputs", {}).get("filename_prefix", "")
        outputs = item.get("outputs", {})
        final_text = outputs.get("29", {}).get("text", [])
        if "compiler_fix_original_request" in prefix and final_text:
            return copy.deepcopy(graph), final_text[0]
    raise RuntimeError("Corrected compiler validation graph was not found in history")


def build_matrix() -> list[dict]:
    samplers = [
        "lcm",
        "euler",
        "res_2s",
        "res_multistep",
        "dpmpp_2m",
        "dpmpp_2m_sde_gpu",
        "heunpp2",
        "deis",
        "uni_pc",
        "ipndm",
    ]
    schedulers = ["simple", "sgm_uniform", "beta", "normal", "karras"]
    modes = [
        "Inspired — beside",
        "Balanced — partial alignment",
        "Balanced 75% — stronger alignment",
        "Close — aligned",
        "Pixel-preserving — aligned + low denoise",
    ]

    baseline = {
        "sampler": "lcm",
        "scheduler": "simple",
        "steps": 10,
        "cfg": 1.0,
        "reference_mode": "Balanced 75% — stronger alignment",
        "reference_strength": 2.0,
        "feather_width": 0.25,
        "general_edit_strength": 1.0,
        "famegrid_strength": 0.5,
        "realism_strength": 0.5,
        "knp_strength": 1.0,
        "alex_finish": True,
        "preservation_strength": 2.0,
        "identity_strength": 3.0,
        "color_match": 0.35,
        "saturation": 1.0,
    }

    configs: list[dict] = [baseline]
    # Controlled one-variable anchors around the saved baseline.
    for sampler in samplers:
        item = baseline | {"sampler": sampler}
        configs.append(item)
    for scheduler in schedulers:
        configs.append(baseline | {"scheduler": scheduler})
    for mode in modes:
        configs.append(baseline | {"reference_mode": mode})
    for strength in [0.5, 1.0, 1.5, 2.5]:
        configs.append(baseline | {"reference_strength": strength})
    for steps in [6, 14, 20]:
        configs.append(baseline | {"steps": steps})
    for cfg in [0.8, 1.3, 1.6]:
        configs.append(baseline | {"cfg": cfg})
    configs.extend(
        [
            baseline | {"alex_finish": False},
            baseline | {"color_match": 0.0},
            baseline | {"famegrid_strength": 0.0},
            baseline | {"realism_strength": 0.0},
            baseline | {"knp_strength": 0.0},
            baseline | {"general_edit_strength": 0.75},
            baseline | {"general_edit_strength": 1.25},
        ]
    )

    # Remove anchors that collapse back to the baseline (for example LCM/simple)
    # so all 100 saved setting sets are genuinely distinct.
    unique_configs: list[dict] = []
    unique_keys: set[str] = set()
    for item in configs:
        encoded = json.dumps(item, sort_keys=True, ensure_ascii=False)
        if encoded not in unique_keys:
            unique_keys.add(encoded)
            unique_configs.append(item)
    configs = unique_configs

    rng = random.Random(MATRIX_SEED)
    choices = {
        "sampler": samplers,
        "scheduler": schedulers,
        "steps": [6, 10, 14, 20],
        "cfg": [0.8, 1.0, 1.3, 1.6],
        "reference_mode": modes,
        "reference_strength": [0.5, 1.0, 1.5, 2.0, 2.5],
        "feather_width": [0.1, 0.25, 0.5],
        "general_edit_strength": [0.75, 1.0, 1.25],
        "famegrid_strength": [0.0, 0.3, 0.5, 0.7],
        "realism_strength": [0.0, 0.3, 0.5, 0.7],
        "knp_strength": [0.0, 0.5, 1.0],
        "alex_finish": [False, False, True],
        "preservation_strength": [1.5, 2.0, 3.0],
        "identity_strength": [2.0, 3.0, 4.0],
        "color_match": [0.0, 0.2, 0.35, 0.5],
        "saturation": [0.9, 1.0, 1.1],
    }

    def key(item: dict) -> str:
        return json.dumps(item, sort_keys=True, ensure_ascii=False)

    seen = {key(item) for item in configs}
    while len(configs) < 100:
        item = {name: rng.choice(values) for name, values in choices.items()}
        item["feather_width"] = 0.25
        encoded = key(item)
        if encoded not in seen:
            seen.add(encoded)
            configs.append(item)

    configs = configs[:100]
    for index, item in enumerate(configs, 1):
        item["config_id"] = index
    return configs


def output_file(config_id: int, seed: int) -> Path:
    folder = OUTPUT_ROOT / f"config_{config_id:03d}"
    matches = sorted(folder.glob(f"seed_{seed}_*.png"))
    return matches[-1] if matches else folder / f"seed_{seed}_00001_.png"


def objective_metrics(path: Path) -> dict:
    image = Image.open(path).convert("RGB")
    rgb = np.asarray(image, dtype=np.uint8)
    height, width = rgb.shape[:2]
    gray = rgb.astype(np.float32).mean(axis=2)
    edge = max(4, min(width, height) // 200)
    border = np.concatenate(
        [
            rgb[:edge].reshape(-1, 3),
            rgb[-edge:].reshape(-1, 3),
            rgb[:, :edge].reshape(-1, 3),
            rgb[:, -edge:].reshape(-1, 3),
        ]
    )
    black_border_fraction = float(np.mean(np.max(border, axis=1) < 12))
    dark_clip_fraction = float(np.mean(np.max(rgb, axis=2) < 4))
    light_clip_fraction = float(np.mean(np.min(rgb, axis=2) > 251))

    vdiff = np.abs(np.diff(gray, axis=1)).mean(axis=0)
    hdiff = np.abs(np.diff(gray, axis=0)).mean(axis=1)

    def robust_peak(values: np.ndarray) -> tuple[float, int]:
        median = float(np.median(values))
        mad = float(np.median(np.abs(values - median))) + 1e-6
        index = int(np.argmax(values))
        return float((values[index] - median) / (1.4826 * mad)), index

    vertical_seam_score, vertical_seam_x = robust_peak(vdiff)
    horizontal_seam_score, horizontal_seam_y = robust_peak(hdiff)

    y0, y1 = int(height * 0.30), int(height * 0.92)
    x0, x1 = int(width * 0.22), int(width * 0.78)
    roi = Image.fromarray(rgb[y0:y1, x0:x1]).convert("HSV")
    hsv = np.asarray(roi, dtype=np.uint8)
    hue, saturation, value = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    chromatic = (saturation > 65) & (value > 30)
    red = chromatic & ((hue < 15) | (hue > 240))
    green = chromatic & (hue >= 45) & (hue <= 110)
    red_fraction = float(np.mean(red))
    green_fraction = float(np.mean(green))

    flags = []
    if (width, height) != (1280, 1600):
        flags.append("unexpected_dimensions")
    if path.stat().st_size < 100_000:
        flags.append("suspiciously_small_file")
    if black_border_fraction > 0.05:
        flags.append("black_border")
    if dark_clip_fraction > 0.12:
        flags.append("heavy_shadow_clipping")
    if light_clip_fraction > 0.12:
        flags.append("heavy_highlight_clipping")
    if vertical_seam_score > 10:
        flags.append("possible_vertical_seam")
    if horizontal_seam_score > 10:
        flags.append("possible_horizontal_seam")

    return {
        "width": width,
        "height": height,
        "file_bytes": path.stat().st_size,
        "black_border_fraction": black_border_fraction,
        "dark_clip_fraction": dark_clip_fraction,
        "light_clip_fraction": light_clip_fraction,
        "vertical_seam_score": vertical_seam_score,
        "vertical_seam_x": vertical_seam_x,
        "horizontal_seam_score": horizontal_seam_score,
        "horizontal_seam_y": horizontal_seam_y,
        "center_roi_red_fraction": red_fraction,
        "center_roi_green_fraction": green_fraction,
        "artifact_flags": flags,
    }


def configure_graph(base_graph: dict, final_prompt: str, config: dict, seed: int) -> dict:
    graph = copy.deepcopy(base_graph)
    # Avoid re-running Qwen/Ollama and avoid comparison/Instagram duplicate saves.
    for output_node in ["3", "25", "29", "41"]:
        graph.pop(output_node, None)

    prompt = final_prompt
    if config["famegrid_strength"] <= 0:
        prompt = prompt.removeprefix("famegrid\n\n")
    elif not prompt.startswith("famegrid"):
        prompt = "famegrid\n\n" + prompt
    graph["32"]["inputs"]["prompt"] = prompt

    graph["4"]["inputs"].update(
        {
            "steps": config["steps"],
            "cfg": config["cfg"],
            "sampler_name": config["sampler"],
            "scheduler": config["scheduler"],
            "batch_size": 1,
        }
    )
    graph["5"]["inputs"]["value"] = seed
    graph["6"]["inputs"]["strength_model"] = config["general_edit_strength"]
    graph["7"]["inputs"]["strength_model"] = config["famegrid_strength"]
    graph["8"]["inputs"]["strength_model"] = config["realism_strength"]
    graph["62"]["inputs"]["strength_model"] = config["knp_strength"]
    graph["56"]["inputs"]["value"] = config["alex_finish"]
    graph["58"]["inputs"]["value"] = config["preservation_strength"]
    graph["59"]["inputs"]["value"] = config["identity_strength"]
    graph["60"]["inputs"]["value"] = config["reference_strength"]
    graph["61"]["inputs"]["mode"] = config["reference_mode"]
    graph["63"]["inputs"]["value"] = config["feather_width"]
    graph["64"]["inputs"]["value"] = config["color_match"]
    graph["67"]["inputs"]["value"] = True
    graph["68"]["inputs"]["value"] = config["saturation"]
    graph["39"]["inputs"]["filename_prefix"] = (
        "Krea2SettingsSweep_100x3_red_dress/"
        f"config_{config['config_id']:03d}/seed_{seed}"
    )
    return graph


def update_progress(
    started: float,
    completed: int,
    failures: int,
    total: int,
    current: dict | None,
    initial_completed: int = 0,
) -> None:
    elapsed = time.time() - started
    session_completed = completed - initial_completed
    average = elapsed / session_completed if session_completed else None
    eta = average * (total - completed) if average else None
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "state": "running",
        "completed_images": completed,
        "completed_configurations": completed // len(SEEDS),
        "total_images": total,
        "total_configurations": 100,
        "failures": failures,
        "elapsed_seconds": elapsed,
        "initial_completed_images": initial_completed,
        "session_completed_images": session_completed,
        "average_seconds_per_completed_image": average,
        "estimated_remaining_seconds": eta,
        "current": current,
        "max_runtime_seconds": MAX_RUNTIME_SECONDS,
    }
    (OUTPUT_ROOT / "progress.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))


def main() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    matrix_path = OUTPUT_ROOT / "settings_matrix.json"
    if matrix_path.exists():
        saved_matrix = json.loads(matrix_path.read_text())
        matrix = saved_matrix["configs"]
        seeds = saved_matrix["seeds"]
        if seeds != SEEDS:
            raise RuntimeError(f"saved seed list differs from expected seeds: {seeds!r}")
    else:
        matrix = build_matrix()
        matrix_path.write_text(
            json.dumps({"seeds": SEEDS, "configs": matrix}, indent=2, ensure_ascii=False)
        )

    # ComfyUI history is held in memory and disappears with the pod. Prefer a
    # successful history entry when available, but make resumes reproducible
    # from the graph and compiled prompt persisted beside the sweep outputs.
    graph_cache = OUTPUT_ROOT / "base_api_prompt.json"
    prompt_cache = OUTPUT_ROOT / "fixed_compiled_prompt.txt"
    try:
        history = get_json("/history")
        base_graph, final_prompt = latest_corrected_graph(history)
        graph_cache.write_text(json.dumps(base_graph, indent=2, ensure_ascii=False))
        prompt_cache.write_text(final_prompt)
    except RuntimeError:
        if not graph_cache.exists() or not prompt_cache.exists():
            raise
        base_graph = json.loads(graph_cache.read_text())
        final_prompt = prompt_cache.read_text()

    manifest_path = OUTPUT_ROOT / "manifest.jsonl"
    completed_keys = set()
    if manifest_path.exists():
        for line in manifest_path.read_text().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("status") == "success":
                completed_keys.add((row["config_id"], row["seed"]))

    started = time.time()
    completed = len(completed_keys)
    initial_completed = completed
    failures = 0
    total = len(matrix) * len(SEEDS)
    update_progress(started, completed, failures, total, None, initial_completed)

    for config, seed in itertools.product(matrix, SEEDS):
        key = (config["config_id"], seed)
        if key in completed_keys and output_file(*key).exists():
            continue
        if time.time() - started >= MAX_RUNTIME_SECONDS:
            progress = json.loads((OUTPUT_ROOT / "progress.json").read_text())
            progress["state"] = "stopped_at_runtime_safety_ceiling"
            progress["updated_at"] = datetime.now(timezone.utc).isoformat()
            (OUTPUT_ROOT / "progress.json").write_text(json.dumps(progress, indent=2))
            print("SAFETY_CEILING", json.dumps(progress), flush=True)
            return

        current = {"config_id": config["config_id"], "seed": seed}
        update_progress(started, completed, failures, total, current, initial_completed)
        graph = configure_graph(base_graph, final_prompt, config, seed)
        run_started = time.time()
        row = {
            "config_id": config["config_id"],
            "seed": seed,
            "settings": config,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            response = post_json(
                "/prompt",
                {"prompt": graph, "client_id": "as-inf-krea2-settings-sweep"},
            )
            prompt_id = response["prompt_id"]
            row["prompt_id"] = prompt_id
            for _ in range(900):
                time.sleep(2)
                result = get_json("/history/" + prompt_id)
                if prompt_id not in result:
                    continue
                item = result[prompt_id]
                status = item.get("status", {}).get("status_str", "unknown")
                if status != "success":
                    raise RuntimeError(json.dumps(item.get("status", {})))
                saved = []
                for image in item.get("outputs", {}).get("39", {}).get("images", []):
                    saved.append(
                        Path("/workspace/ComfyUI/output")
                        / image.get("subfolder", "")
                        / image["filename"]
                    )
                if not saved:
                    raise RuntimeError("SaveImage node 39 returned no output")
                path = saved[-1]
                row.update(
                    {
                        "status": "success",
                        "finished_at": datetime.now(timezone.utc).isoformat(),
                        "runtime_seconds": time.time() - run_started,
                        "output": str(path),
                        "metrics": objective_metrics(path),
                    }
                )
                completed += 1
                completed_keys.add(key)
                break
            else:
                raise TimeoutError("render did not finish in 30 minutes")
        except Exception as exc:
            failures += 1
            row.update(
                {
                    "status": "failure",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                    "runtime_seconds": time.time() - run_started,
                    "error": repr(exc),
                }
            )

        with manifest_path.open("a") as manifest:
            manifest.write(json.dumps(row, ensure_ascii=False) + "\n")
        update_progress(started, completed, failures, total, current, initial_completed)
        progress = json.loads((OUTPUT_ROOT / "progress.json").read_text())
        print(
            "PROGRESS",
            f"{completed}/{total}",
            "configs", f"{completed // len(SEEDS)}/100",
            "failures", failures,
            "last_seconds", round(row["runtime_seconds"], 2),
            "eta_seconds", round(progress.get("estimated_remaining_seconds") or 0),
            flush=True,
        )

    progress = json.loads((OUTPUT_ROOT / "progress.json").read_text())
    progress["state"] = "complete"
    progress["updated_at"] = datetime.now(timezone.utc).isoformat()
    progress["current"] = None
    (OUTPUT_ROOT / "progress.json").write_text(json.dumps(progress, indent=2))
    print("COMPLETE", json.dumps(progress), flush=True)


if __name__ == "__main__":
    main()
