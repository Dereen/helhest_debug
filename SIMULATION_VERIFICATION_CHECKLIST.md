# Helhest Robot Simulation Verification Checklist

## Overview
This document provides a comprehensive checklist to verify that the Gazebo simulation accurately matches the real Helhest robot's sensor configuration and capabilities.

## 1. Camera System Verification

### 1.1 Luxonis OAK-D Main Stereo Camera
**Real Robot Configuration:**
- [ ] IP Address: 192.168.170.10
- [ ] Sensor: AR0234
- [ ] Resolution: 1200P scaled to 768x480
- [ ] Frame Rate: 10 FPS
- [ ] Manual Focus: 117
- [ ] ISP Scale: 2/3

**Simulation Verification:**
- [ ] Camera position: x=0.17, y=0.0, z=0.0 (front-facing)
- [ ] Resolution matches: 768x480
- [ ] FOV: 1.4311 rad (~82°)
- [ ] Update rate: 10 Hz
- [ ] Stereo depth enabled with correct baseline
- [ ] Image topics published:
  - [ ] `/luxonis/oak/left/image_raw`
  - [ ] `/luxonis/oak/right/image_raw`
  - [ ] `/luxonis/oak/rgb/image`
  - [ ] `/luxonis/oak/stereo/depth`

### 1.2 Time-of-Flight (ToF) Cameras
**Front ToF Camera:**
- [ ] Real IP: 192.168.171.11
- [ ] Position: x=0.17, y=0.0, z=0.09
- [ ] Range: 0.2m - 1.0m
- [ ] Resolution: 480P @ 10 FPS

**Left ToF Camera:**
- [ ] Real IP: 192.168.173.13
- [ ] Position: x=-0.8, y=0.135, z=0.08
- [ ] Orientation: rpy=1.5408, 0, 3.1416
- [ ] Range: 0.2m - 5.0m

**Right ToF Camera:**
- [ ] Position: x=-0.8, y=-0.135, z=0.08
- [ ] Orientation: rpy=-1.5408, 0, 3.1416
- [ ] Range: 0.2m - 5.0m

**Verification for all ToF cameras:**
- [ ] Depth range filtering: 500-5000mm
- [ ] Point cloud topics published
- [ ] Correct frame transformations

### 1.3 Camera Intrinsics Calibration
- [ ] Verify camera intrinsics match real calibration files:
  - [ ] Serial 40073337: focal length ~1176px for 1920x1200
  - [ ] Serial 40113906: calibration loaded
  - [ ] Serial 40113925: calibration loaded

## 2. IMU System Verification

### 2.1 MicroStrain IMU
**Real Configuration:**
- [ ] Device: `/dev/microstrain_main`
- [ ] Baudrate: 115200
- [ ] Frame: ENU orientation
- [ ] Update Rate: 100 Hz

**Simulation Parameters:**
- [ ] Angular velocity noise:
  - [ ] Std Dev: 0.009
  - [ ] Bias Mean: 0.00075
  - [ ] Dynamic Bias: 2e-05
- [ ] Linear acceleration noise:
  - [ ] Std Dev: 0.021
  - [ ] Bias Mean: 0.05
  - [ ] Dynamic Bias: 0.000375

**Topics to Verify:**
- [ ] `/imu/data` publishing at 100 Hz
- [ ] `/imu/mag` magnetometer data
- [ ] Covariances match configuration:
  - [ ] Orientation: [0.000076, 0, 0, 0, 0.000076, 0, 0, 0, 0.00122]
  - [ ] Linear: [0.01, 0, 0, 0, 0.01, 0, 0, 0, 0.01]
  - [ ] Angular: [0.02, 0, 0, 0, 0.02, 0, 0, 0, 0.02]

### 2.2 Dual Magnetometer System
- [ ] Low noise magnetometer active when stationary (stddev=1e-6)
- [ ] High noise magnetometer active when motors running (stddev=1e-5)
- [ ] Switching logic via RelayIfMotorsActive plugin working

## 3. GNSS System Verification

### 3.1 Septentrio Dual Antenna GPS
**Main Antenna:**
- [ ] Position: x=-0.09, y=0.22, z=0.13
- [ ] Frame: `dgps_main_antenna`

**Auxiliary Antenna (for heading):**
- [ ] Position: x=-0.09, y=-0.22, z=0.13
- [ ] Frame: `dgps_aux_antenna`

**Noise Parameters:**
- [ ] Horizontal position: ~1m std dev
- [ ] Vertical position: 2.0m std dev
- [ ] Velocity: 0.05 m/s horizontal, 0.1 m/s vertical

**Topics to Verify:**
- [ ] `/dgps_main_antenna/navsatfix`
- [ ] `/dgps_main_antenna/pose`
- [ ] Heading computation from dual antennas

## 4. LiDAR System Verification (if equipped)

### 4.1 Sensor Options
**Velodyne HDL-32E:**
- [ ] Min radius: 0.018m
- [ ] Beam angle: 0.0006 rad
- [ ] Beam constant: 0.0015

**RoboSense RSLidar-32:**
- [ ] Min radius: 0.001745329m
- [ ] Beam angle: 0.0014 rad
- [ ] Beam constant: 0.0015

**Verification:**
- [ ] Point cloud topic publishing
- [ ] Correct sensor mounting position
- [ ] Noise model matches specifications

## 5. Sensor Processing Pipeline

### 5.1 Elevation Mapping
- [ ] Input sources configured:
  - [ ] Stereo depth: `/luxonis/oak/stereo/depth`
  - [ ] ToF point clouds: `/points/sr/tof`
- [ ] Map parameters:
  - [ ] Size: 20x10m
  - [ ] Resolution: 0.2m
  - [ ] Variance range: 0.0001 to 0.05
- [ ] Sensor processors loaded:
  - [ ] structured_light for depth cameras
  - [ ] laser for LiDAR
  - [ ] perfect for ToF

### 5.2 Navigation Pipeline
- [ ] Robot localization (EKF) receiving all sensor inputs
- [ ] Nav2 stack configured with correct sensor topics
- [ ] Costmap generation using elevation map
- [ ] Path planning using Vector Pursuit Controller

## 6. Network Configuration (Real Robot Only)

### 6.1 Camera Network
- [ ] Main stereo: 192.168.170.10
- [ ] Front ToF: 192.168.171.11
- [ ] Left ToF: 192.168.173.13
- [ ] GNSS: tcp://septentrio:28784

### 6.2 Bandwidth Optimization
- [ ] JPEG compression enabled where applicable
- [ ] Low bandwidth mode available
- [ ] Appropriate QoS settings for ROS2

## 7. Frame Transformations

### 7.1 TF Tree Verification
- [ ] `base_link` → all sensor frames
- [ ] Optical frame conventions for cameras
- [ ] ENU convention for IMU
- [ ] Correct sensor mounting positions and orientations

### 7.2 Key Transforms to Check
```
base_link → camera_front_link → camera_front_optical_frame
base_link → camera_tof_front_link → camera_tof_front_optical_frame
base_link → camera_tof_left_link → camera_tof_left_optical_frame
base_link → camera_tof_right_link → camera_tof_right_optical_frame
base_link → imu_link
base_link → dgps_main_antenna
base_link → dgps_aux_antenna
```

## 8. Launch File Verification

### 8.1 Simulation Launch
```bash
ros2 launch helhest_gz_bringup helhest_gz.launch.xml
```
- [ ] All sensors spawned correctly
- [ ] Gazebo plugins loaded
- [ ] ROS2 bridges active

### 8.2 Driver Launch (Sim)
```bash
ros2 launch helhest_driver_common driver_common_sim.launch
```
- [ ] Elevation mapping started
- [ ] Navigation stack initialized
- [ ] All processing nodes running

## 9. Performance Verification

### 9.1 Update Rates
- [ ] Cameras: 10 Hz
- [ ] IMU: 100 Hz
- [ ] GNSS: 10 Hz
- [ ] Point clouds: As configured

### 9.2 Latency Check
- [ ] Camera to point cloud: < 100ms
- [ ] IMU to EKF: < 10ms
- [ ] End-to-end navigation: < 200ms

## 10. Testing Procedures

### 10.1 Basic Sensor Test
1. [ ] Launch simulation
2. [ ] Check all topics publishing: `ros2 topic list`
3. [ ] Verify update rates: `ros2 topic hz <topic_name>`
4. [ ] Visualize in RViz2:
   - [ ] Camera images displayed
   - [ ] Point clouds visible
   - [ ] TF tree complete
   - [ ] Robot model correct

### 10.2 Navigation Test
1. [ ] Set navigation goal in RViz2
2. [ ] Verify path planning
3. [ ] Check obstacle avoidance with elevation map
4. [ ] Monitor controller performance

### 10.3 Sensor Noise Test
1. [ ] Record static sensor data
2. [ ] Compare noise levels to specifications
3. [ ] Verify magnetometer switching on motor activation

## 11. Common Issues and Solutions

### Issue: Camera images not publishing
- Check Gazebo sensor plugin loaded
- Verify camera frame transformations
- Check update rate not too high for system

### Issue: Point clouds missing
- Verify depth image publishing
- Check depth_image_proc node running
- Verify camera intrinsics loaded

### Issue: Navigation failing
- Check elevation map generation
- Verify sensor data reaching EKF
- Check costmap configuration

### Issue: High latency
- Reduce camera resolution
- Lower update rates
- Check CPU/GPU usage

## 12. Validation Checklist Summary

**Critical Items:**
- [ ] All sensors publishing data
- [ ] Frame transformations correct
- [ ] Update rates match specifications
- [ ] Noise models realistic
- [ ] Navigation pipeline functional

**Nice to Have:**
- [ ] Visual appearance matches real robot
- [ ] Physics simulation accurate
- [ ] Power consumption modeled

## Notes

- This checklist should be reviewed whenever sensor configurations change
- Real robot calibrations should be periodically updated in simulation
- Performance benchmarks should be recorded for regression testing

## Version History
- v1.0 - Initial checklist creation
- Date: 2024

---

**Usage:** Work through this checklist systematically when setting up or validating the Helhest simulation. Check off items as they are verified. Document any discrepancies for resolution.