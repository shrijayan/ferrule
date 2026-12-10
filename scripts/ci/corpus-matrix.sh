#!/usr/bin/env bash
# Emit `specs=<json array>` of the Tier 1 spec names in corpus/manifest.yaml for the corpus.yml matrix.
# Prints `specs=[]` when the manifest does not exist yet.
set -euo pipefail
manifest="${1:-corpus/manifest.yaml}"
if [ ! -f "$manifest" ]; then
  echo "specs=[]"
  exit 0
fi
specs=$(uvx --quiet --with pyyaml python -I -c '
import json, sys, yaml
data = yaml.safe_load(open(sys.argv[1])) or {}
ids = [s["name"] for s in data["tier1"]]
print(json.dumps(ids))
' "$manifest")
echo "specs=${specs}"
