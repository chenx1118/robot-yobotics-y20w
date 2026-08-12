#!/usr/bin/env bash
set -euo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

set +u
source /opt/ros/humble/setup.bash
set -u

# 禁止加载 ~/.local/lib/python3.10/site-packages
export PYTHONNOUSERSITE=1

if [[ ! -x "$PKG/.venv/bin/python" ]]; then
    python3 -m venv --system-site-packages "$PKG/.venv"
fi

PYTHON="$PKG/.venv/bin/python"

"$PYTHON" -m ensurepip --upgrade

# colcon-core 要求 setuptools < 80。
# 不再升级 wheel，避免系统 wheel 无法卸载的警告。
"$PYTHON" -m pip install \
    --disable-pip-version-check \
    --no-cache-dir \
    --upgrade \
    "pip>=24,<26" \
    "setuptools>=65,<80"

"$PYTHON" -m pip install \
    --disable-pip-version-check \
    --no-cache-dir \
    --upgrade \
    "grpcio>=1.50" \
    "protobuf>=4,<6" \
    "mcp>=1,<2" \
    "fastmcp>=3,<4" \
    "requests>=2.28"

rbnx codegen -p "$PKG" --mcp

echo "[scene_understanding/build] done"
