#!/usr/bin/env python3
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch.substitutions import Command, PathJoinSubstitution

def generate_launch_description():

    pkg_share = get_package_share_directory('donar_robot_description')

    # Xacro file
    xacro_file = PathJoinSubstitution([pkg_share, 'urdf', 'donar_robot.xacro'])

    # Convert Xacro → URDF
    robot_description = {
        'robot_description': Command(['xacro ', xacro_file])
    }

    # World file
    world_file = os.path.join(pkg_share, 'worlds', 'empty_world.sdf')

    # Fix resource path (important for meshes)
    set_gazebo_path = SetEnvironmentVariable(
        name='GZ_SIM_RESOURCE_PATH',
        value=os.path.dirname(pkg_share)
    )

    # Launch Gazebo
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(
                get_package_share_directory('ros_gz_sim'),
                'launch',
                'gz_sim.launch.py'
            )
        ]),
        launch_arguments={'gz_args': world_file + ' -r'}.items()
    )

    # Spawn robot using URDF (NOT SDF)
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', 'donar_robot',
            '-x', '0', '-y', '0', '-z', '0.15'
        ],
        output='screen'
    )

    # Robot State Publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[robot_description, {'use_sim_time': True}]
    )

    # Bridge
    bridge = Node(
    package='ros_gz_bridge',
    executable='parameter_bridge',
    arguments=[
        '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock',
        # ] = ROS → Gazebo (cmd_vel goes INTO Gazebo)
        '/donar_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
        '/donar_robot/odometry@nav_msgs/msg/Odometry[ignition.msgs.Odometry',
        '/joint_states@sensor_msgs/msg/JointState[ignition.msgs.Model',
        '/tf@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V',
        '/tf_static@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V'
    ],
    output='screen'
)


    return LaunchDescription([
        set_gazebo_path,
        gazebo,
        robot_state_publisher,
        spawn_robot,
        bridge
    ])