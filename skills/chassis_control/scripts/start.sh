#!/usr/bin/env bash
set -euo pipefail

PKG="${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
ROBONIX_ROOT="${ROBONIX_ROOT:-$HOME/robonix}"

export PYTHONPATH="\
$ROBONIX_ROOT/pylib/robonix-api:\
$PKG/rbnx-build/codegen/robonix_mcp_types:\
$PKG/rbnx-build/codegen/proto_gen:\
$PKG:\
${PYTHONPATH:-}"

exec python3 -u "$PKG/chassis_control/main.py"
