#!/usr/bin/env bash
# Build a self-contained single-file Linux executable (no Python/PyQt5 required on target PC).
set -Eeuo pipefail

project_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
output_dir=${1:-"$project_root/dist"}
work_dir=$(mktemp -d)
cleanup() { rm -rf "$work_dir"; }
trap cleanup EXIT

mkdir -p "$output_dir"

python3 -m PyInstaller \
  --noconfirm --clean --onefile --windowed \
  --name AnimLoid \
  --distpath "$output_dir" \
  --workpath "$work_dir/build" \
  --specpath "$work_dir" \
  --collect-all weeb_cli \
  --collect-all PyQt5 \
  --collect-all curl_cffi \
  --collect-all browser_cookie3 \
  --collect-all certifi \
  "$project_root/gui_main.py"

chmod +x "$output_dir/AnimLoid"
echo "✓ Tek dosya çalıştırılabilir paket oluşturuldu: $output_dir/AnimLoid"
