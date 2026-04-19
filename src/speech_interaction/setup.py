from setuptools import setup, find_packages
from glob import glob
import os

package_name = 'speech_interaction'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
         ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
         glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='fob',
    maintainer_email='fob@todo.todo',
    description='Speech interaction package for ROS2',
    license='MIT',
    entry_points={
        'console_scripts': [
            'voice_asr_node = speech_interaction.voice_asr_node:main',
            'interaction_manager_node = speech_interaction.interaction_manager_node:main',
            'voice_tts_node = speech_interaction.voice_tts_node:main',
            'interaction_manager = speech_interaction.interaction_manager_node:main',
            'fake_dialogue_node = speech_interaction.fake_dialogue_node:main',
            'status_panel_node = speech_interaction.status_panel_node:main',
        ],
    },
)
