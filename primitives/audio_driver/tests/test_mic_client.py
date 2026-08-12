#!/usr/bin/env python3

import sys
import time
import grpc

from google.protobuf.empty_pb2 import Empty

# 加载生成的proto
sys.path.append(
    "../rbnx-build/codegen/proto_gen"
)

import robonix_contracts_pb2_grpc


def main():

    # Robonix atlas/grpc地址
    channel = grpc.insecure_channel(
        "127.0.0.1:37699"
    )

    stub = robonix_contracts_pb2_grpc.RobonixPrimitiveAudioMicStub(
        channel
    )


    print("Connecting audio mic...")

    stream = stub.Mic(
        Empty()
    )


    print("Receiving AudioChunk...")


    count = 0

    for chunk in stream:

        print(
            "seq:",
            chunk.sequence,
            "size:",
            len(chunk.data),
            "duration:",
            chunk.duration_s,
            "timestamp:",
            chunk.timestamp_ns
        )

        count += 1

        if count >= 20:
            break


if __name__ == "__main__":
    main()
