"""Private, read-only adapter for the two published Krea 2 directions.

Install in an isolated research server with prepare_steer.py. The optional
upstream MIT module and data are pinned. Training, exporting and reading
arbitrary user files are deliberately outside this comparison.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REV = "5710e6267926bb6a92cd5db525aa2fb781283a91"
FILES = {
    "LICENSE": (1088, "6e140e37baf9f42ac76533c3aaf2df241eeff40ad87da46fe3cf8e1f46fdeed6"),
    "steer.py": (12098, "ca6045a9a845698a16c0fb6588b005f134ef3ea92a80f2f6050425f9aab48625"),
    "directions/krea2-turbo-blur.safetensors": (
        5505592, "a6b14dd5b80ec8e72b966a6d0f3eae3503bd792c72084c2c6f845027abb271f7"),
    "directions/krea2-turbo-detail.safetensors": (
        5505632, "d9a4fc036d8966a0db58ccfce9b60afd9211a2eb0b9405ab587a3adcb2bd4313"),
}


def checked(file, root=ROOT):
    length, digest = FILES[file]
    path = root / file
    if (path.is_symlink() or not path.resolve().is_relative_to(root.resolve()) or
            path.stat().st_size != length or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
        raise ValueError(f"Unexpected Krea direction file {file}")
    return path


class StudyKreaSteer:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "model": ("MODEL",),
            "direction": (["blur", "detail"],),
            "strength": ("FLOAT", {"default": 0., "min": -1., "max": 1., "step": .05}),
            "window": (["all", "last_two", "first_six"],),
        }}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "apply"
    CATEGORY = "AlexLab/experiments"

    def apply(self, model, direction, strength, window):
        import comfy.patcher_extension
        from safetensors.torch import load_file
        checked("steer.py")
        from . import steer

        low, high = {"all": (0., 1.), "last_two": (0., .6), "first_six": (.6, 1.)}[window]
        net = model.model.diffusion_model
        if not hasattr(net, "txtfusion") or not hasattr(net, "txtmlp") or len(net.blocks) != 28:
            raise ValueError("This test uses Krea 2 Turbo")
        if direction not in ("blur", "detail") or not math.isfinite(strength) or abs(strength) > 1:
            raise ValueError("Unknown direction or strength")
        data = load_file(checked(f"directions/krea2-turbo-{direction}.safetensors"), device="cpu")
        if data["image"].shape != (8,28,6144) or data["sigmas"].shape != (8,):
            raise ValueError("Unexpected steering vector dimensions")
        if not strength:
            return (model,)
        out = model.clone()
        wrapper = steer.image_steerer(data["image"], data["sigmas"], strength, 0, 27, high, low)
        out.add_wrapper_with_key(comfy.patcher_extension.WrappersMP.DIFFUSION_MODEL,
                                 steer.WRAPPER_KEY, wrapper)
        return (out,)


NODE_CLASS_MAPPINGS = {"AlexLabKreaSteer": StudyKreaSteer}
