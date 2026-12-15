"""Optional reference inputs used by the AS-INF workflows."""

from __future__ import annotations

import os

import comfy.model_management
import comfy.samplers
import folder_paths
import nodes
import torch


NONE = "[None — prompt-only mode]"
REFERENCE_MODES = [
    "Inspired — beside",
    "Balanced — partial alignment",
    "Balanced 75% — stronger alignment",
    "Balanced 75% — feathered",
    "Close — aligned",
    "Pixel-preserving — aligned + low denoise",
]
KREA_REFERENCE_POSITIONS = [
    "aligned (trained)",
    "balanced (75% overlap)",
    "feathered (75% shift)",
    "balanced (half overlap)",
    "beside (right of target)",
    "bag of features",
]


class OptionalReferenceImage(nodes.LoadImage):
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = [
            name
            for name in os.listdir(input_dir)
            if os.path.isfile(os.path.join(input_dir, name))
        ]
        files = folder_paths.filter_files_content_types(files, ["image"])
        return {
            "required": {
                "image": ([NONE, *sorted(files)], {"image_upload": True}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "mask", "has_reference")
    FUNCTION = "load_optional_image"
    CATEGORY = "AS-INF/inputs"
    DESCRIPTION = (
        "Select None for prompt-only generation, or select/upload an image to "
        "enable all reference-conditioned branches automatically."
    )

    def load_optional_image(self, image):
        if image == NONE:
            dtype = comfy.model_management.intermediate_dtype()
            device = comfy.model_management.intermediate_device()
            neutral = torch.full(
                (1, 64, 64, 3), 96.0 / 255.0, dtype=dtype, device=device
            )
            mask = torch.zeros((1, 64, 64), dtype=dtype, device=device)
            return neutral, mask, False

        loaded, mask = super().load_image(image)
        return loaded, mask, True

    @classmethod
    def VALIDATE_INPUTS(cls, image):
        if image == NONE:
            return True
        return super().VALIDATE_INPUTS(image)

    @classmethod
    def IS_CHANGED(cls, image):
        if image == NONE:
            return "prompt-only"
        return super().IS_CHANGED(image)


class OptionalReferenceCrop3x4(OptionalReferenceImage):
    """Optional image loader with a visually selected, fixed 3:4 crop.

    The browser extension stores the rectangle as normalized coordinates. The
    backend enforces 3:4 once more so API calls and hand-edited workflows cannot
    accidentally stretch or pad the reference.
    """

    @classmethod
    def INPUT_TYPES(cls):
        image_input = super().INPUT_TYPES()["required"]["image"]
        hidden_crop = {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.0001}
        hidden_size = {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.0001}
        return {
            "required": {
                "image": image_input,
                "crop_x": ("FLOAT", hidden_crop),
                "crop_y": ("FLOAT", hidden_crop),
                "crop_w": ("FLOAT", hidden_size),
                "crop_h": ("FLOAT", hidden_size),
            }
        }

    FUNCTION = "load_optional_crop"
    DESCRIPTION = (
        "Select None for prompt-only generation, or choose an image and move "
        "or zoom the fixed 3:4 crop rectangle. Crop coordinates stay hidden."
    )

    ASPECT_WIDTH = 3
    ASPECT_HEIGHT = 4
    NEUTRAL_WIDTH = 48
    NEUTRAL_HEIGHT = 64

    @classmethod
    def _crop_box(cls, width, height, crop_x, crop_y, crop_w, crop_h):
        x0 = max(0, min(width - 1, round(float(crop_x) * width)))
        y0 = max(0, min(height - 1, round(float(crop_y) * height)))
        x1 = max(x0 + 1, min(width, round((float(crop_x) + float(crop_w)) * width)))
        y1 = max(y0 + 1, min(height, round((float(crop_y) + float(crop_h)) * height)))

        # Select the largest exact-ratio integer rectangle inside the requested
        # area and keep it centered. This is crop-only: no padding or stretch.
        units = min(
            (x1 - x0) // cls.ASPECT_WIDTH,
            (y1 - y0) // cls.ASPECT_HEIGHT,
        )
        if units < 1:
            units = min(
                width // cls.ASPECT_WIDTH,
                height // cls.ASPECT_HEIGHT,
            )
            x0, y0, x1, y1 = 0, 0, width, height
        crop_width = cls.ASPECT_WIDTH * units
        crop_height = cls.ASPECT_HEIGHT * units
        left = x0 + ((x1 - x0) - crop_width) // 2
        top = y0 + ((y1 - y0) - crop_height) // 2
        return left, top, left + crop_width, top + crop_height

    @staticmethod
    def _crop_mask(mask, image_width, image_height, box):
        _, mask_height, mask_width = mask.shape
        left, top, right, bottom = box
        mx0 = max(0, min(mask_width - 1, round(left * mask_width / image_width)))
        my0 = max(0, min(mask_height - 1, round(top * mask_height / image_height)))
        mx1 = max(mx0 + 1, min(mask_width, round(right * mask_width / image_width)))
        my1 = max(my0 + 1, min(mask_height, round(bottom * mask_height / image_height)))
        return mask[:, my0:my1, mx0:mx1]

    def load_optional_crop(self, image, crop_x, crop_y, crop_w, crop_h):
        if image == NONE:
            dtype = comfy.model_management.intermediate_dtype()
            device = comfy.model_management.intermediate_device()
            neutral = torch.full(
                (1, self.NEUTRAL_HEIGHT, self.NEUTRAL_WIDTH, 3),
                96.0 / 255.0,
                dtype=dtype,
                device=device,
            )
            mask = torch.zeros(
                (1, self.NEUTRAL_HEIGHT, self.NEUTRAL_WIDTH),
                dtype=dtype,
                device=device,
            )
            return neutral, mask, False

        loaded, mask = nodes.LoadImage.load_image(self, image)
        _, height, width, _ = loaded.shape
        box = self._crop_box(width, height, crop_x, crop_y, crop_w, crop_h)
        left, top, right, bottom = box
        loaded = loaded[:, top:bottom, left:right, :]
        mask = self._crop_mask(mask, width, height, box)
        return loaded, mask, True

    @classmethod
    def VALIDATE_INPUTS(
        cls, image, crop_x=None, crop_y=None, crop_w=None, crop_h=None
    ):
        return super().VALIDATE_INPUTS(image)

    @classmethod
    def IS_CHANGED(cls, image, crop_x, crop_y, crop_w, crop_h):
        base = super().IS_CHANGED(image)
        return f"{base}|{crop_x!r},{crop_y!r},{crop_w!r},{crop_h!r}"


class OptionalReferenceCrop4x5(OptionalReferenceCrop3x4):
    """Optional image loader with a visually selected, fixed 4:5 crop."""

    ASPECT_WIDTH = 4
    ASPECT_HEIGHT = 5
    NEUTRAL_WIDTH = 64
    NEUTRAL_HEIGHT = 80
    DESCRIPTION = (
        "Select None for prompt-only generation, or choose an image and move "
        "or zoom the fixed 4:5 crop rectangle. Crop coordinates stay hidden."
    )


class OptionalReferenceCropSRGB4x5(OptionalReferenceCrop4x5):
    """Convert embedded RGB profiles to sRGB for the 4:5 lab workflow."""

    DESCRIPTION = (
        "Use an embedded colour profile on a single RGB JPEG or PNG. "
        "Untagged screenshots and prompt-only mode use the standard loader."
    )

    def load_optional_crop(self, image, crop_x, crop_y, crop_w, crop_h):
        if image != NONE:
            path = folder_paths.get_annotated_filepath(image)
            if os.path.splitext(path)[1].lower() in (".jpg", ".jpeg", ".png"):
                import io
                import numpy as np
                from PIL import Image, ImageOps

                with Image.open(path) as raw:
                    icc = raw.info.get("icc_profile")
                    # Some iPhone JPEGs expose a second MPO frame. Use only
                    # the primary SDR photo, never an auxiliary gain map.
                    still = raw.format == "MPO" or not getattr(raw, "is_animated", False)
                    if icc and raw.mode in ("RGB", "RGBA") and still:
                        from PIL import ImageCms

                        src = ImageOps.exif_transpose(raw)
                        box = self._crop_box(src.width, src.height, crop_x, crop_y, crop_w, crop_h)
                        roi = src.crop(box)
                        try:
                            rgb = ImageCms.profileToProfile(
                                roi.convert("RGB"), ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                ImageCms.createProfile("sRGB"),
                                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                            )
                        except (OSError, ValueError, ImageCms.PyCMSError) as exc:
                            raise ValueError(
                                "Could not read the embedded colour profile. Use the standard "
                                "crop node or export a colour-managed sRGB copy."
                            ) from exc
                        tensor = torch.from_numpy(np.array(rgb, dtype=np.float32) / 255.0)[None, ...]
                        if "A" in roi.getbands() or "transparency" in roi.info:
                            alpha = roi.convert("RGBA").getchannel("A")
                            mask = 1.0 - torch.from_numpy(np.array(alpha, dtype=np.float32) / 255.0)[None, ...]
                        else:
                            mask = torch.zeros((1, roi.height, roi.width), dtype=torch.float32)
                        dtype = comfy.model_management.intermediate_dtype()
                        device = comfy.model_management.intermediate_device()
                        return tensor.to(device=device, dtype=dtype), mask.to(device=device, dtype=dtype), True
        return super().load_optional_crop(image, crop_x, crop_y, crop_w, crop_h)


class LoraLoaderModelOnlyWithTrigger(nodes.LoraLoaderModelOnly):
    """Load a model-only LoRA and emit its activation text when enabled.

    Keeping the trigger output on the same node as the strength prevents the
    prompt and model state from drifting apart: strength zero produces an empty
    string, while any non-zero strength prefixes the configured activation text.
    """

    @classmethod
    def INPUT_TYPES(cls):
        inputs = nodes.LoraLoaderModelOnly.INPUT_TYPES()
        inputs["required"]["trigger_words"] = (
            "STRING",
            {
                "default": "",
                "multiline": True,
                "tooltip": (
                    "Prompt activation text emitted only while this LoRA has "
                    "a non-zero model strength."
                ),
            },
        )
        return inputs

    RETURN_TYPES = ("MODEL", "STRING")
    RETURN_NAMES = ("model", "active_trigger_words")
    FUNCTION = "load_lora_model_only_with_trigger"
    CATEGORY = "AS-INF/model"
    DESCRIPTION = (
        "Loads a model-only LoRA and emits its configured trigger words only "
        "when the LoRA strength is non-zero."
    )

    def load_lora_model_only_with_trigger(
        self, model, lora_name, strength_model, trigger_words
    ):
        loaded_model = super().load_lora_model_only(
            model, lora_name, strength_model
        )[0]
        active_trigger_words = (
            str(trigger_words).strip() if abs(float(strength_model)) > 1e-8 else ""
        )
        return loaded_model, active_trigger_words


class PrependLoraTriggers:
    """Prepend enabled LoRA activation text to a compiled image prompt."""

    @classmethod
    def INPUT_TYPES(cls):
        text = ("STRING", {"default": "", "multiline": True})
        return {
            "required": {
                "trigger_1": text,
                "trigger_2": text,
                "trigger_3": text,
                "prompt": text,
            },
            "optional": {"trigger_4": text},
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "prepend"
    CATEGORY = "AS-INF/text"
    DESCRIPTION = (
        "Prepends all non-empty conditional LoRA trigger strings to the final "
        "compiled prompt."
    )

    @staticmethod
    def prepend(trigger_1, trigger_2, trigger_3, prompt, trigger_4=""):
        parts = [
            str(value).strip()
            for value in (trigger_1, trigger_2, trigger_3, trigger_4, prompt)
            if str(value).strip()
        ]
        return ("\n\n".join(parts),)


class DefaultTextIfEmpty:
    """Replace a blank optional instruction with a stable internal sentinel.

    Ollama treats a literally empty user prompt as a request with no generation
    and can return an empty response without consulting the system prompt. This
    node keeps the visible user field optional while ensuring the downstream
    prompt-rewriter always receives a meaningful request.
    """

    FALLBACK = "No additional user modifications."

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"default": "", "multiline": True}),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "apply"
    CATEGORY = "AS-INF/text"
    DESCRIPTION = (
        "Passes non-empty optional tweaks through unchanged; converts blank "
        "input to an internal no-modifications sentinel."
    )

    @classmethod
    def apply(cls, text):
        value = str(text).strip()
        return (value if value else cls.FALLBACK,)


class SamplerSettings:
    """Expose sampling and batch controls used by the synchronized passes.

    The rgthree KSampler Config node also exposes an SDXL refiner split point.
    This workflow has no refiner stage, so keeping that setting visible was
    misleading. This compact equivalent intentionally exposes only values that
    are consumed by the workflow.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "steps": (
                    "INT",
                    {"default": 12, "min": 1, "max": 10000, "step": 1},
                ),
                "cfg": (
                    "FLOAT",
                    {"default": 1.3, "min": 0.0, "max": 100.0, "step": 0.1},
                ),
                "sampler_name": (comfy.samplers.KSampler.SAMPLERS,),
                "scheduler": (comfy.samplers.KSampler.SCHEDULERS,),
                "batch_size": (
                    "INT",
                    {"default": 1, "min": 1, "max": 16, "step": 1},
                ),
            }
        }

    RETURN_TYPES = (
        "INT",
        "FLOAT",
        comfy.samplers.KSampler.SAMPLERS,
        comfy.samplers.KSampler.SCHEDULERS,
        "INT",
    )
    RETURN_NAMES = ("STEPS", "CFG", "SAMPLER", "SCHEDULER", "BATCH_SIZE")
    FUNCTION = "settings"
    CATEGORY = "AS-INF/sampling"
    DESCRIPTION = "Shared sampler and latent-batch settings with no unused refiner control."

    @staticmethod
    def settings(steps, cfg, sampler_name, scheduler, batch_size):
        return steps, cfg, sampler_name, scheduler, batch_size


class ReferenceBehavior:
    """Resolve one user-facing reference mode into the Krea sampling controls.

    Inspired, Balanced, and Close generate a fresh latent; their difference is
    the Krea reference's positional placement. Pixel-preserving starts from
    the encoded source and uses low denoise. Prompt-only mode always falls
    back to ordinary generation from the empty latent.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "empty_latent": ("LATENT",),
                "reference_latent": ("LATENT",),
                "has_reference": ("BOOLEAN",),
                "mode": (REFERENCE_MODES, {"default": REFERENCE_MODES[1]}),
                "reference_strength": (
                    "FLOAT",
                    {"default": 2.0, "min": 0.0, "max": 1000.0, "step": 0.05},
                ),
            }
        }

    RETURN_TYPES = ("LATENT", KREA_REFERENCE_POSITIONS, "FLOAT", "FLOAT")
    RETURN_NAMES = (
        "latent_image",
        "ref_position",
        "denoise",
        "effective_reference_strength",
    )
    FUNCTION = "resolve"
    CATEGORY = "AS-INF/sampling"
    DESCRIPTION = (
        "Inspired puts the reference beside the target; Balanced shifts it for "
        "50% or 75% spatial overlap; Close fully aligns it; Pixel-preserving "
        "also starts from the reference latent at denoise 0.25."
    )

    @staticmethod
    def resolve(
        empty_latent, reference_latent, has_reference, mode, reference_strength
    ):
        strength = max(0.0, float(reference_strength))
        if not bool(has_reference):
            return empty_latent, "beside (right of target)", 1.0, 1.0
        if mode == "Balanced — partial alignment":
            return empty_latent, "balanced (half overlap)", 1.0, strength
        if mode == "Balanced 75% — stronger alignment":
            return empty_latent, "balanced (75% overlap)", 1.0, strength
        if mode == "Balanced 75% — feathered":
            return empty_latent, "feathered (75% shift)", 1.0, strength
        if mode == "Close — aligned":
            return empty_latent, "aligned (trained)", 1.0, strength
        if mode == "Pixel-preserving — aligned + low denoise":
            return reference_latent, "aligned (trained)", 0.25, strength
        return empty_latent, "beside (right of target)", 1.0, strength


class SelectIdentityReference:
    """Choose one identity view for Krea2's single subject-reference slot.

    Krea2 General Edit accepts one scene image and one subject image. Sending
    several face images as independent subjects commonly creates twins or a
    collage, so this node keeps a small angle bank visible while forwarding
    exactly one image to the edit model.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "front": ("IMAGE",),
                "three_quarter_left": ("IMAGE",),
                "three_quarter_right": ("IMAGE",),
                "selected_view": (
                    ["front", "three-quarter left", "three-quarter right"],
                    {"default": "front"},
                ),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("identity_image",)
    FUNCTION = "select"
    CATEGORY = "AS-INF/image"
    DESCRIPTION = (
        "Selects one identity photo from three angle references. Use the view "
        "closest to the pose in the scene inspiration."
    )

    @staticmethod
    def select(front, three_quarter_left, three_quarter_right, selected_view):
        images = {
            "front": front,
            "three-quarter left": three_quarter_left,
            "three-quarter right": three_quarter_right,
        }
        return (images[selected_view],)


class SaturationAdjust:
    """Adjust global image saturation with an exact opt-out path.

    ComfyUI images use floating-point RGB in BHWC layout. Interpolating from
    luminance at 0.0 through the source at 1.0 gives a predictable saturation
    control without changing image dimensions, geometry, or alpha state.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "enabled": ("BOOLEAN", {"default": True}),
                "saturation": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.0,
                        "max": 3.0,
                        "step": 0.05,
                        "tooltip": (
                            "0.0 is grayscale, 1.0 preserves the input, and "
                            "values above 1.0 increase saturation."
                        ),
                    },
                ),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "adjust"
    CATEGORY = "AS-INF/image"
    DESCRIPTION = (
        "Adjusts global RGB saturation after generation. Disabled is an exact "
        "bypass; 0 is grayscale, 1 is neutral, and values above 1 increase color."
    )

    @staticmethod
    def adjust(image, enabled, saturation):
        amount = float(saturation)
        if not bool(enabled) or abs(amount - 1.0) <= 1e-8:
            return (image,)
        weights = image.new_tensor((0.299, 0.587, 0.114))
        luminance = (image[..., :3] * weights).sum(dim=-1, keepdim=True)
        adjusted_rgb = luminance + (image[..., :3] - luminance) * amount
        if image.shape[-1] > 3:
            adjusted = torch.cat((adjusted_rgb, image[..., 3:]), dim=-1)
        else:
            adjusted = adjusted_rgb
        return (adjusted.clamp(0.0, 1.0),)


NODE_CLASS_MAPPINGS = {
    "ASInfOptionalReferenceImage": OptionalReferenceImage,
    "ASInfOptionalReferenceCrop3x4": OptionalReferenceCrop3x4,
    "ASInfOptionalReferenceCrop4x5": OptionalReferenceCrop4x5,
    "ASInfOptionalReferenceCropSRGB4x5": OptionalReferenceCropSRGB4x5,
    "ASInfLoraLoaderModelOnlyWithTrigger": LoraLoaderModelOnlyWithTrigger,
    "ASInfPrependLoraTriggers": PrependLoraTriggers,
    "ASInfDefaultTextIfEmpty": DefaultTextIfEmpty,
    "ASInfSamplerSettings": SamplerSettings,
    "ASInfReferenceBehavior": ReferenceBehavior,
    "ASInfSelectIdentityReference": SelectIdentityReference,
    "ASInfSaturationAdjust": SaturationAdjust,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "ASInfOptionalReferenceImage": "Optional Reference Image",
    "ASInfOptionalReferenceCrop3x4": "Optional Reference + Fixed 3:4 Crop",
    "ASInfOptionalReferenceCrop4x5": "Optional Reference + Fixed 4:5 Crop",
    "ASInfOptionalReferenceCropSRGB4x5": "AlexLab · Optional reference + 4:5 crop in sRGB",
    "ASInfLoraLoaderModelOnlyWithTrigger": "LoRA Loader + Conditional Trigger",
    "ASInfPrependLoraTriggers": "Prepend Active LoRA Triggers",
    "ASInfDefaultTextIfEmpty": "Optional Text · Blank Is No Changes",
    "ASInfSamplerSettings": "Sampler Settings",
    "ASInfReferenceBehavior": "Reference Behavior · Inspired / Seamless Balanced 50% / Seamless Balanced 75% / Close / Pixel-preserving",
    "ASInfSelectIdentityReference": "Select Identity Reference",
    "ASInfSaturationAdjust": "Saturation Adjustment",
}

WEB_DIRECTORY = "./web"
