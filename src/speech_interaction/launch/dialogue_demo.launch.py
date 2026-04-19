from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='speech_interaction',
            executable='fake_dialogue_node',
            name='fake_dialogue_node',
            output='screen',
            parameters=[
                {'backend': 'rule'}
            ]
        ),
        Node(
            package='speech_interaction',
            executable='interaction_manager_node',
            name='interaction_manager_node',
            output='screen',
            parameters=[
                {'request_cooldown': 0.2},
                {'dialogue_timeout': 4.0},
                {'allowed_actions': ['NONE', 'WAVE_BACK', 'OPEN_ARMS', 'POINT_FRONT']}
            ]
        ),
    ])
