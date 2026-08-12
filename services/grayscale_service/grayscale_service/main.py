#!/usr/bin/env python3
from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import threading
import time
from typing import Any

import cv2
from cv_bridge import CvBridge
from sensor_msgs.msg import Image

from robonix_api import ATLAS, Deferred, Ok, Service
from robonix_api.atlas_types import Transport

from grayscale_mcp import SetDisplay_Request, SetDisplay_Response


logging.basicConfig(
    level=logging.INFO,
    format="[grayscale_service] %(levelname)s %(message)s",
)
log = logging.getLogger("grayscale_service")


service = Service(
    id="grayscale_service",
    namespace="robonix/service/grayscale",
)

bridge = CvBridge()

state: dict[str, Any] = {
    "camera_provider_id": "realsense_camera",
    "window_name": "Robonix Grayscale",
    "input_topic": "",
    "camera_channel": None,
    "subscription": None,

    "display_enabled": False,
    "latest_gray": None,
    "frame_count": 0,
    "last_frame_time": 0.0,
    "last_error": "",

    "lock": threading.Lock(),
    "stop_event": threading.Event(),
    "display_thread": None,
    "viewer_process": None,
}


def image_callback(msg: Image) -> None:
    """Receive RGB frames and convert them to grayscale."""
    try:
        # RealSense RGB 常见为 rgb8，这里统一转换为 OpenCV BGR。
        bgr = bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

        with state["lock"]:
            state["latest_gray"] = gray
            state["frame_count"] += 1
            state["last_frame_time"] = time.time()

            frame_count = state["frame_count"]

        if frame_count % 150 == 0:
            log.info(
                "received %d frames, gray shape=%s",
                frame_count,
                gray.shape,
            )

    except Exception as exc:
        with state["lock"]:
            state["last_error"] = str(exc)

        log.exception("image conversion failed")


def display_loop() -> None:
    """Display the latest grayscale image while enabled."""
    window_open = False

    try:
        while not state["stop_event"].is_set():
            with state["lock"]:
                enabled = bool(state["display_enabled"])
                window_name = str(state["window_name"])
                latest = state["latest_gray"]

                frame = None if latest is None else latest.copy()

            if enabled and frame is not None:
                try:
                    cv2.imshow(window_name, frame)
                    window_open = True

                    key = cv2.waitKey(1) & 0xFF

                    # 在窗口中按 q 或 Esc 也可以关闭显示。
                    if key in (ord("q"), 27):
                        with state["lock"]:
                            state["display_enabled"] = False

                        log.info("display disabled from keyboard")

                except Exception as exc:
                    log.exception("OpenCV display failed")

                    with state["lock"]:
                        state["last_error"] = str(exc)
                        state["display_enabled"] = False

                    time.sleep(0.2)

            else:
                if window_open:
                    try:
                        cv2.destroyWindow(window_name)
                    except cv2.error:
                        pass

                    window_open = False

                time.sleep(0.03)

    finally:
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def start_display_thread() -> None:
    thread = state.get("display_thread")

    if thread is not None and thread.is_alive():
        return

    state["stop_event"].clear()

    thread = threading.Thread(
        target=display_loop,
        name="grayscale-display",
        daemon=True,
    )

    state["display_thread"] = thread
    thread.start()


def stop_display_thread() -> None:
    with state["lock"]:
        state["display_enabled"] = False

    state["stop_event"].set()

    thread = state.get("display_thread")
    if thread is not None and thread.is_alive():
        thread.join(timeout=2.0)

    try:
        cv2.destroyAllWindows()
    except cv2.error:
        pass



def stop_viewer_process() -> None:
    process = state.get("viewer_process")

    if process is None:
        return

    if process.poll() is None:
        try:
            os.killpg(
                os.getpgid(process.pid),
                signal.SIGTERM,
            )
            process.wait(timeout=3.0)

        except subprocess.TimeoutExpired:
            os.killpg(
                os.getpgid(process.pid),
                signal.SIGKILL,
            )

        except ProcessLookupError:
            pass

    state["viewer_process"] = None
    log.info("grayscale viewer process stopped")


@service.mcp(
    "robonix/service/grayscale/display",
    description=(
        "Start or stop a continuous real-time grayscale camera display. "
        "Use enable=true to start the live grayscale window. "
        "Use enable=false to close it. "
        "Do not use the camera snapshot capability for live display."
    ),
)
def set_display(req: SetDisplay_Request) -> SetDisplay_Response:
    enable = bool(req.enable)
    input_topic = str(state["input_topic"])

    if not input_topic:
        return SetDisplay_Response(
            success=False,
            enabled=False,
            detail="The RGB camera topic has not been resolved.",
            input_topic="",
        )

    if enable:
        process = state.get("viewer_process")

        if process is not None and process.poll() is None:
            return SetDisplay_Response(
                success=True,
                enabled=True,
                detail="Real-time grayscale display is already running.",
                input_topic=input_topic,
            )

        env = os.environ.copy()
        env.setdefault("DISPLAY", ":0")

        if not env.get("XAUTHORITY"):
            default_xauthority = "/home/nvidia/.Xauthority"

            if os.path.exists(default_xauthority):
                env["XAUTHORITY"] = default_xauthority

        viewer_module = "grayscale_service.viewer"

        try:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    viewer_module,
                    input_topic,
                ],
                env=env,
                start_new_session=True,
            )

            state["viewer_process"] = process

            time.sleep(0.5)

            if process.poll() is not None:
                state["viewer_process"] = None

                return SetDisplay_Response(
                    success=False,
                    enabled=False,
                    detail=(
                        "The grayscale viewer process exited immediately. "
                        "Check grayscale_service.log."
                    ),
                    input_topic=input_topic,
                )

            log.info(
                "grayscale viewer started pid=%s topic=%s DISPLAY=%s",
                process.pid,
                input_topic,
                env.get("DISPLAY"),
            )

            return SetDisplay_Response(
                success=True,
                enabled=True,
                detail="Real-time grayscale display process started.",
                input_topic=input_topic,
            )

        except Exception as exc:
            log.exception("failed to start grayscale viewer")

            return SetDisplay_Response(
                success=False,
                enabled=False,
                detail=f"Failed to start grayscale viewer: {exc}",
                input_topic=input_topic,
            )

    stop_viewer_process()

    return SetDisplay_Response(
        success=True,
        enabled=False,
        detail="Real-time grayscale display stopped.",
        input_topic=input_topic,
    )


@service.on_init

def on_init(cfg: dict):
    """Parse deployment configuration."""

    camera_provider_id = str(
        cfg.get("camera_provider_id", "realsense_camera")
    ).strip()

    window_name = str(
        cfg.get("window_name", "Robonix Grayscale")
    ).strip()

    if not camera_provider_id:
        camera_provider_id = "realsense_camera"

    if not window_name:
        window_name = "Robonix Grayscale"

    state["camera_provider_id"] = camera_provider_id
    state["window_name"] = window_name

    log.info(
        "init: camera_provider_id=%s window=%s DISPLAY=%s",
        camera_provider_id,
        window_name,
        os.environ.get("DISPLAY", "<unset>"),
    )

    return Ok()


@service.on_activate
def on_activate():
    """
    Discover the RGB camera primitive through Atlas and subscribe to
    its resolved ROS 2 topic using sensor-data-compatible QoS.
    """

    provider_id = str(state["camera_provider_id"])

    candidates = ATLAS.find_capability(
        contract_id="robonix/primitive/camera/rgb",
        provider_id=provider_id,
        transport=Transport.ROS2,
    )

    if not candidates:
        return Deferred(
            f"waiting for RGB camera primitive provider={provider_id}"
        )

    camera_capability = candidates[0]

    channel = service.connect_capability(
        camera_capability,
        "robonix/primitive/camera/rgb",
        Transport.ROS2,
    )

    state["camera_channel"] = channel
    state["input_topic"] = channel.endpoint

    # RealSense 图像通常使用 sensor-data/best-effort QoS。
    # declare=False 表示这里是消费已有相机能力，不把它声明成服务输出。
    subscription = service.create_subscription(
        contract_id="robonix/primitive/camera/rgb",
        topic=channel.endpoint,
        msg_type=Image,
        callback=image_callback,
        qos="best_effort",
        declare=False,
    )

    state["subscription"] = subscription

    start_display_thread()

    log.info(
        "connected camera provider=%s topic=%s",
        camera_capability.provider_id,
        channel.endpoint,
    )

    return Ok()


@service.on_deactivate
def on_deactivate():
    stop_viewer_process()
    stop_display_thread()
    log.info("deactivated")
    return Ok()


@service.on_shutdown
def on_shutdown():
    stop_viewer_process()
    stop_display_thread()
    log.info("shutdown")


def main() -> int:
    service.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
