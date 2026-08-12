#!/usr/bin/env bash
set -eo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

source /opt/ros/humble/setup.bash

cd "$PKG"

export PYTHONPATH="$(rbnx path robonix-api):$PKG:$PKG/rbnx-build/codegen/proto_gen:$PKG/rbnx-build/codegen/robonix_mcp_types:${PYTHONPATH:-}"

export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python

exec "$PKG/.venv/bin/python" -u -m grayscale_service.main
