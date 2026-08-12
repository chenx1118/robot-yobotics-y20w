#!/usr/bin/env python3

import grpc
import sys

from google.protobuf.empty_pb2 import Empty

sys.path.append(
    "../../audio_driver/rbnx-build/codegen/proto_gen"
)

import robonix_contracts_pb2_grpc


channel = grpc.insecure_channel(
    "127.0.0.1:33559"
)

stub = (
    robonix_contracts_pb2_grpc
    .RobonixPrimitiveAudioMicStub(channel)
)


print("start stream")


count = 0

for chunk in stub.Mic(Empty()):

    print(
        "chunk:",
        len(chunk.data),
        "bytes"
    )

    count += 1

    if count > 10:
        break
