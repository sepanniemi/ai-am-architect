#!/usr/bin/env bash
# Render a PlantUML file to PNG using the official Docker image.
# Usage: ci/plantuml-render.sh <input.puml> <output.png>

set -euo pipefail

input="${1:?usage: plantuml-render.sh <input.puml> <output.png>}"
output="${2:?usage: plantuml-render.sh <input.puml> <output.png>}"

if [[ ! -f "$input" ]]; then
  echo "input not found: $input" >&2
  exit 1
fi

abs_in=$(cd "$(dirname "$input")" && pwd)/$(basename "$input")
abs_out_dir=$(cd "$(dirname "$output")" && pwd)
abs_out="${abs_out_dir}/$(basename "$output")"

docker run --rm \
  -v "${abs_in}:/work/in.puml:ro" \
  -v "${abs_out_dir}:/work/out" \
  plantuml/plantuml:1.2024.3 \
  -tpng -o /work/out /work/in.puml

# PlantUML preserves the input basename; rename if needed.
generated="${abs_out_dir}/$(basename "${input%.*}").png"
if [[ "$generated" != "$abs_out" ]]; then
  mv "$generated" "$abs_out"
fi
echo "wrote $abs_out"
