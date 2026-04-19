from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    backend = LaunchConfiguration('backend')
    asr_device = LaunchConfiguration('asr_device')
    asr_samplerate = LaunchConfiguration('asr_samplerate')
    request_cooldown = LaunchConfiguration('request_cooldown')
    dialogue_timeout = LaunchConfiguration('dialogue_timeout')
    recent_action_timeout = LaunchConfiguration('recent_action_timeout')

    return LaunchDescription([
        DeclareLaunchArgument(
            'backend',
            default_value='rule'
        ),
        DeclareLaunchArgument(
            'asr_device',
            default_value='5'
        ),
        DeclareLaunchArgument(
            'asr_samplerate',
            default_value='44100'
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

        # 1. 骨架识别
        Node(
            package='skeleton_recognition',
            executable='skeleton_node',
            name='skeleton_node',
            output='screen'
        ),

        # 2. 语音识别
        Node(
            package='speech_interaction',
            executable='voice_asr_node',
            name='voice_asr_node',
            output='screen',
            parameters=[
                {'device': asr_device},
                {'samplerate': asr_samplerate}
            ]
        ),

        # 3. 对话决策
        Node(
            package='speech_interaction',
            executable='fake_dialogue_node',
            name='fake_dialogue_node',
            output='screen',
            parameters=[
                {'backend': backend}
            ]
        ),

        # 4. 交互管理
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

        # 5. 语音播报
        Node(
            package='speech_interaction',
            executable='voice_tts_node',
            name='voice_tts_node',
            output='screen'
        ),

        # 6. 调试面板
        Node(
            package='speech_interaction',
            executable='status_panel_node',
            name='status_panel_node',
            output='screen'
        ),
    ])
