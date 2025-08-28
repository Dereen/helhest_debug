#!/usr/bin/env python3
"""
Topic analysis tool for quick debugging
"""

import rclpy
from rclpy.node import Node
import time
from collections import defaultdict
import argparse


class TopicAnalyzer(Node):
    def __init__(self, duration=10):
        super().__init__('topic_analyzer')
        self.duration = duration
        self.topic_stats = defaultdict(lambda: {'count': 0, 'first_time': None, 'last_time': None})
        
    def analyze(self):
        """Analyze all topics for specified duration"""
        self.get_logger().info(f'Analyzing topics for {self.duration} seconds...')
        
        # Get all topics
        topics = self.get_topic_names_and_types()
        
        # Create generic callback
        def callback(msg, topic_name):
            current_time = time.time()
            stats = self.topic_stats[topic_name]
            stats['count'] += 1
            if stats['first_time'] is None:
                stats['first_time'] = current_time
            stats['last_time'] = current_time
        
        # Subscribe to all topics
        subscriptions = []
        for topic_name, topic_types in topics:
            # Skip parameter event topics
            if 'parameter_events' in topic_name:
                continue
                
            try:
                # Get message class
                msg_type_str = topic_types[0]
                parts = msg_type_str.split('/')
                
                if len(parts) == 3:
                    module_name = parts[0] + '.msg'
                    msg_name = parts[2]
                    
                    # Import message type
                    module = __import__(module_name, fromlist=[msg_name])
                    msg_class = getattr(module, msg_name)
                    
                    # Create subscription
                    sub = self.create_subscription(
                        msg_class, topic_name,
                        lambda m, t=topic_name: callback(m, t),
                        10
                    )
                    subscriptions.append(sub)
                    
            except Exception as e:
                self.get_logger().warn(f'Could not subscribe to {topic_name}: {e}')
        
        # Wait and collect data
        time.sleep(self.duration)
        
        # Print results
        print("\n" + "="*60)
        print("TOPIC ANALYSIS RESULTS")
        print("="*60)
        
        # Calculate frequencies
        results = []
        for topic_name, stats in self.topic_stats.items():
            if stats['count'] > 0 and stats['last_time'] and stats['first_time']:
                duration = stats['last_time'] - stats['first_time']
                if duration > 0:
                    freq = (stats['count'] - 1) / duration  # -1 because first message doesn't count
                else:
                    freq = 0
                results.append((topic_name, freq, stats['count']))
        
        # Sort by frequency
        results.sort(key=lambda x: x[1], reverse=True)
        
        print(f"\n{'Topic':<40} {'Frequency (Hz)':<15} {'Messages':<10}")
        print("-"*65)
        for topic, freq, count in results:
            print(f"{topic:<40} {freq:<15.2f} {count:<10}")
        
        # Topics with no messages
        no_messages = []
        for topic_name, _ in topics:
            if topic_name not in self.topic_stats and 'parameter_events' not in topic_name:
                no_messages.append(topic_name)
        
        if no_messages:
            print("\n" + "="*60)
            print("TOPICS WITH NO MESSAGES")
            print("="*60)
            for topic in sorted(no_messages):
                print(f"  {topic}")


def main(args=None):
    parser = argparse.ArgumentParser(description='Analyze ROS2 topics')
    parser.add_argument('--duration', '-d', type=int, default=10,
                       help='Analysis duration in seconds (default: 10)')
    
    parsed_args = parser.parse_args()
    
    rclpy.init(args=args)
    
    analyzer = TopicAnalyzer(duration=parsed_args.duration)
    
    try:
        analyzer.analyze()
    except KeyboardInterrupt:
        analyzer.get_logger().info('Analysis interrupted')
    finally:
        analyzer.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()