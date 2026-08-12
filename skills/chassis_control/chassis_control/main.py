#!/usr/bin/env python3

import logging

import grpc

from robonix_api import Skill, Ok, ATLAS, Transport
from chassis_control_mcp import Move_Request, Move_Response

import chassis_pb2
import robonix_contracts_pb2_grpc


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("chassis_control")


skill = Skill(
    id="chassis_control",
    namespace="robonix/skill/chassis_control",
)


CHASSIS_PRIMITIVE_CONTRACT = "robonix/primitive/chassis/move"
CHASSIS_PRIMITIVE_PROVIDER = "chassis_lcm"

_active = False


@skill.on_init
def init(cfg: dict):
    log.info("chassis_control initialized, cfg=%s", cfg)
    return Ok()


@skill.on_activate
def activate():
    global _active
    _active = True
    log.info("chassis_control activated")
    return Ok()


@skill.on_deactivate
def deactivate():
    global _active
    _active = False
    log.info("chassis_control deactivated")
    return Ok()


@skill.on_shutdown
def shutdown():
    global _active
    _active = False
    log.info("chassis_control shutdown")
    return Ok()


def call_chassis_primitive(
    req: Move_Request,
    timeout_sec: float = 5.0,
) -> str:
    capability = ATLAS.find_unique_capability(
        contract_id=CHASSIS_PRIMITIVE_CONTRACT,
        transport=Transport.GRPC,
        provider_id=CHASSIS_PRIMITIVE_PROVIDER,
    )

    log.info("found primitive: %s", capability)

    with skill.connect_capability(
        provider=capability,
        contract_id=CHASSIS_PRIMITIVE_CONTRACT,
        transport=Transport.GRPC,
    ) as channel_info:
        log.info(
            "connected capability channel: endpoint=%s",
            channel_info.endpoint,
        )

        grpc_channel = grpc.insecure_channel(
            channel_info.endpoint,
            options=[
                ("grpc.enable_http_proxy", 0),
            ],
        )

        try:
            grpc.channel_ready_future(grpc_channel).result(
                timeout=timeout_sec
            )

            stub = (
                robonix_contracts_pb2_grpc
                .RobonixPrimitiveChassisMoveStub(grpc_channel)
            )

            primitive_request = chassis_pb2.ExecuteMoveCommand_Request(
                command=chassis_pb2.MoveCommand(
                    linear_x=float(req.linear_x),
                    linear_y=float(req.linear_y),
                    linear_z=0.0,
                    angular_x=0.0,
                    angular_y=0.0,
                    angular_z=float(req.angular_z),
                    duration_sec=float(req.duration_sec),
                    forward_m=0.0,
                    rotate_deg=0.0,
                    state=int(req.state),
                )
            )

            log.info(
                "calling primitive ExecuteMoveCommand: "
                "linear_x=%.3f linear_y=%.3f "
                "angular_z=%.3f duration_sec=%.3f state=%d",
                primitive_request.command.linear_x,
                primitive_request.command.linear_y,
                primitive_request.command.angular_z,
                primitive_request.command.duration_sec,
                primitive_request.command.state,
            )

            primitive_response = stub.ExecuteMoveCommand(
                primitive_request,
                timeout=timeout_sec,
            )

            status = primitive_response.status.data
            log.info("primitive response status=%s", status)

            return status

        finally:
            grpc_channel.close()

    try:
        # 等待 Primitive 的 gRPC 服务可连接。
        grpc.channel_ready_future(grpc_channel).result(
            timeout=timeout_sec
        )

        # 4. 创建 Primitive 客户端 Stub。
        stub = (
            robonix_contracts_pb2_grpc
            .RobonixPrimitiveChassisMoveStub(grpc_channel)
        )

        # 5. 把 Skill 请求转换成 Primitive 请求。
        primitive_request = chassis_pb2.ExecuteMoveCommand_Request(
            command=chassis_pb2.MoveCommand(
                linear_x=float(req.linear_x),
                linear_y=float(req.linear_y),
                linear_z=0.0,
                angular_x=0.0,
                angular_y=0.0,
                angular_z=float(req.angular_z),
                duration_sec=float(req.duration_sec),
                forward_m=0.0,
                rotate_deg=0.0,
                state=int(req.state),
            )
        )

        log.info(
            "calling primitive ExecuteMoveCommand: "
            "linear_x=%.3f linear_y=%.3f "
            "angular_z=%.3f duration_sec=%.3f state=%d",
            primitive_request.command.linear_x,
            primitive_request.command.linear_y,
            primitive_request.command.angular_z,
            primitive_request.command.duration_sec,
            primitive_request.command.state,
        )

        # 6. 真正调用 Primitive。
        primitive_response = stub.ExecuteMoveCommand(
            primitive_request,
            timeout=timeout_sec,
        )

        log.info(
            "primitive response status=%s",
            primitive_response.status.data,
        )

        return primitive_response.status.data

    finally:
        grpc_channel.close()

@skill.mcp(
    "robonix/skill/chassis_control/move",
    description=(
        "Control the quadruped robot chassis and behavior. "

        "For normal movement: "
        "Use positive linear_x to move forward, "
        "negative linear_x to move backward, "
        "positive linear_y to move left, "
        "negative linear_y to move right, "
        "positive angular_z to turn left, "
        "negative angular_z to turn right. "

        "For posture and behavior commands, use the state field exactly as follows: "
        "state=1 means lie down or lower the body. "
        "state=2 means stand up and enter the standing posture. "
        "state=3 means perform the dance behavior. "

        "Important mapping: "
        "When the user says stand up, stand, get up, or 站起来, always use state=2. "
        "When the user says lie down, crouch down, lower the body, or 趴下, always use state=1. "
        "When the user says dance or 跳舞, always use state=3. "

        "For all posture or behavior commands, set linear_x=0, linear_y=0, "
        "and angular_z=0."
    ),
)

def move(req: Move_Request) -> Move_Response:
    """Move the robot chassis through the chassis_lcm Primitive."""

    log.info(
        "move request: linear_x=%.3f linear_y=%.3f "
        "angular_z=%.3f duration_sec=%.3f state=%d",
        req.linear_x,
        req.linear_y,
        req.angular_z,
        req.duration_sec,
        req.state,
    )

    if not _active:
        return Move_Response(
            accepted=False,
            message="chassis_control skill is not active",
        )

    try:
        status = call_chassis_primitive(req)

        return Move_Response(
            accepted=True,
            message=status or "chassis command executed successfully",
        )

    except grpc.FutureTimeoutError:
        log.exception("timeout connecting to chassis_lcm primitive")

        return Move_Response(
            accepted=False,
            message="timeout connecting to chassis_lcm primitive",
        )

    except grpc.RpcError as exc:
        log.exception("chassis primitive RPC failed")

        return Move_Response(
            accepted=False,
            message=(
                "chassis primitive RPC failed: "
                f"{exc.code().name}: {exc.details()}"
            ),
        )

    except ValueError as exc:
        log.exception("cannot find unique chassis primitive")

        return Move_Response(
            accepted=False,
            message=f"cannot find unique chassis primitive: {exc}",
        )

    except Exception as exc:
        log.exception("chassis control failed")

        return Move_Response(
            accepted=False,
            message=f"chassis control failed: {exc}",
        )


if __name__ == "__main__":
    skill.run()
