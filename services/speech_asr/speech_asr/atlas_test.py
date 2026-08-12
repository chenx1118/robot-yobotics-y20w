import grpc
import sys

sys.path.append(
    "../../../primitives/audio_driver/rbnx-build/codegen/proto_gen"
)

import atlas_pb2
import atlas_pb2_grpc


def main():

    channel = grpc.insecure_channel(
        "127.0.0.1:50051"
    )

    stub = atlas_pb2_grpc.AtlasStub(channel)


    req = atlas_pb2.QueryRequest()

    req.kind = atlas_pb2.KIND_PRIMITIVE
    req.contract_id = "robonix/primitive/audio/mic"
    req.transport = atlas_pb2.TRANSPORT_GRPC


    resp = stub.Query(req)


    print("providers:")

    for p in resp.providers:

        print("provider id:", p.id)


        conn_req = atlas_pb2.ConnectCapabilityRequest()

        conn_req.consumer_id = "speech_asr"

        conn_req.provider_id = p.id

        conn_req.contract_id = (
            "robonix/primitive/audio/mic"
        )

        conn_req.transport = (
            atlas_pb2.TRANSPORT_GRPC
        )


        conn_resp = stub.ConnectCapability(
            conn_req
        )


        print("================")
        print("channel_id:",
            conn_resp.channel_id)

        print("endpoint:",
            conn_resp.endpoint)

        print("params:",
            conn_resp.params)


if __name__ == "__main__":
    main()
