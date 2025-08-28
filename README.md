# Helhest Debug Package

A comprehensive debugging and verification tool for comparing Helhest robot simulation vs reality.

## Overview

This package provides tools to:
- Collect comprehensive robot system data (topics, nodes, parameters, TF tree)
- Record rosbags for detailed analysis
- Compare simulation vs reality configurations
- Generate detailed comparison reports
- Identify discrepancies and provide recommendations

## Quick Start

### 1. Build the Package

```bash
cd ~/workspaces/helhest_ws
colcon build --packages-select helhest_debug
source install/setup.bash
```

### 2. Collect Reality Data

While your real robot is running:

```bash
ros2 run helhest_debug collect_robot_data.py --environment reality --duration 60
```

### 3. Collect Simulation Data

While your simulation is running:

```bash
ros2 run helhest_debug collect_robot_data.py --environment simulation --duration 60
```

### 4. Compare Data

```bash
ros2 run helhest_debug compare_robot_data.py reality_20241128_143022.zip simulation_20241128_144533.zip
```

### 5. Generate HTML Report

```bash
ros2 run helhest_debug generate_report.py comparison_results/comparison_results.json
```

## Tools

### Data Collection (`collect_robot_data.py`)

Comprehensive system data collection including:

- **Topics**: All ROS topics with types, publishers, subscribers
- **Nodes**: All active nodes with detailed information  
- **Parameters**: All node parameters and values
- **TF Tree**: Complete transform tree with relationships
- **Frequencies**: Topic publishing rates and statistics
- **Sensor Data**: Sample messages from key sensor topics
- **Rosbag**: Complete recording for specified duration
- **System Info**: Hardware and software environment details

**Usage:**
```bash
ros2 run helhest_debug collect_robot_data.py --environment [simulation|reality] --duration 30 --output /path/to/output
```

**Arguments:**
- `--environment, -e`: Environment type (simulation or reality) [REQUIRED]
- `--duration, -d`: Collection duration in seconds (default: 30)
- `--output, -o`: Output directory (default: auto-generated)

### Data Comparison (`compare_robot_data.py`)

Detailed comparison between simulation and reality data:

- **Topic Analysis**: Missing topics, type mismatches, publisher differences
- **Frequency Analysis**: Publishing rate comparisons with tolerance checking
- **Node Analysis**: Missing or extra nodes between environments
- **Parameter Analysis**: Configuration differences between nodes
- **TF Analysis**: Transform tree differences and positioning errors
- **Sensor Analysis**: Message format and field differences
- **Scoring**: Overall similarity percentage with breakdown by category

**Usage:**
```bash
ros2 run helhest_debug compare_robot_data.py sim_data.zip real_data.zip --output /path/to/results
```

**Arguments:**
- `sim_zip`: Path to simulation data zip file [REQUIRED]
- `real_zip`: Path to reality data zip file [REQUIRED] 
- `--output, -o`: Output directory for results (default: auto-generated)

### Topic Analysis (`analyze_topics.py`)

Quick topic frequency analysis for debugging:

**Usage:**
```bash
ros2 run helhest_debug analyze_topics.py --duration 10
```

### Report Generation (`generate_report.py`)

Generate professional HTML reports from comparison results:

**Usage:**
```bash
ros2 run helhest_debug generate_report.py comparison_results.json --output report.html
```

## Launch Files

### Data Collection Launch

```bash
ros2 launch helhest_debug collect_data.launch.py environment:=simulation duration:=60
```

## Output Structure

### Data Collection Output
```
output_directory/
├── robot_data.json          # Complete data in JSON format
├── robot_data.yaml          # Complete data in YAML format
├── topics.txt               # Simple topic list
├── nodes.txt                # Simple node list
├── tf_tree.dot              # TF tree in DOT format
├── summary_report.txt       # Human-readable summary
├── rosbag/                  # Recorded rosbag
│   └── recording/
└── [environment]_[timestamp].zip  # Complete archive
```

### Comparison Output
```
comparison_results/
├── comparison_results.json      # Detailed comparison data
├── comparison_results.yaml      # YAML format results
├── COMPARISON_SUMMARY.md        # Executive summary
├── detailed_report.txt          # Technical details
└── comparison_report.html       # Interactive HTML report
```

## Configuration

Edit `config/debug_config.yaml` to customize:

- Collection duration and rosbag settings
- Analysis tolerances and thresholds  
- Critical topics and frames to monitor
- Sensor patterns for categorization
- Report generation options

## Example Workflow

1. **Start Real Robot**
```bash
# Terminal 1 - Start robot
ros2 launch helhest_bringup helhest.launch

# Terminal 2 - Collect data  
ros2 run helhest_debug collect_robot_data.py -e reality -d 120
# Output: reality_20241128_143022.zip
```

2. **Start Simulation**
```bash  
# Terminal 1 - Start simulation
ros2 launch helhest_gz_bringup helhest_gz.launch.xml

# Terminal 2 - Start driver
ros2 launch helhest_driver_common driver_common_sim.launch

# Terminal 3 - Collect data
ros2 run helhest_debug collect_robot_data.py -e simulation -d 120  
# Output: simulation_20241128_144533.zip
```

3. **Compare and Report**
```bash
# Compare datasets
ros2 run helhest_debug compare_robot_data.py reality_20241128_143022.zip simulation_20241128_144533.zip

# Generate HTML report
ros2 run helhest_debug generate_report.py comparison_results/comparison_results.json

# View report
firefox comparison_results/comparison_report.html
```

## Interpretation Guide

### Similarity Scores
- **90-100%**: Excellent - Simulation closely matches reality
- **75-89%**: Good - Well-aligned with minor discrepancies  
- **60-74%**: Fair - Several improvements needed
- **<60%**: Poor - Significant alignment required

### Issue Severities
- **HIGH**: Critical differences that affect functionality
- **MEDIUM**: Notable differences that may impact behavior
- **LOW**: Minor differences unlikely to affect operation

### Key Metrics to Watch
- Topic presence and frequencies
- TF frame positioning accuracy  
- Node configuration consistency
- Parameter value alignment
- Sensor message format compatibility

## Troubleshooting

### Collection Issues
- **Permission errors**: Ensure user has write access to output directory
- **Rosbag failures**: Check disk space and ros2 bag installation
- **Topic subscription errors**: Some message types may not import correctly

### Comparison Issues  
- **Archive extraction errors**: Ensure zip files are valid and complete
- **Missing data**: Some data may be missing if collection was interrupted

### Performance Tips
- Use SSD storage for rosbag recording
- Limit collection duration for large systems
- Filter unnecessary topics if disk space is limited

## Dependencies

- ROS2 Jazzy
- Python 3.8+  
- PyYAML
- psutil
- rosbag2_py

## License

Apache 2.0 - See package.xml for details.

## Support

For issues and questions, refer to the Helhest robot documentation or contact the development team.