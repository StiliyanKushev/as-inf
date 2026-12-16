"""Diagnostic ComfyUI node for the private lab server only.

Reports hashes of input tensors, without writing or returning their values.
Install as custom_nodes/alexlab_fingerprint/__init__.py to run replay_trial.
"""
import hashlib
import json


def fingerprint(tensor):
    import torch

    if not torch.is_tensor(tensor) or tensor.layout != torch.strided:
        raise ValueError("Expected a dense tensor")
    if tensor.numel()*tensor.element_size() > 192*2**20:
        raise ValueError("Tensor exceeds the audit limit")
    value = tensor.detach().cpu().contiguous().view(torch.uint8).numpy()
    return dict(shape=list(tensor.shape), dtype=str(tensor.dtype),
                digest=hashlib.sha256(memoryview(value)).hexdigest())


class TraceTake:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "crop": ("IMAGE",), "depth": ("IMAGE",), "resized": ("IMAGE",),
            "control": ("LATENT",), "positive": ("CONDITIONING",),
            "sample": ("LATENT",), "decoded": ("IMAGE",),
        }}

    RETURN_TYPES = ()
    FUNCTION = "measure"
    OUTPUT_NODE = True
    CATEGORY = "AlexLab/diagnostic"

    def measure(self, crop, depth, resized, control, positive, sample, decoded):
        if len(positive) != 1:
            raise ValueError("Expected a single conditioning slot")
        layers = {"crop": crop, "depth": depth, "resized": resized,
                  "control": control["samples"], "positive": positive[0][0],
                  "sample": sample["samples"], "decoded": decoded}
        values = {k: fingerprint(v) for k, v in layers.items()}
        return {"ui": {"text": [json.dumps(values, sort_keys=True)]}, "result": ()}


NODE_CLASS_MAPPINGS = {"AlexLabTraceTake": TraceTake}
