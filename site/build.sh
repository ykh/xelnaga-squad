#!/usr/bin/env bash
# Assemble the static site: site/ files + repo assets/, with the plugin version filled in.
# Usage: site/build.sh [out_dir]   (default: _site)
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
out="${1:-$root/_site}"
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["plugins"][0]["version"])' "$root/.claude-plugin/marketplace.json")"
rm -rf "$out"
mkdir -p "$out/assets"
cp "$root"/site/*.html "$root"/site/*.css "$root"/site/*.js "$root"/site/*.svg "$out/"
cp "$root"/assets/*.svg "$out/assets/"
sed -i "s/__VERSION__/$version/g" "$out/index.html"
echo "Built $out (v$version)"
