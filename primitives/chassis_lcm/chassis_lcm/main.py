# SPDX-License-Identifier: MIT
"""LCM-backed chassis move primitive."""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from typing import Any

from robonix_api import Primitive, Ok

import chassis_pb2       # type: ignore
import std_msgs_pb2      # type: ignore

from chassis_lcm.lcm_driver import LcmChassisDriver


# Robonix 原语实例。
chassis_lcm = Primitive(
    id="chassis_lcm",
    namespace="robonix/primitive/chassis",
)


log = logging.getLogger("chassis_lcm")

logging.basicConfig(
    level=logging.INFO,
    format="[chassis_lcm] %(levelname)s %(message)s",
)


# 运行配置和状态。
_state: dict[str, Any] = {
    "lcm_url": "udpm://239.255.76.67:7667?ttl=1",
    "lcm_channel": "NAV_CONTROL",

    "send_rate_hz": 20.0,

    # 第一阶段使用较小速度，避免调试时机器人动作过大。
    "max_linear_speed": 0.9,
    "max_lateral_speed": 0.9,
    "max_angular_speed": 0.5,

    # 如果请求中没有 duration_sec，就使用这个时间。
    "default_duration_sec": 0.5,
    "max_duration_sec": 5.0,

    "walk_state": 0,
    "stop_state": 0,
    "stop_frame_count": 1,

    # 第一次测试保持 True。
    "dry_run": True,

    "active": False,
    "driver": None,
}


_motion_lock = threading.Lock()
_motion_thread: threading.Thread | None = None
_cancel_motion = threading.Event()


def _parse_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default

    if isinstance(value, bool):
        return value

    return str(value).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _finite_float(name: str, value: Any) -> float:
    value = float(value)

    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")

    return value


def _clamp(value: float, limit: float) -> float:
    limit = abs(float(limit))
    return max(-limit, min(limit, value))


def _response(status: str, **extra: Any):
    """构造 chassis/move RPC 响应。"""

    payload = {
        "status": status,
        **extra,
    }

    return chassis_pb2.ExecuteMoveCommand_Response(
        status=std_msgs_pb2.String(
            data=json.dumps(payload, ensure_ascii=False)
        )
    )


def _send_stop() -> None:
    driver: LcmChassisDriver | None = _state["driver"]

    if driver is None:
        return

    rate = max(1.0, float(_state["send_rate_hz"]))
    interval_sec = 1.0 / rate

    driver.send_stop_frames(
        count=int(_state["stop_frame_count"]),
        interval_sec=interval_sec,
    )


def _motion_worker(
    vx: float,
    vy: float,
    wz: float,
    duration_sec: float,
    state: int,
) -> None:
    """按固定频率连续发送速度，到时后发送零速度。"""

    global _motion_thread

    driver: LcmChassisDriver | None = _state["driver"]

    rate = max(1.0, float(_state["send_rate_hz"]))
    period_sec = 1.0 / rate
    deadline = time.monotonic() + duration_sec

    log.info(
        "motion started: vx=%.3f vy=%.3f wz=%.3f duration=%.3f",
        vx,
        vy,
        wz,
        duration_sec,
    )

    try:
        if driver is None:
            raise RuntimeError("LCM driver is not initialized")

        while time.monotonic() < deadline:
            if _cancel_motion.is_set():
                log.info("motion cancelled")
                break

            driver.send_velocity(
                vx=vx,
                vy=vy,
                wz=wz,
                state=state,
            )

            # Event.wait() 比 time.sleep() 更方便立即响应取消。
            if _cancel_motion.wait(period_sec):
                break

    except Exception:
        log.exception("motion worker failed")

    finally:
        try:
            _send_stop()
        except Exception:
            log.exception("failed to send stop command")

        with _motion_lock:
            _motion_thread = None

        log.info("motion finished")


def _start_motion(
    vx: float,
    vy: float,
    wz: float,
    duration_sec: float,
    state: int,
) -> None:
    global _motion_thread

    with _motion_lock:
        if _motion_thread is not None and _motion_thread.is_alive():
            raise RuntimeError("another move command is already running")

        _cancel_motion.clear()

        _motion_thread = threading.Thread(
            target=_motion_worker,
            args=(vx, vy, wz, duration_sec, state),
            name="chassis-lcm-motion",
            daemon=True,

        )

        _motion_thread.start()


def _cancel_current_motion() -> None:
    _cancel_motion.set()

    thread = _motion_thread

    if (
        thread is not None
        and thread.is_alive()
        and thread is not threading.current_thread()
    ):
        thread.join(timeout=1.0)


# chassis/move RPC
@chassis_lcm.grpc("robonix/primitive/chassis/move")
def move(req, ctx):
    """将 Robonix move 请求转换为 navigationtmp LCM 消息。"""

    log.info("========== ExecuteMoveCommand ENTER ==========")
    del ctx

    if not _state["active"]:
        return _response(
            "rejected",
            reason="primitive is not active",
        )

    try:
        command = req.command
        state = int(getattr(command, "state", 0))
        # 已知模板中至少有 linear_x 和 angular_z。
        vx = _finite_float(
            "linear_x",
            command.linear_x,
        )

        wz = _finite_float(
            "angular_z",
            command.angular_z,
        )

        # 某些版本可能没有 linear_y，缺失时使用 0。
        vy = _finite_float(
            "linear_y",
            getattr(command, "linear_y", 0.0),
        )

        # 某些版本的 move 请求可能没有 duration_sec。
        duration_sec = _finite_float(
            "duration_sec",
            getattr(
                command,
                "duration_sec",
                _state["default_duration_sec"],
            ),
        )

        if duration_sec <= 0.0:
            raise ValueError("duration_sec must be greater than zero")

        if duration_sec > float(_state["max_duration_sec"]):
            raise ValueError(
                "duration_sec exceeds max_duration_sec="
                f"{_state['max_duration_sec']}"
            )

        vx = _clamp(
            vx,
            float(_state["max_linear_speed"]),
        )

        vy = _clamp(
            vy,
            float(_state["max_lateral_speed"]),
        )

        wz = _clamp(
            wz,
            float(_state["max_angular_speed"]),
        )

        # 三个速度都是 0 时，直接停止，不启动计时线程。
        if (
            abs(vx) < 1e-9
            and abs(vy) < 1e-9
            and abs(wz) < 1e-9
        ):
        
            if command.state != 0:
                driver = _state["driver"]
        
                if driver is None:
                    raise RuntimeError(
                        "LCM driver is not initialized"
                    )
                command = req.command
                driver.send_velocity(
                    vx=0.0,
                    vy=0.0,
                    wz=0.0,
                    state=int(getattr(command, "state", 0)),
                )
        
                return _response(
                    "accepted",
                    action="state_change",
                    state=int(command.state),
                )
            _cancel_current_motion()

            return _response(
                "accepted",
                action="stop",
            )

        _start_motion(
            vx=vx,
            vy=vy,
            wz=wz,
            duration_sec=duration_sec,
            state=state,
        )

        log.info(
            "move accepted: vx=%.3f vy=%.3f wz=%.3f duration=%.3f state=%d",
            vx,
            vy,
            wz,
            duration_sec,
            state,
        )

        return _response(
            "accepted",
            linear_x=vx,
            linear_y=vy,
            angular_z=wz,
            duration_sec=duration_sec,
        )

    except Exception as exc:
        log.exception("move rejected")

        return _response(
            "rejected",
            reason=str(exc),
        )


@chassis_lcm.on_init
def init(cfg: dict):
    """REGISTERED -> INACTIVE。读取配置并创建 LCM 驱动。"""

    for key in (
        "lcm_url",
        "lcm_channel",
        "send_rate_hz",
        "max_linear_speed",
        "max_lateral_speed",
        "max_angular_speed",
        "default_duration_sec",
        "max_duration_sec",
        "walk_state",
        "stop_state",
        "stop_frame_count",
    ):
        if key in cfg:
            _state[key] = cfg[key]

    _state["dry_run"] = _parse_bool(
        cfg.get("dry_run", _state["dry_run"]),
        default=True,
    )

    _state["driver"] = LcmChassisDriver(
        lcm_url=str(_state["lcm_url"]),
        channel=str(_state["lcm_channel"]),
        walk_state=int(_state["walk_state"]),
        stop_state=int(_state["stop_state"]),
        dry_run=bool(_state["dry_run"]),
    )

    log.info(
        "init ok: url=%s channel=%s rate=%.1f dry_run=%s",
        _state["lcm_url"],
        _state["lcm_channel"],
        float(_state["send_rate_hz"]),
        _state["dry_run"],
    )

    return Ok()


@chassis_lcm.on_activate
def activate():
    """INACTIVE -> ACTIVE。"""

    _cancel_motion.clear()
    _state["active"] = True

    log.info("chassis_lcm activated")

    return Ok()


@chassis_lcm.on_shutdown
def shutdown():
    """停止运动并退出。"""

    _state["active"] = False
    _cancel_current_motion()

    log.info("chassis_lcm shutdown")

    return Ok()


def main() -> int:
    chassis_lcm.run()
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
