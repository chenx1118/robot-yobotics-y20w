#!/bin/bash

cd "$(dirname "$0")/.."
export SPEECH_BACKEND=tencent
export TTS_VOICE=zh-CN-YunjianNeural
export SPEECH_DEFAULT_SPEAKER_PROVIDER_ID=audio_driver

export TENCENT_ASR_APPID="1403584935"
export TENCENTCLOUD_SECRET_ID="${TENCENT_SECRET_ID}"
export TENCENTCLOUD_SECRET_KEY="${TENCENT_SECRET_KEY}"
export PYTHONPATH=/home/nvidia/robonix-livox/services/speech_asr:$PYTHONPATH
export PYTHONPATH=/home/nvidia/robonix-livox/primitives/audio_driver/rbnx-build/venv/lib/python3.10/site-packages:$PYTHONPATH
export PYTHONPATH=/home/nvidia/robonix-livox/primitives/audio_driver/rbnx-build/codegen/proto_gen:$PYTHONPATH
export PYTHONPATH=/home/nvidia/robonix-livox/services/grayscale_service/rbnx-build/codegen/robonix_mcp_types:$PYTHONPATH
exec /home/nvidia/robonix-livox/venv/bin/python3 \
     -m speech_service.service
