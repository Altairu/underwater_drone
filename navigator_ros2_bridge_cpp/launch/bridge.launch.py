import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    # C++ ブリッジノード
    navigator_node = Node(
        package='navigator_ros2_bridge_cpp',
        executable='navigator_hardware_node',
        name='navigator_hardware_node',
        output='screen'
    )

    # rosbridge_websocket のインクルード
    rosbridge_launch_dir = os.path.join(
        get_package_share_directory('rosbridge_server'),
        'launch'
    )
    rosbridge_launch = IncludeLaunchDescription(
        AnyLaunchDescriptionSource(
            os.path.join(rosbridge_launch_dir, 'rosbridge_websocket_launch.xml')
        )
    )

    return LaunchDescription([
        navigator_node,
        rosbridge_launch
    ])
