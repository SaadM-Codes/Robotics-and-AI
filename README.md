# Robotics-and-AI
Robotics and AI project built with Python from MLDE coursework

Rover Mission Scripts
Overview
This folder has three Python scripts. Each one handles a specific part of the rover system. Run them separately depending on what you need to do.

MISSION_2.py
This script runs the full autonomous mission.
It connects to a Pixhawk flight controller over serial, uploads GPS waypoints, arms the rover, and starts the mission. At the same time, a background thread spins up the RPLIDAR A1 and scans for obstacles every 0.3 seconds.
If something blocks the path in front, the mission pauses. The rover turns left or right based on which side has more open space. If all three zones are blocked, it reverses. When the path clears, the mission resumes automatically. When the rover reaches the last waypoint, it holds for a set time, disarms, and shuts down cleanly.
What it uses:

PyRPlidar for LiDAR scanning
MAVSDK for Pixhawk communication
asyncio and threading to run both at the same time

Settings to change before each run (top of the file):

WAYPOINTS: list of (latitude, longitude) pairs
ROVER_SPEED: travel speed in m/s, keep low during testing
FRONT_STOP_CM, LEFT_STOP_CM, RIGHT_STOP_CM: obstacle thresholds in centimetres
SERIAL_ADDRESS: serial port for the Pixhawk, default is /dev/ttyAMA0 at 57600 baud
TURN_SECS: how many seconds the rover yaws during an avoidance turn
REVERSE_SECS: how long the rover reverses when blocked
WAYPOINT_HOLD_SECS: how long the rover waits at each waypoint

How to run:
python3 MISSION_2.py
Press Ctrl+C at any time to trigger an emergency stop. The script zeroes all control inputs, switches to HOLD mode, disarms, and spins down the LiDAR cleanly.

Object_detection_YOLO11s_Model.py
This script captures video from the Raspberry Pi camera and runs object detection once per second. It counts detections across six classes: bear, cyclist, fox, reindeer, robot, and santa. Every result gets saved to a PostgreSQL table called object_detection_log.
What it uses:

Picamera2 for frame capture
Ultralytics YOLO for inference
SQLAlchemy and psycopg2 for database writes

Settings to change before running:

MODEL_FILE: path to your .pt model file, default is best_20.pt in the same folder
DB_CONFIG: your database host, port, name, user, and password
CONFIDENCE: detection confidence threshold, default is 0.25
IMAGE_SIZE: inference resolution in pixels, default is 320

The script creates the table automatically if it does not exist yet.
How to run:
python3 Object_detection_YOLO11s_Model.py
Press Ctrl+C to stop. The camera releases cleanly on exit