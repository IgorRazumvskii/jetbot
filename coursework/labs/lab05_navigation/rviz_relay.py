"""Relay navigation topics between JetBot Humble and laptop Jazzy over SSH."""

import argparse
import base64
from functools import partial
import subprocess
import sys
import threading
import time

from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid, Path
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.serialization import deserialize_message, serialize_message
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage


TELEMETRY = {
    "/tf": TFMessage,
    "/tf_static": TFMessage,
    "/map": OccupancyGrid,
    "/global_costmap/costmap": OccupancyGrid,
    "/local_costmap/costmap": OccupancyGrid,
    "/scan": LaserScan,
    "/plan": Path,
}
POSES = {"/goal_pose": PoseStamped, "/initialpose": PoseWithCovarianceStamped}
PREFIX = b"lab05\t"


def qos(topic, *, subscribe):
    if topic == "/tf_static" or topic == "/map" or topic.endswith("/costmap"):
        return QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    if subscribe and topic in TELEMETRY:
        return QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
    return QoSProfile(depth=10)


def write_packet(stream, topic, message):
    sent_at = str(time.time_ns()).encode()
    payload = base64.b64encode(serialize_message(message))
    stream.write(PREFIX + topic.encode() + b"\t" + sent_at + b"\t" + payload + b"\n")
    stream.flush()


def shift_stamp(header, offset):
    stamp = header.stamp
    nanoseconds = stamp.sec * 1_000_000_000 + stamp.nanosec
    if nanoseconds:
        stamp.sec, stamp.nanosec = divmod(nanoseconds + offset, 1_000_000_000)


def receive_packets(node, stream, topics, publishers, closed):
    clock_offset = None
    try:
        for line in stream:
            if closed.is_set():
                break
            if not line.startswith(PREFIX):
                continue
            key, sent_at, payload = line[len(PREFIX):].split(b"\t", maxsplit=2)
            topic = key.decode()
            message = deserialize_message(base64.b64decode(payload.strip(), validate=True), topics[topic])
            if topic in POSES and message.header.frame_id != "map":
                continue
            now = node.get_clock().now()
            if topic in POSES:
                message.header.stamp = now.to_msg()
            else:
                # Preserve the timing between scans, odometry and SLAM's future-dated TF.
                offset = now.nanoseconds - int(sent_at)
                clock_offset = offset if clock_offset is None else min(clock_offset, offset)
            if topic == "/tf":
                for transform in message.transforms:
                    shift_stamp(transform.header, clock_offset)
            elif topic not in POSES and topic != "/tf_static":
                shift_stamp(message.header, clock_offset)
                if topic == "/plan":
                    for pose in message.poses:
                        shift_stamp(pose.header, clock_offset)
            publishers[topic].publish(message)
    finally:
        closed.set()


def relay(node, download, upload, *, robot):
    incoming, outgoing = (POSES, TELEMETRY) if robot else (TELEMETRY, POSES)
    closed = threading.Event()
    publishers = {
        topic: node.create_publisher(kind, topic, qos(topic, subscribe=False))
        for topic, kind in incoming.items()
    }
    for topic, kind in outgoing.items():
        node.create_subscription(
            kind, topic, partial(write_packet, upload, topic), qos(topic, subscribe=True),
        )
    reader = threading.Thread(
        target=receive_packets, args=(node, download, incoming, publishers, closed), daemon=True,
    )
    reader.start()
    try:
        while rclpy.ok() and not closed.is_set():
            rclpy.spin_once(node, timeout_sec=0.1)
    finally:
        closed.set()


def laptop(node, target, control_path):
    command = ["/usr/bin/ssh", "-T", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes"]
    if control_path:
        command.extend(["-S", control_path, "-o", "BatchMode=yes"])
    command.extend([
        target,
        "cd ~/robotics-course && ./dockers/scripts/ros.sh "
        "python3 -u /course/runtime/lab05/rviz_relay.py robot",
    ])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as ssh:
        try:
            relay(node, ssh.stdout, ssh.stdin, robot=False)
        finally:
            ssh.stdin.close()
            try:
                ssh.wait(timeout=3)
            except subprocess.TimeoutExpired:
                ssh.terminate()
        if ssh.returncode:
            raise SystemExit(ssh.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("side", choices=["robot", "laptop"])
    parser.add_argument("--target", default="jetbot@192.168.50.206")
    parser.add_argument("--control-path")
    args = parser.parse_args()
    rclpy.init(args=[])
    node = rclpy.create_node(f"lab05_relay_{args.side}")
    try:
        if args.side == "robot":
            relay(node, sys.stdin.buffer, sys.stdout.buffer, robot=True)
        else:
            laptop(node, args.target, args.control_path)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
