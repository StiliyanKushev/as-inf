# Fresh-machine recovery and persona-LoRA training

This runbook reconstructs the AS-INF ComfyUI environment and continues the
Alex Sparks FLUX.2 Klein 9B LoRA project from a new computer. Its internal
training codename and embedded trigger remain `vexa_person`. Pod IDs, public
proxy URLs, SSH ports, and IP addresses are temporary and must be discovered on
each run. The GitHub repository is durable. The previous network volume was
deleted, so a replacement volume must be created before recovery.

## Durable resources

| Resource | Value |
|---|---|
| GitHub repository | `https://github.com/StiliyanKushev/as-inf` |
| RunPod network volume | New volume selected by the operator |
| Volume region and mount | Any supported region, `/workspace` |
| Volume size | 200 GB minimum; 300 GB recommended for outputs/experiments |
| GPU | One secure-cloud GPU selected per session; H100 80 GB is the test default |
| Container | `runpod/comfyui:1.3.3-comfyuiv0.30.0-cuda13.0` |
| Main persona workflow | `final-kurva-maker-krea2-prealex-alex-finish-feathered.json` |
| Training config | `training/configs/vexa-person-klein9b-b200.yaml` |
| Persona | Alex Sparks |
| Selected identity LoRA | `models/loras/alexsparks.safetensors` (step 1500) |
| Identity trigger | `vexa_person` |

Never commit RunPod API keys, SSH private keys, Hugging Face tokens, or other
credentials. Generated checkpoints stay on `/workspace` unless deliberately
backed up elsewhere.

## Prepare a new computer

Install `git`, Git LFS, and `runpodctl`, then clone the repository:

```bash
git clone --branch research/realism-native-4k https://github.com/StiliyanKushev/as-inf.git
cd as-inf
git lfs install
git lfs pull --include='models/loras/*.safetensors,assets/persona_refs/*.png,training/datasets/vexa_person/*'
```

Configure RunPod without putting the API key in shell history:

```bash
read -rsp "RunPod API key: " key; echo
runpodctl config --apiKey "$key"
unset key
```

## Create and recover a GPU pod

Pass the replacement volume ID and its matching region explicitly:

```bash
NETWORK_VOLUME_ID='NEW_VOLUME_ID' DATA_CENTER_ID='VOLUME_REGION' \
  ./scripts/create-gpu-pod.sh
runpodctl pod list -o json
```

The generic script defaults to one secure-cloud H100 SXM 80 GB because it is
the better value while testing. Override `GPU_ID` and `POD_NAME` when B200
speed is worth the higher hourly price:

```bash
GPU_ID='NVIDIA B200' POD_NAME='final-kurva-maker-b200' \
NETWORK_VOLUME_ID='NEW_VOLUME_ID' DATA_CENTER_ID='VOLUME_REGION' \
  ./scripts/create-gpu-pod.sh
```

Wait until `runtimeStatus` is `running`, then obtain current SSH details:

```bash
runpodctl pod get POD_ID --include-machine --include-network-volume -o yaml
```

For a brand-new volume, connect over SSH, clone the repository under the
mounted volume, and run the complete restore. Enter the Civitai token without
placing it in a command-line argument or repository file:

```bash
ssh -i ~/.runpod/ssh/runpodctl-ssh-key -p SSH_PORT root@POD_IP
git clone --branch research/realism-native-4k \
  https://github.com/StiliyanKushev/as-inf.git /workspace/as-inf
read -rsp "Civitai API token: " CIVITAI_API_TOKEN; echo
export CIVITAI_API_TOKEN
/workspace/as-inf/scripts/restore-new-volume.sh
unset CIVITAI_API_TOKEN
```

On later pods attached to the rebuilt volume, launch the persistent ComfyUI and
Ollama services using the reported IP and SSH port:

```bash
./scripts/recover-over-ssh.sh root@POD_IP SSH_PORT \
  ~/.runpod/ssh/runpodctl-ssh-key
```

Open `https://POD_ID-8188.proxy.runpod.net`. The recovery script launches the
pinned ComfyUI copy, plugins, models, workflows, settings, inputs, outputs, and
Ollama model stored on the rebuilt network volume.

## Verify persistent state

On the pod:

```bash
/workspace/verify-persistent-state.sh
cd /workspace/as-inf
./training/scripts/validate-dataset.sh
sha256sum -c training/dataset-manifest.sha256
df -h /workspace
```

The dataset check must report 30 images and 30 matching captions. The checksum
command must report every file as `OK`.

## One-time Hugging Face access

While signed into Hugging Face, accept the license at:

<https://huggingface.co/black-forest-labs/FLUX.2-klein-base-9B>

After installing AI Toolkit, authenticate through the browser device flow. The
token is stored on the persistent volume and is never committed:

```bash
HF_HOME=/workspace/huggingface \
  /workspace/ai-toolkit-venv/bin/hf auth login

HF_HOME=/workspace/huggingface \
  /workspace/ai-toolkit-venv/bin/hf auth whoami
```

FLUX.2 Klein 9B Base has a non-commercial license. Commercial use requires the
appropriate BFL license or changing the training target to Apache-2.0 Klein 4B.

## Install AI Toolkit and train

AI Toolkit is pinned by the install script. Its environment, model cache,
logs, samples, and checkpoints all stay under `/workspace`:

```bash
cd /workspace/as-inf
./training/scripts/install-ai-toolkit.sh
./training/scripts/verify-training-runtime.sh
./training/scripts/train-vexa-klein9b.sh
```

The job trains rank 32 for 2,000 steps and saves fixed-seed previews and LoRA
checkpoints every 250 steps. Compare checkpoints from roughly step 750 through
1,500 before choosing one; identity quality may peak before step 2,000.

## Install the selected LoRA into ComfyUI

List the produced weights, then install the selected checkpoint:

```bash
find /workspace/training/output/vexa_person_klein9b_v1 \
  -type f -name '*.safetensors' -print

/workspace/as-inf/training/scripts/install-selected-lora.sh \
  /workspace/training/output/vexa_person_klein9b_v1/CHOSEN_CHECKPOINT.safetensors
```

Refresh ComfyUI's model list, select `alexsparks.safetensors`, use trigger
`vexa_person`, and begin near
LoRA strength `0.70`. Compare approximately `0.55` through `0.90`.

## Stop spending without losing state

Stop or delete the GPU pod when it is idle. Do **not** delete the replacement
network volume. Pod deletion removes the temporary container, but `/workspace`
persists independently. A future pod can attach the same volume and use the
recovery procedure above.
