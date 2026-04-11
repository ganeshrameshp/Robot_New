import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
    SetEnvironmentVariable,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessStart
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def generate_launch_description():
    pkg_name = "donar_robot_description"
    pkg_share = get_package_share_directory(pkg_name)
    use_sim_time = {"use_sim_time": True}
    spawn_x = LaunchConfiguration("spawn_x")
    spawn_y = LaunchConfiguration("spawn_y")
    spawn_z = LaunchConfiguration("spawn_z")
    spawn_yaw = LaunchConfiguration("spawn_yaw")

    # Resource Path for Meshes
    pkg_parent = os.path.dirname(pkg_share)
    ign_resource_path = SetEnvironmentVariable(
        name="IGN_GAZEBO_RESOURCE_PATH",
        value=pkg_parent + ":" + os.environ.get("IGN_GAZEBO_RESOURCE_PATH", ""),
    )
    gz_resource_path = SetEnvironmentVariable(
        name="GZ_SIM_RESOURCE_PATH",
        value=pkg_parent + ":" + os.environ.get("GZ_SIM_RESOURCE_PATH", ""),
    )

    # Robot Description
    xacro_file = os.path.join(pkg_share, "urdf", "donar_robot.xacro")
    robot_description_config = xacro.process_file(xacro_file)
    robot_description = {"robot_description": robot_description_config.toxml()}

    # Gazebo Sim
    ros_gz_sim_share = get_package_share_directory("ros_gz_sim")
    gazebo_launch = os.path.join(ros_gz_sim_share, "launch", "gz_sim.launch.py")
    world_file = os.path.join(pkg_share, "worlds", "warehouse_world.sdf")
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gazebo_launch),
        launch_arguments={"gz_args": f"-r {world_file}"}.items(),
    )

    # Robot State Publisher
    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="screen",
        parameters=[robot_description, use_sim_time],
    )

    # Publish neutral wheel joint states for RViz. The imported CAD wheel meshes
    # are offset inside their link frames, so showing simulated wheel rotation in
    # RViz makes the meshes appear to swing away from the robot even though
    # Gazebo renders the model correctly.
    joint_state_publisher = Node(
        package="joint_state_publisher",
        executable="joint_state_publisher",
        output="screen",
        parameters=[
            robot_description,
            use_sim_time,
            {
                "rate": 50.0,
                "publish_default_positions": True,
                "zeros": {
                    "left_wheel_joint": 0.0,
                    "right_wheel_joint": 0.0,
                },
            },
        ],
    )

    # Spawn Robot — waits for RSP to start, then adds a 5s buffer for Gazebo to be ready
    spawn_robot = RegisterEventHandler(
        event_handler=OnProcessStart(
            target_action=robot_state_publisher,
            on_start=[
                TimerAction(
                    period=5.0,
                    actions=[
                        Node(
                            package="ros_gz_sim",
                            executable="create",
                            arguments=[
                                "-topic",
                                "/robot_description",
                                "-name",
                                "donar_robot",
                                "-x",
                                spawn_x,
                                "-y",
                                spawn_y,
                                "-z",
                                spawn_z,
                                "-Y",
                                spawn_yaw,
                            ],
                            output="screen",
                        )
                    ],
                )
            ],
        )
    )

    # Parameter Bridge
    parameter_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        parameters=[use_sim_time],
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock",
            "/donar_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist",
            "/donar_robot/odometry@nav_msgs/msg/Odometry[ignition.msgs.Odometry",
            "/tf@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V",
            "/donar_robot/lidar@sensor_msgs/msg/LaserScan[ignition.msgs.LaserScan",
            "/donar_robot/lidar/points@sensor_msgs/msg/PointCloud2[ignition.msgs.PointCloudPacked",
        ],
        output="screen",
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "spawn_x",
                default_value="0.0",
                description="Robot spawn X position in the warehouse world.",
            ),
            DeclareLaunchArgument(
                "spawn_y",
                default_value="-5.45",
                description="Robot spawn Y position between the two security fences.",
            ),
            DeclareLaunchArgument(
                "spawn_z",
                default_value="0.15",
                description="Robot spawn Z position above the floor.",
            ),
            DeclareLaunchArgument(
                "spawn_yaw",
                default_value="1.57",
                description="Robot spawn yaw in radians.",
            ),
            ign_resource_path,
            gz_resource_path,
            gazebo,
            robot_state_publisher,
            joint_state_publisher,
            spawn_robot,
            parameter_bridge,
        ]
    )
