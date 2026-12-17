"""An optional earlier release for parts of the scene chosen in Mask Editor.

The reference loader returns a mask in the same 4:5 crop as the RGB pixels.
A selected patch is white there, but black on the long-branch latent mask.
"""
from __future__ import annotations


class SceneRegions:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "painted": ("MASK",),
            "has_reference": ("BOOLEAN", {"forceInput": True}),
            "release_step": ("INT", {"forceInput": True}),
            "width": ("INT", {"forceInput": True}),
            "height": ("INT", {"forceInput": True}),
            "earlier_by": ("INT", {"default": 0, "min": 0, "max": 2, "step": 1}),
        }}

    RETURN_TYPES = ("BOOLEAN", "INT", "MASK", "STRING")
    RETURN_NAMES = ("use_selection", "early_step", "keep_longer", "note")
    CATEGORY = "AlexLab"
    FUNCTION = "prepare"
    DESCRIPTION = (
        "Right-click Scene and open Mask Editor. Mark the parts that can change sooner. "
        "Set earlier_by to 2 for three guided steps there and five elsewhere. "
        "Zero ignores the mask. Only the marked part inside the crop counts."
    )

    def prepare(self, painted, has_reference, release_step, width, height, earlier_by):
        import torch
        import torch.nn.functional as F

        if (type(has_reference) is not bool or not all(type(v) is int for v in
                (release_step, width, height, earlier_by)) or
                not 1 <= release_step <= 7 or not 0 <= earlier_by <= 2 or
                width not in (1024, 1088, 1152, 1280) or 4 * height != 5 * width):
            raise ValueError("Check scene size and guidance steps.")
        size = (height // 8, width // 8)
        keep = torch.ones((1, *size), dtype=torch.float32, device="cpu")
        step = max(1, release_step - earlier_by)
        inactive = (False, step, keep)
        if not has_reference:
            return (*inactive, "Text only. No scene guidance.")
        if earlier_by == 0:
            return (*inactive, f"Photo for {release_step}/8 steps across the frame.")
        if release_step == 1:
            return (*inactive, "Only one guided step. Increase the photo steps to use a selection.")
        if (painted.ndim != 3 or painted.shape[0] != 1 or min(painted.shape[1:]) < 1):
            raise ValueError("Use a single photo and its cropped mask.")
        weight = painted.detach().to(device="cpu", dtype=torch.float32)
        if not torch.isfinite(weight).all() or weight.min() < 0 or weight.max() > 1:
            raise ValueError("Invalid mask. Reopen the original photo in Mask Editor.")
        # One value per Krea cell. Binarise coverage to avoid translucent joins.
        selected = F.interpolate(weight[:, None], size=size, mode="area")[:, 0] >= .5
        count = int(selected.sum())
        if not count:
            return (*inactive, "No marks inside crop. Use Mask Editor or make the brush larger.")
        if count == selected.numel():
            raise ValueError("Entire crop marked. Lower photo steps to change the whole scene.")
        keep[selected] = 0.
        note = (f"Photo for {step}/8 steps inside the marks and {release_step}/8 elsewhere. "
                f"Selected {count / selected.numel():.1%} of the frame.")
        return True, step, keep, note


NODE_CLASS_MAPPINGS = {"ASInfSceneRegions": SceneRegions}
NODE_DISPLAY_NAME_MAPPINGS = {"ASInfSceneRegions": "AlexLab · Release painted areas sooner"}
