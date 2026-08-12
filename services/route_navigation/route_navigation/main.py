#!/usr/bin/env python3
"""Manage one sequential goals.yaml navigation run over a local socket."""
from __future__ import annotations

import json
import logging
import os
import signal
import socketserver
import subprocess
import threading
import uuid

import yaml
from robonix_api import Err, Ok, Service


service = Service(id="route_navigation", namespace="robonix/service/route_navigation")
log = logging.getLogger("route_navigation")
logging.basicConfig(level=logging.INFO, format="[route_navigation] %(levelname)s %(message)s")
_state = {"process": None, "run_id": "", "last_state": "IDLE", "detail": "ready"}
_cfg = {}
_lock = threading.RLock()
_server = None
_thread = None


def _goal_count() -> int:
    with open(_cfg["goals_path"], "r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream) or {}
    goals = data.get("goals", [])
    if not isinstance(goals, list) or not goals:
        raise ValueError("goals.yaml contains no goals")
    return len(goals)


def _ros_check(command: str, timeout: float = 4.0) -> tuple[bool, str]:
    shell = (
        "source /opt/ros/humble/setup.bash && "
        f"source {_cfg['nav_setup']} && "
        f"{command}"
    )
    try:
        result = subprocess.run(
            ["bash", "-lc", shell],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.returncode == 0, result.stdout.strip()
    except subprocess.TimeoutExpired:
        return False, "timed out"


def _navigation_ready() -> tuple[bool, str]:
    # SuperLIO/relocation may need several seconds after process activation to
    # consume its first LiDAR/IMU frames.  Wait for the first odometry sample
    # here so the user's first start request does not become a readiness probe.
    odom_ok, _ = _ros_check(
        "ros2 topic echo /lio/odom --once",
        timeout=float(_cfg["odom_ready_timeout"]),
    )
    if not odom_ok:
        return False, "定位未就绪：/lio/odom 没有实时数据，请检查雷达供电和 Livox/SuperLIO"
    ready_ok, ready_output = _ros_check(
        "ros2 topic echo /ip_planner_ready --once --qos-durability transient_local --qos-reliability reliable",
        timeout=4.0,
    )
    if not ready_ok or "data: true" not in ready_output.lower():
        return False, "规划器未就绪：/ip_planner_ready 不是 true"
    return True, "ready"


def _set_navigation_enabled(enabled: bool) -> tuple[bool, str]:
    value = "true" if enabled else "false"
    ok, output = _ros_check(
        "ros2 service call /nav_enable std_srvs/srv/SetBool "
        f'"{{data: {value}}}"',
        timeout=4.0,
    )
    if not ok or "success=true" not in output.replace(" ", "").lower():
        return False, output or "/nav_enable service unavailable"
    return True, output


def _poll_locked() -> None:
    proc = _state["process"]
    if proc is None:
        return
    code = proc.poll()
    if code is None:
        _state["last_state"] = "RUNNING"
        return
    _state["process"] = None
    _state["last_state"] = "SUCCEEDED" if code == 0 else "FAILED"
    _state["detail"] = f"route process exited with code {code}"
    stopped, detail = _set_navigation_enabled(False)
    if not stopped:
        log.error("failed to disable navigation after route exit: %s", detail)


def _start_route() -> dict:
    with _lock:
        _poll_locked()
        if _state["process"] is not None:
            return {"accepted": False, "run_id": _state["run_id"], "state": "RUNNING", "message": "route already running"}
        ready, ready_detail = _navigation_ready()
        if not ready:
            _state["last_state"] = "NOT_READY"
            _state["detail"] = ready_detail
            return {"accepted": False, "run_id": "", "state": "NOT_READY", "message": ready_detail}
        enabled, enable_detail = _set_navigation_enabled(True)
        if not enabled:
            message = f"无法启用导航速度输出：{enable_detail}"
            _state["last_state"] = "NOT_READY"
            _state["detail"] = message
            return {"accepted": False, "run_id": "", "state": "NOT_READY", "message": message}
        count = _goal_count()
        run_id = str(uuid.uuid4())
        command = (
            "source /opt/ros/humble/setup.bash && "
            f"source {_cfg['nav_setup']} && "
            "exec ros2 run ybt_nav goal.py --ros-args "
            f"-p config_path:={_cfg['config_path']} "
            f"-p goals_path:={_cfg['goals_path']} -p goal_mode:=auto"
        )
        proc = subprocess.Popen(["bash", "-lc", command], start_new_session=True)
        _state.update(process=proc, run_id=run_id, last_state="RUNNING", detail=f"executing {count} configured goals")
        log.info("route %s started pid=%d goals=%d", run_id, proc.pid, count)
        return {"accepted": True, "run_id": run_id, "state": "RUNNING", "message": _state["detail"]}


def _status() -> dict:
    with _lock:
        _poll_locked()
        return {"accepted": True, "run_id": _state["run_id"], "state": _state["last_state"], "message": _state["detail"]}


def _cancel() -> dict:
    with _lock:
        _poll_locked()
        proc = _state["process"]
        if proc is None:
            stopped, detail = _set_navigation_enabled(False)
            message = "no route is running; navigation output disabled"
            if not stopped:
                message = f"no route is running; failed to disable navigation: {detail}"
            return {"accepted": stopped, "run_id": _state["run_id"], "state": _state["last_state"], "message": message}
        try:
            os.killpg(proc.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        stopped, detail = _set_navigation_enabled(False)
        _state["process"] = None
        _state["last_state"] = "CANCELLED"
        _state["detail"] = "route cancelled and navigation output disabled"
        if not stopped:
            _state["detail"] = f"route cancelled but navigation disable failed: {detail}"
        return {"accepted": stopped, "run_id": _state["run_id"], "state": "CANCELLED", "message": _state["detail"]}


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            request = json.loads(self.rfile.readline().decode("utf-8"))
            action = request.get("action", "")
            result = _start_route() if action == "start" else _cancel() if action == "cancel" else _status() if action == "status" else {"accepted": False, "state": "ERROR", "message": f"unknown action: {action}"}
        except Exception as exc:
            log.exception("route request failed")
            result = {"accepted": False, "state": "ERROR", "message": str(exc)}
        self.wfile.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))


class _UnixServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


@service.on_init
def init(cfg: dict):
    global _cfg
    _cfg = {
        "socket_path": str(cfg.get("socket_path", "/tmp/robonix-route-navigation.sock")),
        "nav_setup": str(cfg.get("nav_setup", "/home/nvidia/BPP/nav/install_ros2/setup.bash")),
        "config_path": str(cfg.get("config_path", "/home/nvidia/BPP/nav/src/cpp_nav/config/config.yaml")),
        "goals_path": str(cfg.get("goals_path", "/home/nvidia/BPP/nav/src/cpp_nav/config/goals.yaml")),
        "odom_ready_timeout": float(cfg.get("odom_ready_timeout", 15.0)),
    }
    if _cfg["odom_ready_timeout"] <= 0:
        return Err("odom_ready_timeout must be greater than zero")
    for key in ("nav_setup", "config_path", "goals_path"):
        if not os.path.exists(_cfg[key]):
            return Err(f"{key} does not exist: {_cfg[key]}")
    try:
        _goal_count()
    except Exception as exc:
        return Err(str(exc))
    return Ok()


@service.on_activate
def activate():
    global _server, _thread
    try:
        if os.path.exists(_cfg["socket_path"]):
            os.unlink(_cfg["socket_path"])
        _server = _UnixServer(_cfg["socket_path"], _Handler)
        _thread = threading.Thread(target=_server.serve_forever, name="route-navigation-socket", daemon=True)
        _thread.start()
        log.info("route control ready at %s", _cfg["socket_path"])
        return Ok()
    except Exception as exc:
        return Err(f"cannot start route control socket: {exc}")


@service.on_deactivate
def deactivate():
    _cancel()
    if _server is not None:
        _server.shutdown()
        _server.server_close()
    if os.path.exists(_cfg.get("socket_path", "")):
        os.unlink(_cfg["socket_path"])
    return Ok()


@service.on_shutdown
def shutdown():
    return deactivate()


if __name__ == "__main__":
    service.run()
