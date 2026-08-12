#!/usr/bin/env bash
set -euo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$PKG"

CLEAN="${RBNX_BUILD_CLEAN:-}"

# 生成 proto 和 gRPC Python 代码
FLAGS=()
[[ "$CLEAN" == "1" ]] && FLAGS+=(--clean)

rbnx codegen -p "$PKG" "${FLAGS[@]}"

export PYTHONPATH="\
$(rbnx path robonix-api):\
$PKG:\
$PKG/rbnx-build/codegen/proto_gen:\
$PKG/rbnx-build/codegen/robonix_mcp_types:\
${PYTHONPATH:-}"

PYTHON="$PKG/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "[build] error: virtual environment not found: $PKG/.venv" >&2
    exit 1
fi

echo "[build] checking Python syntax..."

"$PYTHON" -m py_compile \
    "$PKG/chassis_lcm/main.py" \
    "$PKG/chassis_lcm/lcm_driver.py" \
    "$PKG/chassis_lcm/lcm_types/navigationtmp.py"

echo "[build] checking Python dependencies..."

"$PYTHON" - <<'PY'
import grpc
import google.protobuf
import lcm
import yaml
import robonix_api

print("[OK] grpc")
print("[OK] protobuf")
print("[OK] lcm")
print("[OK] yaml")
print("[OK] robonix_api")
PY

echo "[build] done."
