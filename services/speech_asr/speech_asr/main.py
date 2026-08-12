#!/usr/bin/env python3

import grpc
import sys
import time

from google.protobuf.empty_pb2 import Empty


sys.path.append(
    "../../primitives/audio_driver/rbnx-build/codegen/proto_gen"
)


import atlas_pb2
import atlas_pb2_grpc

import robonix_contracts_pb2_grpc



def connect_audio_mic():

    """
    通过 Atlas 查找 audio_driver 的 mic capability
    """

    print("connecting atlas...")


    atlas_channel = grpc.insecure_channel(
        "127.0.0.1:50051"
    )


    atlas = atlas_pb2_grpc.AtlasStub(
        atlas_channel
    )


    while True:

        try:

            print(
                "query audio mic capability..."
            )


            resp = atlas.Query(
                atlas_pb2.QueryRequest(
                    kind=atlas_pb2.KIND_PRIMITIVE,
                    contract_id=
                    "robonix/primitive/audio/mic",
                    transport=
                    atlas_pb2.TRANSPORT_GRPC
                )
            )


            if len(resp.providers) == 0:

                print(
                    "audio mic provider not found"
                )

                time.sleep(2)
                continue



            provider = resp.providers[0]


            print(
                "found provider:",
                provider.id
            )


            conn = atlas.ConnectCapability(
                atlas_pb2.ConnectCapabilityRequest(

                    consumer_id="speech_asr",

                    provider_id=provider.id,

                    contract_id=
                    "robonix/primitive/audio/mic",

                    transport=
                    atlas_pb2.TRANSPORT_GRPC
                )
            )


            endpoint = conn.endpoint


            print(
                "mic endpoint:",
                endpoint
            )


            mic_channel = grpc.insecure_channel(
                endpoint
            )


            mic_stub = (
                robonix_contracts_pb2_grpc
                .RobonixPrimitiveAudioMicStub(
                    mic_channel
                )
            )


            stream = mic_stub.Mic(
                Empty()
            )


            print(
                "connected audio mic"
            )


            return stream



        except Exception as e:

            print(
                "audio mic not ready:",
                e
            )

            time.sleep(2)




def main():

    print(
        "speech_asr starting..."
    )


    stream = connect_audio_mic()

    try:

        for chunk in stream:

            if chunk.sequence % 100 == 0:
                print(
                    "[ASR] alive",
                    chunk.sequence
                )


    except grpc.RpcError as e:

        print(
            "mic stream error:",
            e
        )



if __name__ == "__main__":

    main()
