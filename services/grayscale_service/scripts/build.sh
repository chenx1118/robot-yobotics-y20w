#!/usr/bin/env bash
set -euo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

set +u
source /opt/ros/humble/setup.bash
set -u

# 使用系统 ROS 2 Python 包，但把 MCP/grpc 放入服务自己的隔离环境。
if [[ ! -x "$PKG/.venv/bin/python" ]]; then
    python3 -m venv --system-site-packages "$PKG/.venv"
fi

"$PKG/.venv/bin/python" -m pip install \
    --disable-pip-version-check \
    --upgrade \
    "grpcio>=1.50" \
    "protobuf>=4,<6" \
    "mcp>=1.0" \
    "fastmcp>=3"

# 生成 SetDisplay 的 MCP Python 类型。
rbnx codegen -p "$PKG" --mcp

echo "[grayscale_service/build] done"
