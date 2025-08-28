#!/usr/bin/env python3
"""
Launch file for robot data collection
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    # Declare launch arguments
    environment_arg = DeclareLaunchArgument(
        'environment',
        default_value='simulation',
        choices=['simulation', 'reality'],
        description='Environment type (simulation or reality)'
    )
    
    duration_arg = DeclareLaunchArgument(
        'duration',
        default_value='30',
        description='Data collection duration in seconds'
    )
    
    output_arg = DeclareLaunchArgument(
        'output',
        default_value='',
        description='Output directory (default: auto-generated)'
    )
    
    # Data collection process
    collect_process = ExecuteProcess(
        cmd=['python3', 
             '/opt/ros/jazzy/lib/helhest_debug/collect_robot_data.py',
             '--environment', LaunchConfiguration('environment'),
             '--duration', LaunchConfiguration('duration'),
             '--output', LaunchConfiguration('output')],
        output='screen'
    )
    
    return LaunchDescription([
        environment_arg,
        duration_arg,
        output_arg,
        collect_process,
    ])