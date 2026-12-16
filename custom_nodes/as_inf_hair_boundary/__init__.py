"""Restrict a generated head mask when two people's hair touches in a crowd.

This optional node supplies a binary manual_mask input to ASInfKeepScene.
No image synthesis, resampling of the output, or downloads occur here.
"""
from importlib import import_module
from pathlib import Path

import cv2 as cv
import numpy as np


def score(net, image, box):
    """Use the verified six-class parser on the same crop as Heads.segment."""
    h, w = image.shape[:2]
    cx, cy, bw, bh = box
    xa, xb = max(0, round(cx - 2.15 * bh)), min(w, round(cx + 2.15 * bh))
    ya, yb = max(0, round(cy - 1.42 * bh)), min(h, round(cy + 2.88 * bh))
    patch = cv.resize(image[ya:yb, xa:xb, ::-1], (256, 256), interpolation=cv.INTER_LINEAR)
    net.setInput(patch[None].astype(np.float32) / 255.)
    logits = net.forward()[0]
    if logits.shape != (256, 256, 6) or not np.isfinite(logits).all():
        raise ValueError("Check the six-class parser")
    p = np.exp(logits - logits.max(axis=-1, keepdims=True))
    p /= p.sum(axis=-1, keepdims=True)
    p = cv.resize(p, (xb - xa, yb - ya), interpolation=cv.INTER_LINEAR)
    yy, xx = np.ogrid[ya:yb, xa:xb]
    dx, dy = (xx - cx) / bw, (yy - cy) / bh
    near = (np.abs(dx) < .79) & (np.abs(dy) < .56)
    head = p[:, :, 1] + p[:, :, 3] + p[:, :, 5] * near
    head[(dx / .43) ** 2 + (dy / .42) ** 2 < 1] = 1.
    result = np.zeros((h, w), np.float32)
    result[ya:yb, xa:xb] = head
    return result


def near_head(mask, confidence, box, method):
    """Test two limits on the existing mask. Never extend the original."""
    cx, cy, bw, bh = box
    if method not in ("near", "guard"):
        raise ValueError("Choose near or guard")
    if (mask.ndim != 2 or mask.shape != confidence.shape or
            not np.isfinite(confidence).all() or not np.isfinite(box).all() or
            min(bw, bh) <= 0 or not 0 <= round(cx) < mask.shape[1] or
            not 0 <= round(cy) < mask.shape[0]):
        raise ValueError("Invalid head mask, probability map or coordinates")
    raw = (mask > 0).astype(np.uint8)
    _, labels = cv.connectedComponents(raw & (confidence > .60).astype(np.uint8))
    central = labels[round(cy), round(cx)]
    if not central:
        raise ValueError("No reliable face centre. Use a manual mask.")
    r = max(1, round(.08 * bw))
    disk = cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    core = (labels == central).astype(np.uint8)
    supported = raw & cv.dilate(core, disk)
    if method == "near":
        out = supported
    else:
        # Keep ends of long hair, narrow strands and fine edges. Limit the
        # intervention to a sizeable, disconnected, side-by-side region.
        _, parts, stats, centres = cv.connectedComponentsWithStats(raw - supported)
        out = raw.copy()
        for i in range(1, len(stats)):
            x, y = centres[i]
            if (stats[i, cv.CC_STAT_AREA] >= .10 * bw * bh and
                    abs(x - cx) > .84 * bw and abs(y - cy) < 1.20 * bh):
                out[parts == i] = 0
    if out.sum() < .75 * bw * bh:
        raise ValueError("Too little hair and face coverage. Use a manual mask.")
    return out


class GuardHead:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "scene": ("IMAGE",), "edited": ("IMAGE",),
            "method": (["guard", "near"],)
        }}

    RETURN_TYPES = ("MASK",)
    RETURN_NAMES = ("head_mask",)
    FUNCTION = "apply"
    CATEGORY = "AlexLab"
    DESCRIPTION = ("Check for other people's hair touching the main subject. "
                   "Inspect the mask, especially where hair overlaps.")

    def apply(self, scene, edited, method):
        import folder_paths
        import nodes
        import torch
        keep_scene = nodes.NODE_CLASS_MAPPINGS.get("ASInfKeepScene")
        if keep_scene is None:
            raise RuntimeError("Enable as_inf_scene_lock")
        keep = import_module(".keep", package=import_module(keep_scene.__module__).__package__)
        if not (scene.ndim == edited.ndim == 4 and scene.shape[-1] == edited.shape[-1] == 3):
            raise ValueError("Supply RGB images as scene and edit")
        n = max(len(scene), len(edited))
        if not n or any(len(x) not in (1, n) for x in (scene, edited)):
            raise ValueError("Match batches or supply one shared input")
        parser = keep.Heads(Path(folder_paths.models_dir) / "alexlab")

        def bgr(tensor):
            rgb = tensor.detach().cpu().float().numpy()
            if not np.isfinite(rgb).all():
                raise ValueError("Check for invalid image values")
            return np.ascontiguousarray((rgb.clip(0, 1) * 255).round().astype(np.uint8)[:, :, ::-1])

        def single(image, box):
            mask = parser.segment(image, box)
            confidence = score(parser.net, image, box)
            return near_head(mask, confidence, box, method)

        masks = []
        for i in range(n):
            first = bgr(scene[i % len(scene)])
            second = keep.fit_edit(first, bgr(edited[i % len(edited)]))
            a = parser.locate(first)
            b = parser.locate(second, a)
            union = single(first, a) | single(second, b)
            masks.append(torch.from_numpy(union.astype(np.float32)))
        return (torch.stack(masks),)


NODE_CLASS_MAPPINGS = {"ASInfGuardHead": GuardHead}
NODE_DISPLAY_NAME_MAPPINGS = {"ASInfGuardHead": "AlexLab · Check hair in a crowd"}
