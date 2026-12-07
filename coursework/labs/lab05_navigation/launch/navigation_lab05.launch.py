from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    params_file = LaunchConfiguration("params_file")
    cmd_vel_topic = LaunchConfiguration("cmd_vel_topic")
    default_params = Path(__file__).resolve().parents[1] / "config/nav2_lab05_params.yaml"
    commands = [("cmd_vel", "/lab05/cmd_vel_nav")]
    nodes = [
        ("nav2_controller", "controller_server", commands),
        ("nav2_smoother", "smoother_server", []),
        ("nav2_planner", "planner_server", []),
        ("nav2_behaviors", "behavior_server", commands),
        ("nav2_velocity_smoother", "velocity_smoother", commands + [
            ("cmd_vel_smoothed", "/lab05/cmd_vel_smoothed"),
        ]),
        ("nav2_collision_monitor", "collision_monitor", [
            ("/lab05/cmd_vel_out", cmd_vel_topic),
        ]),
        ("nav2_bt_navigator", "bt_navigator", []),
    ]

    return LaunchDescription([
        DeclareLaunchArgument("params_file", default_value=str(default_params)),
        DeclareLaunchArgument(
            "cmd_vel_topic", default_value="/lab05/cmd_vel_check",
            description="Final Twist output. Set /cmd_vel to connect JetBot's twist_mux.",
        ),
        *[
            Node(
                package=package, executable=name, name=name, output="screen",
                parameters=[params_file], remappings=remappings,
            )
            for package, name, remappings in nodes
        ],
        Node(
            package="nav2_lifecycle_manager", executable="lifecycle_manager",
            name="lifecycle_manager_navigation", output="screen",
            parameters=[{"autostart": True, "node_names": [name for _, name, _ in nodes]}],
        ),
    ])
