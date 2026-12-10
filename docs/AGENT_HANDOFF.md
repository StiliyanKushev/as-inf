# Agent handoff: restore the Alex Sparks ComfyUI environment

Use `https://github.com/StiliyanKushev/as-inf`, branch
`research/realism-native-4k`, as the source of truth.

## Ready-to-use instruction for a future Codex session

> Clone or update `https://github.com/StiliyanKushev/as-inf`, check out
> `research/realism-native-4k`, and read `README.md`,
> `docs/PERSISTENCE_AUDIT.md`, and `docs/RECOVERY_AND_TRAINING_RUNBOOK.md`.
> The old RunPod network volume was deleted. Create a new 200–300 GB standard
> network volume, then create one secure H100 pod in the same region with the
> volume mounted at `/workspace`. Clone the repo into `/workspace/as-inf` and
> run `scripts/restore-new-volume.sh` with `CIVITAI_API_TOKEN` supplied through
> the environment. Never commit or print credentials. Start ComfyUI, verify the
> maintained workflow loads, and give me its proxy URL. Keep the pod running
> unless I explicitly ask you to stop it.

## Maintained result

- Primary workflow:
  `final-kurva-maker-krea2-prealex-alex-finish-feathered.json`
- Krea 2 Turbo, General Edit V2, FameGrid, Realism Engine, optional KNP,
  balanced/feathered reference modes, reference color match, saturation,
  optional Alex identity finish, and the control panel are reconstructed.
- FLUX.2 workflows, selected `alexsparks.safetensors`, Krea identity LoRA,
  persona references, and the reproducible training package remain available.
- Public weights are downloaded from pinned URLs and verified. Five private
  LoRAs and the persona/training images are restored from Git LFS.

## Credentials deliberately outside Git

The operator must configure these locally:

1. A RunPod API key for `runpodctl`.
2. An SSH private key whose public half is registered with RunPod.
3. A Civitai API token for `KNP_v4.3_EXP.safetensors`.

Secrets must be supplied through local configuration or environment variables,
never committed or pasted into repository files.

## Lost with the deleted volume

Uncurated outputs, uploaded private references, caches, and unselected
intermediate checkpoints existed only on the old volume. They cannot be
restored. The maintained workflows, code, selected weights, datasets, curated
proof outputs, hashes, and install knowledge are in GitHub.
