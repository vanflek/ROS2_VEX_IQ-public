# ROS2_VEX_IQ

Open software for Raspberry Pi + VEX IQ omni-drive control, telemetry and repeatable motion experiments.

The goal is to make a small robot's motion predictable by recording what was commanded, how its motors responded, and how the body actually moved. The robot has four ordinary omni wheels, one on each side; neighbouring wheels are 90 degrees apart.

![Physical omni-wheel robot](docs/images/robot.jpg)

**Research prototype.** USB communication and manual gamepad control were observed on the physical robot during development. A locally timed motor-command pulse followed by zero commands was also sent from an SSH-invoked Pi script using the legacy protocol; no sensor feedback or external motion measurement was recorded in that check. The new telemetry/experiment firmware and SSH runner have been tested offline; their operation on the robot still needs bench validation. ROS 2 and AprilTag localization are not implemented.

## Robot in motion

[![Watch the physical omni-wheel robot moving and turning on a tiled floor](docs/images/robot-motion-demo.jpg)](docs/videos/robot-motion-demo.mp4)

[Watch or download the MP4 demo](https://github.com/vanflek/ROS2_VEX_IQ-public/raw/refs/heads/main/docs/videos/robot-motion-demo.mp4) — about 10.5 seconds, 1080p at 60 fps, silent. The owner's recording shows physical chassis movement and turning; it does not include synchronized motor telemetry or AprilTag tracking, and does not establish autonomous operation or quantitative drive performance. The publication copy omits audio and phone metadata. [Media details](docs/videos/README.md).

## Motion experiments and external tracking

The platform is designed to let an operator configure bounded motion experiments, collect motor and inertial telemetry, and compare successive trials. The prepared protocol 2 software links commands to encoder positions, measured motor RPM and gyro readings in a timestamped journal. Deploying and validating that firmware/client pair is the next step toward experiments with sensor feedback.

Research questions include how each motor responds to a setpoint, how the chassis behaves in different travel directions, and how surface, load and command changes affect wheel slip. A planned AprilTag camera stream would add independently measured body position and heading, allowing motor rotation to be compared with actual chassis motion.

Two camera arrangements are under consideration: a fixed overhead camera tracking one marker on the robot, and an onboard camera observing a mapped set of ceiling markers. Neither camera arrangement is implemented yet. Fast timing and corrections belong in local software; a person or AI planner can analyze completed trials and choose the next experiment.

![Two planned AprilTag setups: a fixed overhead camera observes one marker on the robot; an upward-facing onboard camera observes mapped ceiling markers. Both aim to provide body position, heading and capture time.](docs/images/apriltag-camera-setups.png)

See [motion research, telemetry and camera experiment design](docs/MOTION_RESEARCH.md) for the proposed measurements, camera arrangements and implementation boundaries.

## What is available

| Component | State |
| --- | --- |
| Gamepad input through Pygame | Implemented; controller axes and buttons can be inspected |
| Legacy USB drive format `M,L,R,F,B` | Implemented; compatibility example has no watchdog or telemetry |
| Experiment protocol `HELLO2/C2/S2/STOP2` | Implemented and tested with a fake transport; not hardware validated |
| Encoder positions and measured motor RPM | Included in the new Brain telemetry source; not yet measured with this firmware |
| Inertial rotation and Z-axis angular rate | Included in the new Brain telemetry source |
| Bounded plans, JSONL logs and SSH/SCP collection | Implemented and tested offline |
| Camera calibration, AprilTag coordinates and slip estimation | Planned |
| Automatic controller tuning and closed-loop chassis control | Planned |

The name preserves the project's original direction. It currently runs **without ROS 2**. There is no bundled AI service or cloud credential: an external experiment planner can invoke the CLI and analyze the collected files.

## How experiments work

![Experiment architecture: a bounded plan runs on the Pi, commands go to the Brain and chassis, prepared telemetry returns to a journal, and analysis selects the next trial. AprilTag input is planned.](docs/images/experiment-workflow.png)

This diagram describes the prepared protocol 2 experiment path, which still requires hardware validation. The legacy Brain program does not send the encoder/inertial return stream shown here.

All wheel values use **L, R, F, B** order. Timing and motor command delivery happen locally on the Pi; the planner works between bounded trials. Brain and Pi timestamps use different clocks. Encoder motion alone cannot reveal translational wheel slip; external position measurements are planned for that purpose.

## Try the software without hardware

From the repository root with Python 3:

```bash
python -m compileall -q raspberry_pi vex_iq tools
python -m unittest discover -s tests -v
python raspberry_pi/run_experiment.py experiments/telemetry_only.json --dry-run
```

These checks use the standard library and fake hardware modules. They do not open USB or establish SSH connections. The VEX `vex` module is supplied by VEXcode on the Brain; desktop compilation does not validate its runtime behaviour.

## Use a Raspberry Pi

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m serial.tools.list_ports -v
```

Choose the **VEX Robotics User Port** from the current list. The `/dev/ttyACM1` default is an example device name; USB enumeration can change.

Before moving wheels, load `vex_iq/brain_experiments.py` through VEXcode IQ, keep the Brain stationary during calibration, and follow the [bench validation and experiment instructions](docs/EXPERIMENTS.md). Start with the zero-only plan. A software `STOPPED` report confirms the stop API call; it does not prove the chassis is physically stationary.

## Repository guide

- [Experiment setup, plans and log collection](docs/EXPERIMENTS.md)
- [Motion research and planned AprilTag measurements](docs/MOTION_RESEARCH.md)
- [Physical motion demo and media details](docs/videos/README.md)
- [Experiment protocol 2 specification, in Russian](docs/PROTOCOL_EXPERIMENTS_V2.md)
- [Legacy command compatibility](docs/PROTOCOL_CURRENT.md)
- [Hardware arrangement and external CAD sources](docs/HARDWARE.md)
- [Pi programs](raspberry_pi/README.md)
- [Third-party and media notices](THIRD_PARTY_NOTICES.md)

The software and documentation text are available under the [MIT license](LICENSE). The physical-robot photograph, explanatory illustrations, selected demo video and its poster have separate CC BY 4.0 notices. [Illustration notes and generation prompts](docs/images/README.md) identify the schematic assets and their source photograph. VEX firmware, SDKs and mechanical CAD libraries are not part of this distribution. Media is limited to selected project illustrations and robot footage; raw phone originals, unreviewed room recordings and experiment journals are not included.
