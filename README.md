# AS-INF ComfyUI / RunPod environment

Portable deployment files for the current Krea 2 and FLUX.2 reference workflows.
For the current snapshot experiments, start with [Alex Light](scripts/alexlab/README.md#open-alex-light).
It saves the first scene, the portrait edit and the lighter finish separately.
[Take Two](scripts/alexlab/README.md#open-alex-take-two) lets the background change sooner where you paint.
[Alex Shade](scripts/alexlab/README.md#open-alex-shade) also saves a fourth lighting comparison and can keep General Edit active after releasing the photo.
See the [paired findings](scripts/alexlab/FINDINGS.md) and [source register](scripts/alexlab/sources.json).
The repository contains workflows, pinned plugin revisions, integrity manifests,
and scripts for recovering the existing RunPod network volume or provisioning a
new one.

The five private/custom LoRAs required by the saved workflows are stored with
Git LFS. The public BFS task LoRA is downloaded from its official Hugging Face
repository and verified by SHA-256. Six canonical synthetic persona head views
are stored with Git LFS. Large base-model weights, routine generated images,
API keys, and SSH private keys are intentionally excluded from Git. Curated
earlier benchmark outputs are retained under `research-results/` through Git
LFS. The newer AlexLab photo comparisons, browser captures, local test
images and review notes stay in the private study directory. A checkout
restores the workflow and experiments. It does not contain that private gallery.

The repository also contains a reproducible FLUX.2 Klein 9B persona-LoRA
training package under [`training/`](training/README.md), including the 30-image
synthetic dataset in Git LFS, its captions, a high-memory-GPU AI Toolkit config,
and persistent RunPod install/run scripts. The selected step-1500 identity
checkpoint for the fictional Alex Sparks persona is stored through Git LFS as
`models/loras/alexsparks.safetensors`; its trained trigger is `vexa_person`.

The `research/realism-native-4k` branch also contains a reproducible FLUX 3
native-4K candidate. It generates at 3072×4096 and center-crops to 3024×4032;
there is no resize or upscale stage. See
[`docs/FLUX3_EXPERIMENT_LOG_2026-10-28.md`](docs/FLUX3_EXPERIMENT_LOG_2026-10-28.md)
for measured H200 results and the remaining controlled tests.

The current cross-model recommendation is documented in
[`docs/INSTAGRAM_REALISM_MODEL_WORKFLOW_RESEARCH_2026-10-28.md`](docs/INSTAGRAM_REALISM_MODEL_WORKFLOW_RESEARCH_2026-10-28.md).
It compares the October 2026 frontier models and specifies a blind benchmark for
GPT Image 2.5 Sunburst, Nano Banana 2.1, FLUX 3 Klein Base, and one challenger.

The first public-workflow benchmark is complete. See
[`docs/THREE_WAY_INSTAGRAM_BENCHMARK_2026-10-28.md`](docs/THREE_WAY_INSTAGRAM_BENCHMARK_2026-10-28.md)
for 18 measured Anuxq, Ananya, and Krea2 runs. Krea2 General Edit is the current
identity-first recommendation at a true 1280×1600 native render; Anuxq remains
the better casual-phone baseline.

The measured Krea2 winner is now available as a full Kurva Maker-style workflow:
[`workflows/final-kurva-maker-krea2.json`](workflows/final-kurva-maker-krea2.json).
It preserves the large workflow's control panel and prompt automation while
replacing the FLUX backend with Krea 2 Turbo, General Edit V2, FameGrid, Realism
Engine, and FameGrid Color Finish. Install its pinned runtime and public model
files with `scripts/install-krea2-production-stack.sh` after the normal volume
bootstrap. The native render is 1280×1600; the 1080×1350 file is a separate
Instagram delivery resize.

For Alex identity, use
[`workflows/final-kurva-maker-krea2-scene-identity.json`](workflows/final-kurva-maker-krea2-scene-identity.json).
It separates the scene inspiration from an Alex identity bank and sends one
selected identity angle as General Edit V2's only visual conditioning image.
The scene reference is converted to a written environment/style brief, so its
foreground person cannot override Alex. Live tests showed that feeding the
scene and several face references directly to Krea created identity leakage,
duplicate women, and collages.

The backup-first Alex experiment is
[`workflows/final-kurva-maker-krea2-prealex-alex-finish.json`](workflows/final-kurva-maker-krea2-prealex-alex-finish.json).

The experimental smooth-overlap variant is
[`workflows/final-kurva-maker-krea2-prealex-alex-finish-feathered.json`](workflows/final-kurva-maker-krea2-prealex-alex-finish-feathered.json).
It keeps the original 75% overlap mode available and adds **Balanced 75% —
feathered**. Its exposed blend-width control ramps the quarter-canvas positional
shift with smoothstep instead of introducing it at one hard boundary. `0.25` is
the starting value; `0` reproduces the original hard shift for direct A/B tests.
Its prompt compiler treats background focus as pixel-controlled. Automatic
reference prose cannot request shallow depth of field or bokeh, preventing
ordinary distance softness from being amplified into portrait-mode blur. Real
source softness can still pass through image conditioning, while prompt-only
generation defaults to ordinary phone-camera deep focus unless the user request
explicitly asks for blur.
The same workflow has an optional final reference color match. Its default
Reinhard Lab strength of `0.35` gently transfers global hue, saturation,
luminance, and contrast after FameGrid Color Finish; `0` disables it, and the
stage is bypassed when no scene reference is selected.
An independent final saturation stage is also exposed in Advanced Settings.
Its enable toggle is an exact bypass; `1.0` is neutral, values below `1.0` mute
color, and values above `1.0` increase saturation.
It preserves the strong original pre-Alex single-reference generation as the
first pass, then performs a separate conservative identity substitution using
the finished photograph and one selected Alex portrait. In the measured
1280×1600 test, preservation strength 3.0 and identity strength 2.0 changed a
clearly brunette subject into Alex while retaining the source expression,
clothing, pose, hands, lighting, focus, framing, and staircase. The second pass
is optional and can be disabled to expose the untouched backup result.

That workflow also exposes `KNP_v4.3_EXP.safetensors` (Civitai model version
`3147117`, file `3027612`) as LoRA 4. Its default strength is `1.0`; the
publisher's examples use strengths up to `2.0`. The file is not redistributed
by this repository. The installer uses Civitai when `CIVITAI_API_TOKEN` is
available and otherwise uses a pinned public Hugging Face mirror containing
the identical artifact. It verifies SHA-256
`6ec564e04eed317ae24093b4907004ac59a7c528d19d025bb41b4d719c4d16ec`.

The Balanced 50% and Balanced 75% controls use the original partial-overlap
placement. Balanced 50% shifts the complete reference grid by half the target
width; Balanced 75% shifts it by one quarter, retaining about 75% spatial
overlap. This produced the preferred amount of scene regeneration in testing.

## Reconstructible deployment

| Setting | Value |
|---|---|
| GPU | Selected per session; H100 80 GB is the economical test default |
| Container image | `runpod/comfyui:1.3.3-comfyuiv0.30.0-cuda13.0` |
| Region | Select when creating the replacement network volume |
| Network volume | The previous volume was deleted; create a new 200–300 GB volume |
| Network-volume mount | `/workspace` |
| Ports | `8188/http,22/tcp` |
| Main persona workflow | `final-kurva-maker-krea2-prealex-alex-finish-feathered.json` |
| ComfyUI | Pinned by the Krea installer to commit `4845e7a3ffc48a6961f15824239e9042cc7d4ad1` |
| Prompt model | `0xIbra/supergemma4-26b-uncensored-gguf-v2:Q4_K_M` |

## Create a pod for a network volume

Install and configure `runpodctl` on the machine you are using. Keep the API key
out of the repository and shell history:

```bash
read -rsp "RunPod API key: " key; echo
runpodctl config --apiKey "$key"
unset key
```

Create an H100 attached to the replacement volume. Its region must match the
volume exactly:

```bash
NETWORK_VOLUME_ID='NEW_VOLUME_ID' DATA_CENTER_ID='VOLUME_REGION' \
  ./scripts/create-gpu-pod.sh
```

Select another GPU without changing the script:

```bash
GPU_ID='NVIDIA B200' POD_NAME='final-kurva-maker-b200' \
NETWORK_VOLUME_ID='NEW_VOLUME_ID' DATA_CENTER_ID='VOLUME_REGION' \
  ./scripts/create-gpu-pod.sh
```

When `runpodctl pod get POD_ID` reports an SSH host and port, recover the saved
environment:

```bash
./scripts/recover-over-ssh.sh root@POD_IP SSH_PORT ~/.runpod/ssh/runpodctl-ssh-key
```

Once the new volume has been rebuilt, this recovery command reuses its complete
ComfyUI installation, models, plugins, and Ollama model. Open
`https://POD_ID-8188.proxy.runpod.net` after it finishes.

## New empty network volume

For a new volume, clone the latest production branch inside `/workspace`, then
run the unified restore:

```bash
git clone --branch research/realism-native-4k \
  https://github.com/StiliyanKushev/as-inf.git /workspace/as-inf
/workspace/as-inf/scripts/restore-new-volume.sh
```

The restore pins ComfyUI and every custom node, applies the balanced/feathered
Krea patch, installs Python packages, downloads all public FLUX and Krea model
files, downloads Qwen3-VL, installs Ollama, pulls the exact SuperGemma model,
and restores the five private workflow LoRAs and persona references from Git
LFS. Every downloaded model with a fixed artifact is checked by SHA-256.

## Workflows

- `final-kurva-maker-krea2-prealex-alex-finish.json` — the proven pre-Alex
  single-reference workflow followed by an optional restrained Alex identity
  pass. This is the preferred experiment when the backup's scene quality is
  more important than solving scene and identity in the same diffusion pass.
  It uses preservation 3.0, Alex identity 2.0, and an aligned first-pass image.
  A full-resolution before/after proof is in
  `research-results/krea2-prealex-alex-finish/`.

- `final-kurva-maker-krea2-alex-direct-scene.json` — preferred Krea 2 workflow when a scene reference should remain recognizably close without copying its exact layout. The full 4:5 scene supplies pose, clothing, camera character, lighting, crowd density, and materials; a separate Alex portrait controls the foreground identity. A default-on second pass transfers source expression and accessories such as glasses. It automatically falls back to Alex-only generation when no scene is selected.

- `final-kurva-maker-krea2.json` — Krea 2 Turbo production candidate with the
  same optional-reference control panel, SuperGemma/Qwen prompt pipeline,
  advanced seed/sampler/batch controls, three LoRA slots, and before/after
  slider as the largest FLUX workflow. Reference mode uses the measured Krea2
  General Edit stack; prompt-only mode bypasses the edit patch. It does not load
  the FLUX-trained Alex LoRA.

- `final-kurva-maker-krea2-scene-identity.json` — recommended Krea2 Alex
  workflow. Upload one scene inspiration, keep the three Alex identity views,
  and select the face angle closest to the source pose. It generates natively
  at 1280×1600 and saves a separate 1080×1350 Instagram copy.

- `research-flux3-native-4k.json` — research candidate using FLUX 3 Klein Base
  BF16, the official Qwen3.5 prompt upsampler, Qwen3-VL, and three Alex identity
  references. Its current quality preset is 50 steps, CFG 3.5, Euler/simple. It
  performs a real 3072×4096 diffusion pass and crops to exact 3024×4032 without
  resampling. The Base result was the cleanest native-4K test, although it was
  softer and took about 8.5 minutes on an H200.

- `final-kurva-maker-reference-spatial-face-lora.json` — Alex Sparks persona
  workflow. It performs a no-identity scout pass, detects the face, then repeats
  the full-canvas render from the same seed with `alexsparks.safetensors`
  spatially conditioned inside the softened face mask. This avoids a separately
  rendered crop being pasted back with mismatched lighting or texture. Its
  Advanced settings expose a true latent `Batch Size`; MediaPipe creates a
  separate face mask and the save node writes a separate 3024×4032 file for
  every batch item. Batch size 1 remains the default because a B200 test at
  batch size 2 showed essentially unchanged per-image throughput.

- `final-kurva-maker-reference.json` — main 4K portrait flow with one optional
  reference selector. Choosing an image enables Qwen3-VL analysis and image
  conditioning; choosing `None` skips both. Both modes use two-pass SuperGemma
  prompt compilation, FLUX.2 Klein generation, DyPE, and comparison review.
  The bundled `ASInfOptionalReferenceCrop3x4` node combines the optional image
  picker with a fixed 3:4 WYSIWYG crop. Move the crop rectangle directly or
  zoom it with the mouse wheel; its ratio and coordinate widgets stay hidden.
  The same crop enters Qwen, reference conditioning, and comparison, while
  crop-to-fill normalization prevents stretching and padding.

The fixed crop interaction is adapted from
[ComfyUI-LoadImageCrop](https://github.com/domg73/ComfyUI-LoadImageCrop)
under its MIT license.

The two FLUX.2 files remain the maintained production workflows. The FLUX 3
file is a reproducible research candidate. Earlier repair, face-finish, and
prompt-only experiments remain available through Git history.

## Persistence and cost control

Everything expensive or stateful belongs under `/workspace`. Stopping or
terminating a GPU pod does not remove an attached RunPod network volume. Never
delete the network volume unless the data has been copied elsewhere. Stop the
pod when it is idle; GPU billing continues while it is running.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the file layout and exact
recovery behavior.

See [docs/PERSISTENCE_AUDIT.md](docs/PERSISTENCE_AUDIT.md) for the exact
boundary between Git-backed deployment state, reproducible public downloads,
and private runtime data retained only on the network volume.

For a short instruction that can be pasted into a future Codex session, see
[docs/AGENT_HANDOFF.md](docs/AGENT_HANDOFF.md).

For a complete new-computer procedure covering pod creation, state validation,
Hugging Face login, Klein 9B LoRA training, checkpoint selection, and cost-safe
shutdown, see
[docs/RECOVERY_AND_TRAINING_RUNBOOK.md](docs/RECOVERY_AND_TRAINING_RUNBOOK.md).
