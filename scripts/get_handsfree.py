from pathlib import Path
import sys
import grpc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/chassis_control/rbnx-build/codegen/proto_gen"))

import liaison_pb2
import robonix_contracts_pb2_grpc


channel = grpc.insecure_channel("127.0.0.1:50081")

stub = robonix_contracts_pb2_grpc.RobonixSystemLiaisonHandsfreeStatusStub(
    channel
)

req = liaison_pb2.GetHandsfreeStatus_Request()

resp = stub.GetHandsfreeStatus(req)

print(resp)
