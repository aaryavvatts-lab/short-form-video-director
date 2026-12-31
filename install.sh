#!/usr/bin/env bash
# Usage: ./install.sh <your skills folder> [your-private-skill-list.md]
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
[ $# -ge 1 ] || { echo "usage: ./install.sh <skills folder> [skill list]"; exit 1; }
dest="$1/short-form-video-director"
mkdir -p "$dest"
cp -R "$src"/SKILL.md "$src"/SKILLS.md "$src"/data "$src"/references "$src"/scripts "$src"/templates "$src"/tests "$dest"/
if [ $# -ge 2 ]; then mkdir -p "$dest/local" && cp "$2" "$dest/local/inventory.md"; fi
python3 "$dest/scripts/discover_skills.py"
echo "Installed to $dest"
