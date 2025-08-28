#!/usr/bin/env python3
"""
Helhest Robot Data Comparison Tool
Compares simulation vs reality data to identify discrepancies
"""

import os
import sys
import json
import yaml
import zipfile
import argparse
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple, Any
import difflib
from collections import defaultdict


class RobotDataComparator:
    def __init__(self, sim_zip: Path, real_zip: Path, output_dir: Path):
        self.sim_zip = sim_zip
        self.real_zip = real_zip
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.sim_data = {}
        self.real_data = {}
        self.comparison_results = {
            'summary': {},
            'topics': {},
            'nodes': {},
            'parameters': {},
            'tf_tree': {},
            'frequencies': {},
            'discrepancies': [],
            'recommendations': []
        }
        
    def extract_and_load_data(self, zip_path: Path) -> Dict:
        """Extract zip and load robot data"""
        print(f"Extracting {zip_path}...")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with zipfile.ZipFile(zip_path, 'r') as zipf:
                zipf.extractall(tmpdir)
            
            # Find robot_data.json
            for root, dirs, files in os.walk(tmpdir):
                if 'robot_data.json' in files:
                    json_path = Path(root) / 'robot_data.json'
                    with open(json_path, 'r') as f:
                        return json.load(f)
        
        raise FileNotFoundError(f"No robot_data.json found in {zip_path}")
    
    def compare_topics(self):
        """Compare topics between simulation and reality"""
        print("Comparing topics...")
        
        sim_topics = set(self.sim_data.get('topics', {}).keys())
        real_topics = set(self.real_data.get('topics', {}).keys())
        
        # Find differences
        only_in_sim = sim_topics - real_topics
        only_in_real = real_topics - sim_topics
        common_topics = sim_topics & real_topics
        
        self.comparison_results['topics']['summary'] = {
            'total_sim': len(sim_topics),
            'total_real': len(real_topics),
            'common': len(common_topics),
            'only_in_sim': len(only_in_sim),
            'only_in_real': len(only_in_real),
            'match_percentage': round(len(common_topics) / max(len(sim_topics), len(real_topics)) * 100, 2)
        }
        
        self.comparison_results['topics']['only_in_simulation'] = sorted(list(only_in_sim))
        self.comparison_results['topics']['only_in_reality'] = sorted(list(only_in_real))
        
        # Compare common topics
        type_mismatches = []
        for topic in common_topics:
            sim_type = self.sim_data['topics'][topic].get('type', '')
            real_type = self.real_data['topics'][topic].get('type', '')
            
            if sim_type != real_type:
                type_mismatches.append({
                    'topic': topic,
                    'sim_type': sim_type,
                    'real_type': real_type
                })
        
        self.comparison_results['topics']['type_mismatches'] = type_mismatches
        
        # Check for missing critical topics
        critical_topics = [
            '/imu/data', '/camera/image_raw', '/cmd_vel', '/odom',
            '/tf', '/tf_static', '/points', '/scan'
        ]
        
        missing_critical = []
        for topic in critical_topics:
            if topic not in sim_topics and topic in real_topics:
                missing_critical.append(f"{topic} missing in simulation")
                self.comparison_results['discrepancies'].append({
                    'severity': 'HIGH',
                    'category': 'topic',
                    'message': f"Critical topic {topic} missing in simulation"
                })
            elif topic not in real_topics and topic in sim_topics:
                missing_critical.append(f"{topic} missing in reality")
                
        self.comparison_results['topics']['missing_critical'] = missing_critical
    
    def compare_frequencies(self):
        """Compare topic publishing frequencies"""
        print("Comparing topic frequencies...")
        
        sim_freqs = self.sim_data.get('topic_statistics', {})
        real_freqs = self.real_data.get('topic_statistics', {})
        
        frequency_comparison = {}
        
        for topic in set(sim_freqs.keys()) | set(real_freqs.keys()):
            sim_freq = sim_freqs.get(topic, {}).get('frequency_hz', 0)
            real_freq = real_freqs.get(topic, {}).get('frequency_hz', 0)
            
            if sim_freq > 0 and real_freq > 0:
                diff_percentage = abs(sim_freq - real_freq) / real_freq * 100
                
                frequency_comparison[topic] = {
                    'sim_hz': sim_freq,
                    'real_hz': real_freq,
                    'difference_hz': round(sim_freq - real_freq, 2),
                    'difference_percent': round(diff_percentage, 2),
                    'match': diff_percentage < 10  # Within 10% is considered a match
                }
                
                if diff_percentage > 20:
                    self.comparison_results['discrepancies'].append({
                        'severity': 'MEDIUM',
                        'category': 'frequency',
                        'message': f"Topic {topic} frequency mismatch: sim={sim_freq}Hz, real={real_freq}Hz ({diff_percentage:.1f}% difference)"
                    })
        
        self.comparison_results['frequencies'] = frequency_comparison
    
    def compare_nodes(self):
        """Compare nodes between simulation and reality"""
        print("Comparing nodes...")
        
        sim_nodes = set(self.sim_data.get('nodes', {}).keys())
        real_nodes = set(self.real_data.get('nodes', {}).keys())
        
        self.comparison_results['nodes']['summary'] = {
            'total_sim': len(sim_nodes),
            'total_real': len(real_nodes),
            'common': len(sim_nodes & real_nodes),
            'only_in_sim': sorted(list(sim_nodes - real_nodes)),
            'only_in_real': sorted(list(real_nodes - sim_nodes))
        }
        
        # Check for critical nodes
        critical_nodes = [
            'robot_state_publisher', 'joint_state_publisher',
            'controller_manager', 'ekf_localization'
        ]
        
        for node_pattern in critical_nodes:
            sim_has = any(node_pattern in node for node in sim_nodes)
            real_has = any(node_pattern in node for node in real_nodes)
            
            if real_has and not sim_has:
                self.comparison_results['discrepancies'].append({
                    'severity': 'HIGH',
                    'category': 'node',
                    'message': f"Critical node pattern '{node_pattern}' missing in simulation"
                })
    
    def compare_parameters(self):
        """Compare parameters between simulation and reality"""
        print("Comparing parameters...")
        
        param_comparison = {}
        
        sim_params = self.sim_data.get('parameters', {})
        real_params = self.real_data.get('parameters', {})
        
        # Find common nodes
        common_nodes = set(sim_params.keys()) & set(real_params.keys())
        
        for node in common_nodes:
            sim_node_params = sim_params.get(node, {})
            real_node_params = real_params.get(node, {})
            
            # Find parameter differences
            all_param_names = set(sim_node_params.keys()) | set(real_node_params.keys())
            
            differences = []
            for param_name in all_param_names:
                sim_value = sim_node_params.get(param_name, 'NOT SET')
                real_value = real_node_params.get(param_name, 'NOT SET')
                
                if sim_value != real_value:
                    differences.append({
                        'parameter': param_name,
                        'sim_value': str(sim_value)[:100],
                        'real_value': str(real_value)[:100]
                    })
            
            if differences:
                param_comparison[node] = {
                    'total_differences': len(differences),
                    'differences': differences[:10]  # Limit to first 10
                }
                
                # Check for critical parameter mismatches
                critical_params = ['frame_id', 'rate', 'frequency', 'resolution']
                for diff in differences:
                    if any(crit in diff['parameter'].lower() for crit in critical_params):
                        self.comparison_results['discrepancies'].append({
                            'severity': 'MEDIUM',
                            'category': 'parameter',
                            'message': f"Parameter mismatch in {node}/{diff['parameter']}"
                        })
        
        self.comparison_results['parameters'] = param_comparison
    
    def compare_tf_tree(self):
        """Compare TF tree structure"""
        print("Comparing TF trees...")
        
        sim_frames = self.sim_data.get('tf_tree', {}).get('frames', {})
        real_frames = self.real_data.get('tf_tree', {}).get('frames', {})
        
        sim_frame_names = set(sim_frames.keys())
        real_frame_names = set(real_frames.keys())
        
        self.comparison_results['tf_tree']['summary'] = {
            'total_sim_frames': len(sim_frame_names),
            'total_real_frames': len(real_frame_names),
            'common_frames': len(sim_frame_names & real_frame_names),
            'only_in_sim': sorted(list(sim_frame_names - real_frame_names)),
            'only_in_real': sorted(list(real_frame_names - sim_frame_names))
        }
        
        # Compare transforms for common frames
        transform_differences = []
        for frame in sim_frame_names & real_frame_names:
            sim_transform = sim_frames[frame].get('transform', {})
            real_transform = real_frames[frame].get('transform', {})
            
            if sim_transform and real_transform:
                # Compare translation
                sim_trans = sim_transform.get('translation', {})
                real_trans = real_transform.get('translation', {})
                
                if sim_trans and real_trans:
                    trans_diff = (
                        (sim_trans.get('x', 0) - real_trans.get('x', 0))**2 +
                        (sim_trans.get('y', 0) - real_trans.get('y', 0))**2 +
                        (sim_trans.get('z', 0) - real_trans.get('z', 0))**2
                    )**0.5
                    
                    if trans_diff > 0.01:  # More than 1cm difference
                        transform_differences.append({
                            'frame': frame,
                            'translation_error_m': round(trans_diff, 4),
                            'sim_translation': sim_trans,
                            'real_translation': real_trans
                        })
                        
                        if trans_diff > 0.1:  # More than 10cm
                            self.comparison_results['discrepancies'].append({
                                'severity': 'HIGH',
                                'category': 'tf',
                                'message': f"TF frame {frame} position differs by {trans_diff:.3f}m"
                            })
        
        self.comparison_results['tf_tree']['transform_differences'] = transform_differences
        
        # Check for critical frames
        critical_frames = [
            'base_link', 'base_footprint', 'odom', 'map',
            'camera_link', 'imu_link', 'gps_link'
        ]
        
        for frame in critical_frames:
            if frame in real_frame_names and frame not in sim_frame_names:
                self.comparison_results['discrepancies'].append({
                    'severity': 'HIGH',
                    'category': 'tf',
                    'message': f"Critical TF frame '{frame}' missing in simulation"
                })
    
    def compare_sensor_data(self):
        """Compare sensor data characteristics"""
        print("Comparing sensor data...")
        
        sim_sensors = self.sim_data.get('sensor_data_samples', {})
        real_sensors = self.real_data.get('sensor_data_samples', {})
        
        sensor_comparison = {}
        
        for sensor_topic in set(sim_sensors.keys()) | set(real_sensors.keys()):
            if sensor_topic in sim_sensors and sensor_topic in real_sensors:
                sim_sample = sim_sensors[sensor_topic][0] if sim_sensors[sensor_topic] else {}
                real_sample = real_sensors[sensor_topic][0] if real_sensors[sensor_topic] else {}
                
                # Compare field names
                sim_fields = set(sim_sample.keys())
                real_fields = set(real_sample.keys())
                
                if sim_fields != real_fields:
                    sensor_comparison[sensor_topic] = {
                        'field_mismatch': True,
                        'sim_only_fields': list(sim_fields - real_fields),
                        'real_only_fields': list(real_fields - sim_fields)
                    }
                    
                    self.comparison_results['discrepancies'].append({
                        'severity': 'LOW',
                        'category': 'sensor_data',
                        'message': f"Sensor message fields differ for {sensor_topic}"
                    })
        
        self.comparison_results['sensor_data'] = sensor_comparison
    
    def generate_recommendations(self):
        """Generate recommendations based on comparison"""
        print("Generating recommendations...")
        
        recommendations = []
        
        # Topic recommendations
        if self.comparison_results['topics']['only_in_reality']:
            recommendations.append({
                'category': 'Topics',
                'priority': 'HIGH',
                'recommendation': f"Add {len(self.comparison_results['topics']['only_in_reality'])} missing topics to simulation",
                'details': self.comparison_results['topics']['only_in_reality'][:5]
            })
        
        # Frequency recommendations
        freq_mismatches = [t for t, f in self.comparison_results['frequencies'].items() 
                          if not f.get('match', True)]
        if freq_mismatches:
            recommendations.append({
                'category': 'Frequencies',
                'priority': 'MEDIUM',
                'recommendation': f"Adjust publishing rates for {len(freq_mismatches)} topics",
                'details': freq_mismatches[:5]
            })
        
        # TF recommendations
        if self.comparison_results['tf_tree']['summary']['only_in_real']:
            recommendations.append({
                'category': 'TF Tree',
                'priority': 'HIGH',
                'recommendation': f"Add {len(self.comparison_results['tf_tree']['summary']['only_in_real'])} missing TF frames",
                'details': self.comparison_results['tf_tree']['summary']['only_in_real'][:5]
            })
        
        # Parameter recommendations
        param_nodes = list(self.comparison_results['parameters'].keys())
        if param_nodes:
            recommendations.append({
                'category': 'Parameters',
                'priority': 'MEDIUM',
                'recommendation': f"Review parameter differences in {len(param_nodes)} nodes",
                'details': param_nodes[:5]
            })
        
        self.comparison_results['recommendations'] = recommendations
    
    def calculate_similarity_score(self):
        """Calculate overall similarity score"""
        scores = []
        
        # Topic similarity
        topic_score = self.comparison_results['topics']['summary']['match_percentage']
        scores.append(('Topics', topic_score, 0.3))
        
        # Frequency similarity
        freq_matches = sum(1 for f in self.comparison_results['frequencies'].values() 
                          if f.get('match', False))
        freq_total = len(self.comparison_results['frequencies'])
        freq_score = (freq_matches / freq_total * 100) if freq_total > 0 else 0
        scores.append(('Frequencies', freq_score, 0.2))
        
        # Node similarity
        node_summary = self.comparison_results['nodes']['summary']
        node_score = (node_summary['common'] / 
                     max(node_summary['total_sim'], node_summary['total_real']) * 100)
        scores.append(('Nodes', node_score, 0.2))
        
        # TF similarity
        tf_summary = self.comparison_results['tf_tree']['summary']
        tf_score = (tf_summary['common_frames'] / 
                   max(tf_summary['total_sim_frames'], tf_summary['total_real_frames']) * 100)
        scores.append(('TF Tree', tf_score, 0.2))
        
        # Parameter similarity (inverse of differences)
        param_diff_count = sum(p['total_differences'] for p in self.comparison_results['parameters'].values())
        param_score = max(0, 100 - param_diff_count * 2)  # Lose 2% per difference
        scores.append(('Parameters', param_score, 0.1))
        
        # Calculate weighted average
        weighted_score = sum(score * weight for _, score, weight in scores)
        
        self.comparison_results['similarity_scores'] = {
            'overall': round(weighted_score, 2),
            'breakdown': {name: round(score, 2) for name, score, _ in scores}
        }
        
        return weighted_score
    
    def save_results(self):
        """Save comparison results"""
        print("Saving results...")
        
        # Save as JSON
        json_file = self.output_dir / 'comparison_results.json'
        with open(json_file, 'w') as f:
            json.dump(self.comparison_results, f, indent=2, default=str)
        
        # Save as YAML
        yaml_file = self.output_dir / 'comparison_results.yaml'
        with open(yaml_file, 'w') as f:
            yaml.dump(self.comparison_results, f, default_flow_style=False, default=str)
        
        # Create detailed report
        self.create_detailed_report()
        
        # Create summary report
        self.create_summary_report()
    
    def create_summary_report(self):
        """Create executive summary report"""
        report_file = self.output_dir / 'COMPARISON_SUMMARY.md'
        
        with open(report_file, 'w') as f:
            f.write("# Simulation vs Reality Comparison Report\n\n")
            
            # Overall score
            score = self.comparison_results['similarity_scores']['overall']
            grade = 'EXCELLENT' if score > 90 else 'GOOD' if score > 75 else 'FAIR' if score > 60 else 'POOR'
            
            f.write(f"## Overall Similarity Score: {score:.1f}% ({grade})\n\n")
            
            # Score breakdown
            f.write("### Score Breakdown\n")
            for category, cat_score in self.comparison_results['similarity_scores']['breakdown'].items():
                f.write(f"- **{category}**: {cat_score:.1f}%\n")
            f.write("\n")
            
            # Key statistics
            f.write("## Key Statistics\n\n")
            f.write("### Topics\n")
            topic_summary = self.comparison_results['topics']['summary']
            f.write(f"- Simulation: {topic_summary['total_sim']} topics\n")
            f.write(f"- Reality: {topic_summary['total_real']} topics\n")
            f.write(f"- Common: {topic_summary['common']} topics\n")
            f.write(f"- Match Rate: {topic_summary['match_percentage']}%\n\n")
            
            f.write("### Nodes\n")
            node_summary = self.comparison_results['nodes']['summary']
            f.write(f"- Simulation: {node_summary['total_sim']} nodes\n")
            f.write(f"- Reality: {node_summary['total_real']} nodes\n")
            f.write(f"- Common: {node_summary['common']} nodes\n\n")
            
            f.write("### TF Frames\n")
            tf_summary = self.comparison_results['tf_tree']['summary']
            f.write(f"- Simulation: {tf_summary['total_sim_frames']} frames\n")
            f.write(f"- Reality: {tf_summary['total_real_frames']} frames\n")
            f.write(f"- Common: {tf_summary['common_frames']} frames\n\n")
            
            # Critical Issues
            high_severity = [d for d in self.comparison_results['discrepancies'] 
                           if d['severity'] == 'HIGH']
            if high_severity:
                f.write("## ⚠️ Critical Issues\n\n")
                for issue in high_severity[:10]:
                    f.write(f"- **{issue['category'].upper()}**: {issue['message']}\n")
                f.write("\n")
            
            # Recommendations
            f.write("## 📋 Top Recommendations\n\n")
            for rec in self.comparison_results['recommendations'][:5]:
                f.write(f"### {rec['category']} ({rec['priority']} Priority)\n")
                f.write(f"{rec['recommendation']}\n")
                if rec.get('details'):
                    f.write("Details:\n")
                    for detail in rec['details'][:3]:
                        f.write(f"- {detail}\n")
                f.write("\n")
            
            # Summary
            f.write("## Summary\n\n")
            if score > 90:
                f.write("✅ **Excellent Match**: The simulation closely matches reality.\n")
            elif score > 75:
                f.write("✓ **Good Match**: The simulation is well-aligned with minor discrepancies.\n")
            elif score > 60:
                f.write("⚠️ **Fair Match**: Several areas need improvement for better fidelity.\n")
            else:
                f.write("❌ **Poor Match**: Significant work needed to align simulation with reality.\n")
    
    def create_detailed_report(self):
        """Create detailed technical report"""
        report_file = self.output_dir / 'detailed_report.txt'
        
        with open(report_file, 'w') as f:
            f.write("DETAILED COMPARISON REPORT\n")
            f.write("="*60 + "\n\n")
            
            # System information comparison
            f.write("SYSTEM INFORMATION\n")
            f.write("-"*40 + "\n")
            f.write(f"Simulation:\n")
            for key, value in self.sim_data.get('system_info', {}).items():
                f.write(f"  {key}: {value}\n")
            f.write(f"\nReality:\n")
            for key, value in self.real_data.get('system_info', {}).items():
                f.write(f"  {key}: {value}\n")
            f.write("\n")
            
            # Topics only in simulation
            if self.comparison_results['topics']['only_in_simulation']:
                f.write("TOPICS ONLY IN SIMULATION\n")
                f.write("-"*40 + "\n")
                for topic in sorted(self.comparison_results['topics']['only_in_simulation']):
                    f.write(f"  {topic}\n")
                f.write("\n")
            
            # Topics only in reality
            if self.comparison_results['topics']['only_in_reality']:
                f.write("TOPICS ONLY IN REALITY\n")
                f.write("-"*40 + "\n")
                for topic in sorted(self.comparison_results['topics']['only_in_reality']):
                    f.write(f"  {topic}\n")
                f.write("\n")
            
            # Frequency mismatches
            f.write("FREQUENCY MISMATCHES\n")
            f.write("-"*40 + "\n")
            for topic, freq_data in self.comparison_results['frequencies'].items():
                if not freq_data.get('match', True):
                    f.write(f"  {topic}:\n")
                    f.write(f"    Simulation: {freq_data['sim_hz']} Hz\n")
                    f.write(f"    Reality: {freq_data['real_hz']} Hz\n")
                    f.write(f"    Difference: {freq_data['difference_percent']}%\n")
            f.write("\n")
            
            # Parameter differences
            if self.comparison_results['parameters']:
                f.write("PARAMETER DIFFERENCES\n")
                f.write("-"*40 + "\n")
                for node, param_data in self.comparison_results['parameters'].items():
                    f.write(f"\n{node} ({param_data['total_differences']} differences):\n")
                    for diff in param_data['differences'][:5]:
                        f.write(f"  {diff['parameter']}:\n")
                        f.write(f"    Sim: {diff['sim_value']}\n")
                        f.write(f"    Real: {diff['real_value']}\n")
                f.write("\n")
            
            # TF differences
            if self.comparison_results['tf_tree'].get('transform_differences'):
                f.write("TF TRANSFORM DIFFERENCES\n")
                f.write("-"*40 + "\n")
                for tf_diff in self.comparison_results['tf_tree']['transform_differences'][:10]:
                    f.write(f"  {tf_diff['frame']}: {tf_diff['translation_error_m']}m error\n")
                f.write("\n")
            
            # All discrepancies
            f.write("ALL DISCREPANCIES\n")
            f.write("-"*40 + "\n")
            for disc in sorted(self.comparison_results['discrepancies'], 
                             key=lambda x: x['severity']):
                f.write(f"[{disc['severity']}] {disc['category']}: {disc['message']}\n")
    
    def run_comparison(self):
        """Run the complete comparison process"""
        try:
            # Load data from both archives
            print("Loading simulation data...")
            self.sim_data = self.extract_and_load_data(self.sim_zip)
            
            print("Loading reality data...")
            self.real_data = self.extract_and_load_data(self.real_zip)
            
            # Run all comparisons
            self.compare_topics()
            self.compare_frequencies()
            self.compare_nodes()
            self.compare_parameters()
            self.compare_tf_tree()
            self.compare_sensor_data()
            
            # Generate recommendations and score
            self.generate_recommendations()
            overall_score = self.calculate_similarity_score()
            
            # Save results
            self.save_results()
            
            print(f"\n{'='*60}")
            print(f"Comparison completed successfully!")
            print(f"Overall Similarity Score: {overall_score:.1f}%")
            print(f"Results saved to: {self.output_dir}")
            print(f"{'='*60}\n")
            
            return True
            
        except Exception as e:
            print(f"Error during comparison: {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    parser = argparse.ArgumentParser(
        description='Compare robot data between simulation and reality'
    )
    parser.add_argument('sim_zip', type=str,
                       help='Path to simulation data zip file')
    parser.add_argument('real_zip', type=str,
                       help='Path to reality data zip file')
    parser.add_argument('--output', '-o', type=str,
                       help='Output directory for comparison results')
    
    args = parser.parse_args()
    
    # Validate input files
    sim_zip = Path(args.sim_zip)
    real_zip = Path(args.real_zip)
    
    if not sim_zip.exists():
        print(f"Error: Simulation zip file not found: {sim_zip}")
        sys.exit(1)
    
    if not real_zip.exists():
        print(f"Error: Reality zip file not found: {real_zip}")
        sys.exit(1)
    
    # Set output directory
    if args.output:
        output_dir = Path(args.output)
    else:
        output_dir = Path.home() / 'helhest_debug_data' / 'comparison_results'
    
    # Create comparator and run
    comparator = RobotDataComparator(sim_zip, real_zip, output_dir)
    success = comparator.run_comparison()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()