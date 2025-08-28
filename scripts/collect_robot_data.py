#!/usr/bin/env python3
"""
Helhest Robot Data Collection Tool
Collects comprehensive system data for simulation vs reality comparison
"""

import os
import sys
import json
import yaml
import subprocess
import time
import zipfile
import argparse
import datetime
import psutil
import threading
from pathlib import Path
from collections import defaultdict

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rcl_interfaces.srv import GetParameters, ListParameters
from tf2_ros import TransformListener, Buffer
from rosbag2_py import SequentialWriter, StorageOptions, ConverterOptions
from sensor_msgs.msg import Image, PointCloud2, Imu, NavSatFix, LaserScan
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


class RobotDataCollector(Node):
    def __init__(self, output_dir, environment_name, duration=30):
        super().__init__('robot_data_collector')
        
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.environment_name = environment_name
        self.duration = duration
        
        self.get_logger().info(f'Collecting data for {environment_name}')
        self.get_logger().info(f'Output directory: {output_dir}')
        
        # TF buffer for transform collection
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        
        # Data storage
        self.data = {
            'environment': environment_name,
            'timestamp': datetime.datetime.now().isoformat(),
            'ros_version': self.get_ros_version(),
            'system_info': self.get_system_info(),
            'topics': {},
            'nodes': {},
            'parameters': {},
            'services': {},
            'tf_tree': {},
            'topic_statistics': defaultdict(dict),
            'sensor_data_samples': {},
        }
        
        # Topic monitoring
        self.topic_counters = defaultdict(int)
        self.topic_last_time = defaultdict(float)
        self.topic_frequencies = defaultdict(list)
        self.monitoring = True

    def get_ros_version(self):
        """Get ROS version and distribution info"""
        try:
            result = subprocess.run(['ros2', '--version'], 
                                  capture_output=True, text=True)
            return result.stdout.strip()
        except:
            return "Unknown"

    def get_system_info(self):
        """Collect system information"""
        uname = os.uname()
        return {
            'platform': uname.sysname,
            'architecture': uname.machine,
            'processor': getattr(uname, 'processor', uname.machine),  # processor not available on all systems
            'hostname': uname.nodename,
            'cpu_count': psutil.cpu_count(),
            'memory_gb': round(psutil.virtual_memory().total / (1024**3), 2),
            'disk_usage_gb': round(psutil.disk_usage('/').used / (1024**3), 2),
        }

    def collect_topics(self):
        """Collect all topics and their types"""
        self.get_logger().info('Collecting topics...')
        try:
            result = subprocess.run(['ros2', 'topic', 'list', '-t'], 
                                  capture_output=True, text=True)
            
            for line in result.stdout.strip().split('\n'):
                if line and '[' in line:
                    parts = line.split()
                    topic = parts[0]
                    msg_type = parts[1].strip('[]')
                    
                    self.data['topics'][topic] = {
                        'type': msg_type,
                        'publishers': self.get_topic_publishers(topic),
                        'subscribers': self.get_topic_subscribers(topic),
                    }
                    
                    # Get topic info
                    info = self.get_topic_info(topic)
                    if info:
                        self.data['topics'][topic].update(info)
                        
        except Exception as e:
            self.get_logger().error(f'Error collecting topics: {e}')

    def get_topic_publishers(self, topic):
        """Get publishers for a topic"""
        try:
            result = subprocess.run(['ros2', 'topic', 'info', topic, '-v'],
                                  capture_output=True, text=True)
            publishers = []
            in_publishers = False
            for line in result.stdout.split('\n'):
                if 'Publisher count:' in line:
                    in_publishers = True
                elif 'Subscription count:' in line:
                    in_publishers = False
                elif in_publishers and 'Node name:' in line:
                    publishers.append(line.split(':')[1].strip())
            return publishers
        except:
            return []

    def get_topic_subscribers(self, topic):
        """Get subscribers for a topic"""
        try:
            result = subprocess.run(['ros2', 'topic', 'info', topic, '-v'],
                                  capture_output=True, text=True)
            subscribers = []
            in_subscribers = False
            for line in result.stdout.split('\n'):
                if 'Subscription count:' in line:
                    in_subscribers = True
                elif in_subscribers and 'Node name:' in line:
                    subscribers.append(line.split(':')[1].strip())
            return subscribers
        except:
            return []

    def get_topic_info(self, topic):
        """Get detailed topic information"""
        try:
            result = subprocess.run(['ros2', 'topic', 'bw', topic],
                                  capture_output=True, text=True, timeout=2)
            if 'average:' in result.stdout:
                for line in result.stdout.split('\n'):
                    if 'average:' in line:
                        return {'bandwidth': line.split(':')[1].strip()}
        except:
            pass
        return {}

    def monitor_topic_frequencies(self):
        """Monitor topic publishing frequencies"""
        self.get_logger().info('Monitoring topic frequencies...')
        
        # Create subscriptions for common sensor topics
        sensor_topics = [
            ('/imu/data', Imu),
            ('/camera/image_raw', Image),
            ('/points', PointCloud2),
            ('/scan', LaserScan),
            ('/odom', Odometry),
            ('/cmd_vel', Twist),
            ('/gps/fix', NavSatFix),
        ]
        
        subscriptions = []
        for topic, msg_type in sensor_topics:
            try:
                # Check if topic exists
                topic_list = self.get_topic_names_and_types()
                topic_exists = any(t == topic for t, _ in topic_list)
                
                if topic_exists:
                    sub = self.create_subscription(
                        msg_type, topic, 
                        lambda msg, t=topic: self.topic_callback(t, msg),
                        10
                    )
                    subscriptions.append(sub)
                    self.get_logger().info(f'Monitoring {topic}')
            except Exception as e:
                self.get_logger().warn(f'Could not monitor {topic}: {e}')
        
        # Monitor for specified duration
        start_time = time.time()
        while time.time() - start_time < self.duration and self.monitoring:
            time.sleep(0.1)
        
        # Calculate average frequencies
        for topic, times in self.topic_frequencies.items():
            if len(times) > 1:
                diffs = [times[i] - times[i-1] for i in range(1, len(times))]
                avg_period = sum(diffs) / len(diffs)
                avg_freq = 1.0 / avg_period if avg_period > 0 else 0
                self.data['topic_statistics'][topic] = {
                    'frequency_hz': round(avg_freq, 2),
                    'message_count': len(times),
                    'monitoring_duration': self.duration
                }

    def topic_callback(self, topic_name, msg):
        """Callback for topic monitoring"""
        current_time = time.time()
        self.topic_counters[topic_name] += 1
        self.topic_frequencies[topic_name].append(current_time)
        
        # Store sample data for first few messages
        if self.topic_counters[topic_name] <= 3:
            if topic_name not in self.data['sensor_data_samples']:
                self.data['sensor_data_samples'][topic_name] = []
            
            # Store simplified message data
            try:
                if hasattr(msg, '__slots__'):
                    sample = {}
                    for slot in msg.__slots__:
                        if not slot.startswith('_'):
                            value = getattr(msg, slot)
                            if hasattr(value, '__slots__'):
                                # Nested message - just store type
                                sample[slot] = str(type(value).__name__)
                            elif isinstance(value, (list, tuple)) and len(value) > 10:
                                # Large array - store size info
                                sample[slot] = f"array[{len(value)}]"
                            else:
                                sample[slot] = str(value)[:100]  # Limit string length
                    self.data['sensor_data_samples'][topic_name].append(sample)
            except Exception as e:
                self.get_logger().warn(f'Could not sample {topic_name}: {e}')

    def collect_nodes(self):
        """Collect all active nodes"""
        self.get_logger().info('Collecting nodes...')
        try:
            result = subprocess.run(['ros2', 'node', 'list'], 
                                  capture_output=True, text=True)
            
            nodes = result.stdout.strip().split('\n')
            for node in nodes:
                if node:
                    self.data['nodes'][node] = {
                        'namespace': node.rsplit('/', 1)[0] or '/',
                        'name': node.rsplit('/', 1)[-1]
                    }
                    
                    # Get node info
                    info_result = subprocess.run(['ros2', 'node', 'info', node],
                                               capture_output=True, text=True)
                    self.data['nodes'][node]['info'] = info_result.stdout
                    
        except Exception as e:
            self.get_logger().error(f'Error collecting nodes: {e}')

    def collect_parameters(self):
        """Collect parameters from all nodes"""
        self.get_logger().info('Collecting parameters...')
        
        for node_name in self.data['nodes'].keys():
            try:
                # Get parameter list
                result = subprocess.run(['ros2', 'param', 'list', node_name],
                                      capture_output=True, text=True)
                
                if result.returncode == 0:
                    params = result.stdout.strip().split('\n')
                    self.data['parameters'][node_name] = {}
                    
                    for param in params:
                        if param and param.strip():
                            # Get parameter value
                            value_result = subprocess.run(
                                ['ros2', 'param', 'get', node_name, param.strip()],
                                capture_output=True, text=True
                            )
                            if value_result.returncode == 0:
                                self.data['parameters'][node_name][param.strip()] = \
                                    value_result.stdout.strip()
                            
            except Exception as e:
                self.get_logger().warn(f'Could not get parameters for {node_name}: {e}')

    def collect_services(self):
        """Collect all services"""
        self.get_logger().info('Collecting services...')
        try:
            result = subprocess.run(['ros2', 'service', 'list', '-t'],
                                  capture_output=True, text=True)
            
            for line in result.stdout.strip().split('\n'):
                if line and '[' in line:
                    parts = line.split()
                    service = parts[0]
                    srv_type = parts[1].strip('[]')
                    self.data['services'][service] = {'type': srv_type}
                    
        except Exception as e:
            self.get_logger().error(f'Error collecting services: {e}')

    def collect_tf_tree(self):
        """Collect TF tree structure"""
        self.get_logger().info('Collecting TF tree...')
        
        try:
            # Get all frames
            frames = self.tf_buffer.all_frames_as_yaml()
            self.data['tf_tree']['raw'] = frames
            
            # Parse frame relationships
            frame_dict = yaml.safe_load(frames)
            self.data['tf_tree']['frames'] = {}
            
            for frame_name, frame_info in frame_dict.items():
                self.data['tf_tree']['frames'][frame_name] = {
                    'parent': frame_info.get('parent', ''),
                    'broadcaster': frame_info.get('broadcaster', ''),
                    'average_rate': frame_info.get('average_rate', 0),
                    'buffer_length': frame_info.get('buffer_length', 0),
                }
                
                # Try to get latest transform
                try:
                    if frame_info.get('parent'):
                        transform = self.tf_buffer.lookup_transform(
                            frame_info['parent'], frame_name,
                            rclpy.time.Time(), timeout=rclpy.duration.Duration(seconds=1.0)
                        )
                        
                        self.data['tf_tree']['frames'][frame_name]['transform'] = {
                            'translation': {
                                'x': transform.transform.translation.x,
                                'y': transform.transform.translation.y,
                                'z': transform.transform.translation.z,
                            },
                            'rotation': {
                                'x': transform.transform.rotation.x,
                                'y': transform.transform.rotation.y,
                                'z': transform.transform.rotation.z,
                                'w': transform.transform.rotation.w,
                            }
                        }
                except:
                    pass
                    
        except Exception as e:
            self.get_logger().error(f'Error collecting TF tree: {e}')

    def record_rosbag(self):
        """Record a rosbag for specified duration"""
        self.get_logger().info(f'Recording rosbag for {self.duration} seconds...')
        
        bag_path = self.output_dir / 'rosbag'
        bag_path.mkdir(exist_ok=True)
        
        try:
            # Use ros2 bag record command
            process = subprocess.Popen([
                'ros2', 'bag', 'record', '-a',
                '--max-cache-size', '0',
                '-o', str(bag_path / 'recording')
            ])
            
            # Record for specified duration
            time.sleep(self.duration)
            
            # Stop recording
            process.terminate()
            process.wait(timeout=5)
            
            self.get_logger().info('Rosbag recording completed')
            
        except Exception as e:
            self.get_logger().error(f'Error recording rosbag: {e}')

    def save_data(self):
        """Save all collected data"""
        self.get_logger().info('Saving collected data...')
        
        # Save main data as JSON
        json_file = self.output_dir / 'robot_data.json'
        with open(json_file, 'w') as f:
            json.dump(self.data, f, indent=2, default=str)
        
        # Save as YAML for easier reading
        yaml_file = self.output_dir / 'robot_data.yaml'
        with open(yaml_file, 'w') as f:
            yaml.dump(self.data, f, default_flow_style=False)
        
        # Save topic list
        topic_file = self.output_dir / 'topics.txt'
        with open(topic_file, 'w') as f:
            for topic, info in self.data['topics'].items():
                f.write(f"{topic} [{info['type']}]\n")
        
        # Save node list
        node_file = self.output_dir / 'nodes.txt'
        with open(node_file, 'w') as f:
            for node in self.data['nodes'].keys():
                f.write(f"{node}\n")
        
        # Save TF tree as DOT file
        dot_file = self.output_dir / 'tf_tree.dot'
        with open(dot_file, 'w') as f:
            f.write("digraph TF {\n")
            for frame, info in self.data['tf_tree'].get('frames', {}).items():
                if info['parent']:
                    f.write(f'  "{info["parent"]}" -> "{frame}";\n')
            f.write("}\n")
        
        # Create summary report
        self.create_summary_report()

    def create_summary_report(self):
        """Create a human-readable summary report"""
        report_file = self.output_dir / 'summary_report.txt'
        
        with open(report_file, 'w') as f:
            f.write(f"ROBOT DATA COLLECTION REPORT\n")
            f.write(f"{'='*50}\n\n")
            f.write(f"Environment: {self.environment_name}\n")
            f.write(f"Timestamp: {self.data['timestamp']}\n")
            f.write(f"ROS Version: {self.data['ros_version']}\n\n")
            
            f.write(f"SYSTEM INFO\n")
            f.write(f"{'-'*30}\n")
            for key, value in self.data['system_info'].items():
                f.write(f"  {key}: {value}\n")
            f.write("\n")
            
            f.write(f"ROS STATISTICS\n")
            f.write(f"{'-'*30}\n")
            f.write(f"  Total Topics: {len(self.data['topics'])}\n")
            f.write(f"  Total Nodes: {len(self.data['nodes'])}\n")
            f.write(f"  Total Services: {len(self.data['services'])}\n")
            f.write(f"  TF Frames: {len(self.data['tf_tree'].get('frames', {}))}\n\n")
            
            f.write(f"TOPIC FREQUENCIES\n")
            f.write(f"{'-'*30}\n")
            for topic, stats in self.data['topic_statistics'].items():
                f.write(f"  {topic}: {stats['frequency_hz']} Hz\n")
            f.write("\n")
            
            f.write(f"KEY SENSOR TOPICS\n")
            f.write(f"{'-'*30}\n")
            sensor_keywords = ['imu', 'camera', 'lidar', 'gps', 'odom', 'scan', 'points']
            for topic, info in self.data['topics'].items():
                if any(keyword in topic.lower() for keyword in sensor_keywords):
                    f.write(f"  {topic} [{info['type']}]\n")

    def create_zip_archive(self):
        """Create a zip archive of all collected data"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_name = f"{self.environment_name}_{timestamp}.zip"
        zip_path = self.output_dir.parent / zip_name
        
        self.get_logger().info(f'Creating zip archive: {zip_path}')
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in self.output_dir.rglob('*'):
                if file_path.is_file():
                    arcname = file_path.relative_to(self.output_dir.parent)
                    zipf.write(file_path, arcname)
        
        self.get_logger().info(f'Archive created: {zip_path}')
        return zip_path

    def run_collection(self):
        """Run the complete data collection process"""
        try:
            # Start monitoring thread
            monitor_thread = threading.Thread(target=self.monitor_topic_frequencies)
            monitor_thread.start()
            
            # Start rosbag recording in background
            bag_thread = threading.Thread(target=self.record_rosbag)
            bag_thread.start()
            
            # Collect static data
            self.collect_topics()
            self.collect_nodes()
            self.collect_parameters()
            self.collect_services()
            
            # Wait a bit for TF buffer to fill
            time.sleep(2)
            self.collect_tf_tree()
            
            # Wait for monitoring to complete
            monitor_thread.join()
            bag_thread.join()
            
            # Save all data
            self.save_data()
            
            # Create archive
            archive_path = self.create_zip_archive()
            
            self.get_logger().info('Data collection completed successfully!')
            self.get_logger().info(f'Archive saved to: {archive_path}')
            
            return True
            
        except Exception as e:
            self.get_logger().error(f'Error during collection: {e}')
            return False
        finally:
            self.monitoring = False


def main(args=None):
    parser = argparse.ArgumentParser(description='Collect robot data for analysis')
    parser.add_argument('--environment', '-e', required=True,
                       choices=['simulation', 'reality'],
                       help='Environment type (simulation or reality)')
    parser.add_argument('--duration', '-d', type=int, default=30,
                       help='Data collection duration in seconds (default: 30)')
    parser.add_argument('--output', '-o', type=str,
                       help='Output directory (default: auto-generated)')
    
    parsed_args = parser.parse_args()
    
    # Generate output directory
    if parsed_args.output:
        output_dir = Path(parsed_args.output)
    else:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = Path.home() / 'helhest_debug_data' / f'{parsed_args.environment}_{timestamp}'
    
    # Initialize ROS
    rclpy.init(args=args)
    
    # Create and run collector
    collector = RobotDataCollector(output_dir, parsed_args.environment, parsed_args.duration)
    
    try:
        success = collector.run_collection()
        if success:
            print(f"Data collection completed successfully!")
            print(f"Output saved to: {output_dir}")
            sys.exit(0)
        else:
            sys.exit(1)
            
    except KeyboardInterrupt:
        collector.get_logger().info('Collection interrupted by user')
    finally:
        collector.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()