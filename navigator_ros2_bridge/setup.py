from setuptools import find_packages, setup

package_name = 'navigator_ros2_bridge'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        # ament インデックスへの登録
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        # package.xml の配置
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='underwater_drone',
    maintainer_email='todo@example.com',
    description='Blue Robotics Navigator ROS 2 ブリッジ',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            # ros2 run navigator_ros2_bridge navigator_hardware_node で起動
            'navigator_hardware_node = navigator_ros2_bridge.navigator_hardware_node:main',
        ],
    },
)
