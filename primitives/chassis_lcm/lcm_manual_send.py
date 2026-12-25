#!/usr/bin/env python3

import sys
import time
import lcm

from chassis_lcm.lcm_types.navigationtmp import navigationtmp


LCM_URL = "udpm://239.255.76.67:7667?ttl=1"
DEFAULT_CHANNEL = "NAV_CONTROL"


if __name__ == "__main__":

    # Arguments:
    # channel vx vy wz state count

    channel = DEFAULT_CHANNEL
    vx = 0.0
    vy = 0.0
    wz = 0.0
    state = 0
    count = 10


    if len(sys.argv) >= 2:
        channel = sys.argv[1]

    if len(sys.argv) >= 3:
        vx = float(sys.argv[2])

    if len(sys.argv) >= 4:
        vy = float(sys.argv[3])

    if len(sys.argv) >= 5:
        wz = float(sys.argv[4])

    if len(sys.argv) >= 6:
        state = int(sys.argv[5])

    if len(sys.argv) >= 7:
        count = int(sys.argv[6])


    lc = lcm.LCM(LCM_URL)


    msg = navigationtmp()

    msg.velocity[0] = vx
    msg.velocity[1] = vy
    msg.velocity[2] = wz

    msg.yaw_velocity = 0.0
    msg.yaw_cmd = 0.0

    msg.state = state


    print("Send arguments:")
    print("channel:", channel)
    print("velocity:", msg.velocity)
    print("state:", state)
    print("count:", count)


    for i in range(count):

        lc.publish(
            channel,
            msg.encode()
        )

        print(
            f"send {i+1}/{count}"
        )

        time.sleep(0.1)
