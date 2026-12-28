#!/usr/bin/env bash
set -eo pipefail
cd "${RBNX_PACKAGE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
export SPEECH_BACKEND="${SPEECH_BACKEND:-tencent}"
export TTS_VOICE="${TTS_VOICE:-zh-CN-YunjianNeural}"
export SPEECH_DEFAULT_SPEAKER_PROVIDER_ID=audio_driver
export TENCENTCLOUD_SECRET_ID="${TENCENTCLOUD_SECRET_ID:-$TENCENT_SECRET_ID}"
export TENCENTCLOUD_SECRET_KEY="${TENCENTCLOUD_SECRET_KEY:-$TENCENT_SECRET_KEY}"
exec bash ../../scripts/start_package.sh speech_service.service
