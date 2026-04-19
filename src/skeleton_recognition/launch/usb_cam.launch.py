from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([

        Node(
            package='usb_cam',
            executable='usb_cam_node_exe',
            name='usb_cam',
            parameters=[{
                'video_device': '/dev/video0',  # 摄像头设备
                'image_width': 1280,           # 分辨率宽
                'image_height': 720,           # 分辨率高
                'pixel_format': 'yuyv',        # 改成yuyv
                'framerate': 30.0              # 帧率
            }],
            output='screen'
        )

    ])
