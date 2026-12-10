#!/usr/bin/env bash
# Rebuild the complete maintained FLUX and Krea 2 environment on an empty
# RunPod network volume. Run from a clone of this repository under /workspace.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKSPACE="${WORKSPACE:-/workspace}"

if command -v findmnt >/dev/null 2>&1 && ! findmnt -T "$WORKSPACE" >/dev/null 2>&1; then
  echo "ERROR: $WORKSPACE is not a mounted RunPod network volume." >&2
  exit 1
fi

"$ROOT/scripts/bootstrap-new-volume.sh"
"$ROOT/scripts/install-krea2-production-stack.sh"

"$WORKSPACE/start-final-kurva-maker.sh"

cat <<EOF

Restore complete. ComfyUI is starting on port 8188.
Open: https://${RUNPOD_POD_ID:-POD_ID}-8188.proxy.runpod.net
Maintained workflow: final-kurva-maker-krea2-prealex-alex-finish-feathered.json
EOF
