#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import rclpy
from rclpy.node import Node

from geometry_msgs.msg import Twist

import math
import time

import lcm

from chassis_lcm.lcm_types.navigationtmp import navigationtmp


class CmdVelToLCM(Node):

    def __init__(self):
        super().__init__("cmd_vel_to_lcm")

        # LCM配置
        self.lcm_url = (
            "udpm://239.255.76.67:7667?ttl=1"
        )

        self.channel = "NAV_CONTROL"

        self.lcm = lcm.LCM(
            self.lcm_url
        )

        self.declare_parameter("command_timeout_sec", 0.35)
        self.declare_parameter("stop_refresh_sec", 0.20)
        self.command_timeout_sec = max(
            0.05,
            float(self.get_parameter("command_timeout_sec").value),
        )
        self.stop_refresh_sec = max(
            0.05,
            float(self.get_parameter("stop_refresh_sec").value),
        )
        self.last_command_time = None
        self.last_stop_time = 0.0
        self.watchdog_active = False


        # 订阅ROS2 cmd_vel
        self.sub = self.create_subscription(
            Twist,
            "/cmd_vel",
            self.cmd_vel_callback,
            10
        )

        # The lower controller may retain its last LCM command.  Keep sending
        # zero velocity whenever ROS navigation stops publishing so a dead or
        # Ctrl+C'ed navigation process cannot leave the robot walking.
        self.watchdog_timer = self.create_timer(
            0.05,
            self.watchdog_callback,
        )


        self.get_logger().info(
            "cmd_vel -> NAV_CONTROL LCM bridge started"
        )


    def publish_lcm_velocity(self, vx, vy, wz):
        values = (float(vx), float(vy), float(wz))
        if not all(math.isfinite(value) for value in values):
            self.get_logger().error("Rejected non-finite /cmd_vel command")
            return False

        lcm_msg = navigationtmp()


        # --------------------------
        # ROS cmd_vel
        #
        # linear.x  前后
        # linear.y  横移
        # angular.z 转向
        #
        # --------------------------

        lcm_msg.velocity[0] = values[0]
        lcm_msg.velocity[1] = values[1]

        # Robonix约定:
        # velocity[2] = wz
        lcm_msg.velocity[2] = values[2]


        lcm_msg.yaw_velocity = 0.0
        lcm_msg.yaw_cmd = 0.0


        # config.spec:
        # walk_state = 0
        lcm_msg.state = 0


        self.lcm.publish(
            self.channel,
            lcm_msg.encode()
        )

        return True


    def cmd_vel_callback(self, msg):
        if not self.publish_lcm_velocity(
            msg.linear.x,
            msg.linear.y,
            msg.angular.z,
        ):
            self.publish_stop()
            return

        self.last_command_time = time.monotonic()
        self.watchdog_active = False


        self.get_logger().info(
            "LCM NAV_CONTROL "
            f"vx={msg.linear.x:.3f} "
            f"vy={msg.linear.y:.3f} "
            f"wz={msg.angular.z:.3f}"
        )


    def publish_stop(self):
        self.publish_lcm_velocity(0.0, 0.0, 0.0)
        self.last_stop_time = time.monotonic()


    def watchdog_callback(self):
        now = time.monotonic()
        command_stale = (
            self.last_command_time is None
            or now - self.last_command_time > self.command_timeout_sec
        )
        if not command_stale:
            return

        if not self.watchdog_active:
            self.get_logger().warning(
                "cmd_vel timeout: forcing NAV_CONTROL zero velocity"
            )
            self.watchdog_active = True
        if now - self.last_stop_time >= self.stop_refresh_sec:
            self.publish_stop()


    def publish_stop_frames(self, count=10, interval_sec=0.02):
        for _ in range(max(1, int(count))):
            try:
                self.publish_stop()
            except Exception as exc:
                self.get_logger().error(f"Failed to publish stop frame: {exc}")
            time.sleep(max(0.001, float(interval_sec)))


def main(args=None):

    rclpy.init(args=args)

    node = CmdVelToLCM()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.publish_stop_frames()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
