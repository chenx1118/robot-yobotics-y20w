#!/usr/bin/env bash
set -euo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

cd "$PKG"

export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python

export PYTHONPATH="\
$(rbnx path robonix-api):\
$PKG:\
$PKG/rbnx-build/codegen/proto_gen:\
$PKG/rbnx-build/codegen/robonix_mcp_types:\
${PYTHONPATH:-}"

exec "$PKG/.venv/bin/python" \
    -u \
    -m chassis_lcm.main
