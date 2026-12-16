"""An experimental initial-noise condition for stills.

Reference idea: Cohen, Abramovich and Shamir, arXiv:2605.00548.
The original implementation targets SDXL. Here the VAE reference is first
mapped to the sampler's own latent convention. The spatial mask uses the
actual Fourier bins so conjugate pairs always move together.
"""


def low_band(noise, target, fraction, gain):
    """Replace a fraction of spatial bins per channel, preserving the rest."""
    import torch

    if not 0 <= fraction <= .25 or not 0 <= gain <= .5:
        raise ValueError("Check fraction and gain")
    if noise.shape != target.shape or noise.ndim not in {4, 5}:
        raise ValueError("The reference and generated latent grids must match")
    if noise.ndim == 5 and noise.shape[2] != 1:
        raise ValueError("Use a still photo")
    if not noise.is_floating_point() or not target.is_floating_point():
        raise ValueError("Expected floating point latent data")
    if fraction == 0:
        return noise
    h, w = noise.shape[-2:]
    if h < 2 or w < 2:
        raise ValueError("Latent grid too small")
    z, ref = (a.detach().to(device="cpu", dtype=torch.float32) for a in (noise, target))
    if not torch.isfinite(ref).all() or not torch.isfinite(z).all():
        raise ValueError("Invalid reference or noise")
    y = torch.fft.fftfreq(h, device="cpu")
    x = torch.fft.fftfreq(w, device="cpu")
    radius2 = y[:, None].square() + x[None, :].square()
    # The boundary can be tied. Take the whole ring rather than half a pair.
    count = max(1, round(h*w*fraction))
    selected = radius2 <= torch.kthvalue(radius2.flatten(), count).values
    mixed = torch.where(selected, torch.fft.fft2(ref)*gain, torch.fft.fft2(z))
    return torch.fft.ifft2(mixed).real.contiguous().to(noise)


class _InitialNoise:
    def __init__(self, base, signal, fraction, gain):
        self.base = base
        self.seed = base.seed
        self.signal = signal
        self.fraction = fraction
        self.gain = gain

    def generate_noise(self, input_latent):
        original = self.base.generate_noise(input_latent)
        return low_band(original, self.signal, self.fraction, self.gain)


class ColourNoise:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "noise": ("NOISE",), "model": ("MODEL",), "reference": ("LATENT",),
            "fraction": ("FLOAT", {"default": .015, "min": 0., "max": .25, "step": .001}),
            "gain": ("FLOAT", {"default": .05, "min": 0., "max": .5, "step": .005}),
        }}

    RETURN_TYPES = ("NOISE",)
    FUNCTION = "apply"
    CATEGORY = "AlexLab"
    DESCRIPTION = ("Experimental initial noise for one Krea 2 frame. Fraction zero bypasses. "
                   "Gain zero removes the selected frequencies. Neither changes the denoise schedule.")

    def apply(self, noise, model, reference, fraction, gain):
        if fraction == 0:
            return (noise,)
        fmt = model.get_model_object("latent_format")
        x = reference["samples"].detach().float().cpu()
        if x.ndim == 4:
            x = x.unsqueeze(2)
        if fmt.latent_dimensions != 3 or fmt.latent_channels != 16 or x.shape[:3] != (1, 16, 1):
            raise ValueError("Expected a single 16-channel Krea 2 still")
        return (_InitialNoise(noise, fmt.process_in(x), fraction, gain),)
