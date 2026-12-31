#!/usr/bin/env bash
# Install or update. Usage: ./install.sh <skills folder> [--inventory list.md] [--plugins manifest.json] [--node-project dir]
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
[ $# -ge 1 ] || { echo "usage: ./install.sh <skills folder> [--inventory FILE] [--plugins FILE] [--node-project DIR]"; exit 1; }
skills="$(cd "$1" && pwd)"; shift
dest="$skills/short-form-video-director"
inventory=""; plugins=""; node_project=""; asr=""
while [ $# -gt 0 ]; do
  case "$1" in
    --inventory) inventory="$2"; shift 2 ;;
    --plugins) plugins="$2"; shift 2 ;;
    --node-project) node_project="$2"; shift 2 ;;
    --asr-python) asr="$2"; shift 2 ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
done
mkdir -p "$dest/local"
if [ "$(cd "$dest" && pwd -P)" = "$(cd "$src" && pwd -P)" ]; then
  echo "run this from a copy outside the skills folder"; exit 1
fi
# replace only what this project ships; local/ and other skills are untouched
for item in SKILL.md SKILLS.md data references scripts templates tests; do
  rm -rf "${dest:?}/$item"
  cp -R "$src/$item" "$dest/"
done
[ -z "$inventory" ] || cp "$inventory" "$dest/local/inventory.md"
SKILLS="$skills" ASR="$asr" PLUGINS="$plugins" NODE_PROJECT="$node_project" DEST="$dest" python3 - <<'PY'
import json, os
f = os.path.join(os.environ["DEST"], "local", "config.json")
c = json.load(open(f)) if os.path.exists(f) else {}
c["skill_dirs"] = [os.environ["SKILLS"]]
if os.environ["PLUGINS"]:
    c["plugin_manifest"] = os.path.abspath(os.environ["PLUGINS"])
if os.environ["NODE_PROJECT"]:
    c["node_projects"] = [os.path.abspath(os.environ["NODE_PROJECT"])]
if os.environ["ASR"]:
    c["asr_python"] = os.environ["ASR"]
json.dump(c, open(f, "w"), indent=1)
PY
python3 "$dest/scripts/discover_skills.py"
echo "Installed to $dest"
