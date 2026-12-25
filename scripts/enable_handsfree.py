from pathlib import Path
import sys
import grpc

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "skills/chassis_control/rbnx-build/codegen/proto_gen")
)

import liaison_pb2
import robonix_contracts_pb2_grpc


channel = grpc.insecure_channel("127.0.0.1:50081")

stub = robonix_contracts_pb2_grpc.RobonixSystemLiaisonHandsfreeSetEnabledStub(
    channel
)

req = liaison_pb2.SetHandsfree_Request(
    enabled=True,
    mic_provider_id="audio_driver",
    speaker_provider_id="audio_driver",
)

resp = stub.SetHandsfree(req)

print(resp)

channel.close()
