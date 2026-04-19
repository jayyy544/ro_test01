from setuptools import find_packages, setup
from glob import glob
import os

package_name = 'skeleton_recognition'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools','opencv-python','mediapipe','numpy','cv_bridge'],
    zip_safe=True,
    maintainer='lu',
    maintainer_email='lu@todo.todo',
    description='Skeleton recognition ROS2 package',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
        	'skeleton_node = skeleton_recognition.skeleton_node:main',
        ],
    },
)
