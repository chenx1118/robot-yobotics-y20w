#!/usr/bin/env bash
set -eo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
DEPLOYMENT_ROOT="$(cd "$PKG/../.." && pwd)"

# ROS 2 setup.bash 内部会访问尚未定义的变量，
# source 时暂时关闭 nounset。
set +u
source /opt/ros/humble/setup.bash
set -u

ENV_FILE="$DEPLOYMENT_ROOT/config/dashscope.env"

if [[ -f "$ENV_FILE" ]]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

if [[ -z "${DASHSCOPE_API_KEY:-}" ]]; then
    echo "[scene_understanding] DASHSCOPE_API_KEY is not configured" >&2
    echo "[scene_understanding] expected file: $ENV_FILE" >&2
    exit 1
fi

cd "$PKG"

export PYTHONPATH="$(rbnx path robonix-api):$PKG:$PKG/rbnx-build/codegen/proto_gen:$PKG/rbnx-build/codegen/robonix_mcp_types:${PYTHONPATH:-}"

export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
export PYTHONNOUSERSITE=1

exec "$PKG/.venv/bin/python" -u -m scene_understanding.main
