# Clientless LucidLink backup for RunPod

RunPod pods do not expose `/dev/fuse` or `CAP_SYS_ADMIN`, so the normal
LucidLink Linux mount cannot run inside a standard pod. LucidLink's Python SDK
does not need FUSE or the desktop client. It can recursively transfer files
between ordinary pod storage and an existing Filespace.

The active ComfyUI tree should remain on RunPod storage while it is running.
Model loading, Python imports, and sampler scratch I/O perform better there.
LucidLink is the durable master copy used for recovery and browsing from other
machines.

## One-time LucidLink setup

In the LucidLink web app, create a service account with read/write access to the
target Filespace and create a secret key. Every LucidLink plan includes service
accounts. Keep the key outside Git.

Install the SDK in the environment that will perform transfers:

```bash
/workspace/comfyui-venv/bin/pip install "lucidlink[fsspec]"
```

Set these as RunPod secrets or environment variables:

```bash
export LUCIDLINK_SERVICE_ACCOUNT_TOKEN='sa_live:...'
export LUCIDLINK_WORKSPACE='workspace-name'
export LUCIDLINK_FILESPACE='filespace-name'
export LUCIDLINK_ROOT='/as-inf-runpod'
```

`LUCIDLINK_ROOT` is optional and defaults to `/as-inf-runpod`.

## Backup and restore

Back up workflows, inputs, LoRAs, detection models, and the deployment repo:

```bash
./scripts/lucidlink-sync.py push-profile state
```

Back up generated images independently:

```bash
./scripts/lucidlink-sync.py push-profile outputs
```

Create a complete data recovery copy of ComfyUI, all model files, Ollama
models, and the repository:

```bash
./scripts/lucidlink-sync.py push-profile full
```

Restore the complete copy onto a fresh `/workspace`:

```bash
./scripts/lucidlink-sync.py pull-profile full
```

The first full transfer is large. Later routine backups should normally use
`state` and `outputs`; public base models remain reproducible through the
repository installer. The Python virtual environment is deliberately excluded:
the pinned restore script recreates it reliably, while copying it would waste
space and would not reliably preserve every executable bit and symlink.

Single paths can also be transferred:

```bash
./scripts/lucidlink-sync.py push /workspace/ComfyUI/output outputs
./scripts/lucidlink-sync.py pull outputs /workspace/ComfyUI/output
./scripts/lucidlink-sync.py list
```

Writes call `sync_all()` before returning. A successful command therefore
means LucidLink has accepted all pending changes, rather than only buffering
them inside the pod.
