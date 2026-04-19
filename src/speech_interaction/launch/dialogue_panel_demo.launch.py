from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    backend = LaunchConfiguration('backend')
    request_cooldown = LaunchConfiguration('request_cooldown')
    dialogue_timeout = LaunchConfiguration('dialogue_timeout')
    recent_action_timeout = LaunchConfiguration('recent_action_timeout')

    return LaunchDescription([
        DeclareLaunchArgument(
            'backend',
            default_value='rule'
        ),
        DeclareLaunchArgument(
            'request_cooldown',
            default_value='0.2'
        ),
        DeclareLaunchArgument(
            'dialogue_timeout',
            default_value='4.0'
        ),
        DeclareLaunchArgument(
            'recent_action_timeout',
            default_value='3.0'
        ),

        Node(
            package='speech_interaction',
            executable='fake_dialogue_node',
            name='fake_dialogue_node',
            output='screen',
            parameters=[
                {'backend': backend}
            ]
        ),
        Node(
            package='speech_interaction',
            executable='interaction_manager_node',
            name='interaction_manager_node',
            output='screen',
            parameters=[
                {'request_cooldown': request_cooldown},
                {'dialogue_timeout': dialogue_timeout},
                {'recent_action_timeout': recent_action_timeout},
                {'allowed_actions': ['NONE', 'WAVE_BACK', 'OPEN_ARMS', 'POINT_FRONT']}
            ]
        ),
        Node(
            package='speech_interaction',
            executable='status_panel_node',
            name='status_panel_node',
            output='screen'
        ),
    ])
