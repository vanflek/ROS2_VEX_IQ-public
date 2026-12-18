# Motion research with telemetry and AprilTags

This project is a platform for setting up repeatable experiments on a four-wheel omni chassis: specify motor commands, record motor and inertial responses, and investigate how those responses relate to body motion. The long-term goal is predictable motion across different directions, surfaces and loads.

**Current boundary:** legacy USB command delivery and manual control have been exercised on the robot. A locally timed command pulse followed by zero commands was also issued over SSH using the legacy format, without recording sensor feedback or externally verifying the motion. Protocol 2 telemetry, its watchdog and the experiment runner are implemented and tested with fakes, but still require hardware validation. Camera capture, AprilTag localization, sensor fusion and automatic chassis tuning are planned.

The [physical motion demo](videos/robot-motion-demo.mp4) shows the chassis moving and turning on a tiled floor. It is a selected visual demonstration, not a synchronized telemetry trial or a measurement of slip, accuracy or latency. See [the media notes](videos/README.md) for its publication format.

## Experiments the platform is designed to support

| Question | Measurements to compare | Additional work required |
| --- | --- | --- |
| Do the four motors respond equally to the same setpoint? | Commands, encoder position changes and measured RPM | Deploy and bench-validate protocol 2; verify motor signs |
| How quickly does each motor respond to a command change? | Command application times and the motor response over time | Validate sampling and timing on hardware |
| Does changing the travel direction change the chassis response? | Per-wheel commands and telemetry against body displacement and heading | Implement camera tracking and establish chassis geometry/signs |
| Do smoother command changes reduce slip? | Comparable trials with different command profiles and external trajectories | Define explicit profiles and add camera measurements; there is no automatic ramp in the current driver |
| How do floor surface and payload affect motion? | Repeated trajectories, wheel rotation and recorded trial conditions | Add external tracking and measure the test conditions |
| Can gyro feedback reduce unwanted rotation? | Commanded heading, inertial rotation and external heading | Implement and evaluate a local feedback controller |

The wheels are ordinary omni wheels at the left, right, front and back of the chassis. Adjacent wheel orientations differ by 90 degrees. A travel direction rotated by 45 degrees relative to the chassis sides can involve all four motors; the appropriate signs and scaling must be established from the actual mounting. This is a hypothesis to compare experimentally, not a demonstrated traction improvement.

Motor percentages are velocity setpoints, not measured chassis speed or motor power in watts. A smoother command profile does not by itself establish a chassis acceleration limit. Motor encoders measure shaft rotation; an encoder-only trajectory cannot establish translational wheel slip.

## Prepared telemetry path

![Bounded motor-command plans, Pi timing, Brain commands, the prepared telemetry return, a timestamped journal and analysis between trials. Camera input remains planned.](images/experiment-workflow.png)

The matching [Brain source](../vex_iq/brain_experiments.py) and [Pi runner](../raspberry_pi/run_experiment.py) implement the separate [protocol 2](PROTOCOL_EXPERIMENTS_V2.md). The prepared journal records:

- The bounded plan, its hash and operator-supplied trial conditions.
- Integer motor commands in **L, R, F, B** order.
- Session, command and sample counters that associate sensor samples with applied commands.
- Four motor encoder positions in degrees and four measured speeds in RPM.
- Inertial rotation in degrees and Z-axis angular rate in degrees per second, in the sensor's frame.
- Brain command receipt/application and sensor-read timestamps, plus Pi-side timing and the final session result.

Sensor reads are sequential. A sample records their start and end times, rather than claiming all sensor values were measured at one instant. The gyro frame must be related to the mounted chassis frame before interpreting it as chassis yaw.

The legacy `M,L,R,F,B` Brain example sends no USB acknowledgment or telemetry and has no watchdog. Loading the matching experimental firmware and completing the [bench checks](EXPERIMENTS.md#bench-validation-before-motion) are required before treating the prepared return channel as available on a robot. The existing runner's command and duration limits continue to apply.

## Planned camera arrangements

![Comparison of a fixed overhead camera tracking a robot-mounted marker and an onboard upward-facing camera tracking mapped ceiling markers. Both are planned integrations.](images/apriltag-camera-setups.png)

### Fixed overhead camera, one marker on the robot

A camera fixed above the test area observes a flat AprilTag rigidly attached to the robot. With calibrated optics, a known camera-to-test-area relationship and a known marker-to-chassis offset, the image can provide body X/Y position and heading independently of wheel rotation.

For approximately planar motion at a known marker height, a calibrated plane mapping can be used. Calibration must account for the marker being above the floor. Changes in body height or tilt, lens distortion and image blur remain error sources. Reference points or a calibration board can establish the mapping during setup; they need not all remain visible in every trial.

This is the proposed starting arrangement for drivetrain characterization. It keeps the observation geometry fixed and makes it easier to compare repeated trajectories. The camera must cover the entire selected test area, including the marker near its boundaries. Loss or occlusion of the single marker means a missing visual observation.

### Onboard camera, multiple fixed ceiling markers

An upward-facing camera fixed to the chassis observes ceiling AprilTags with mapped coordinates. Combining visible corners from several spatially separated markers can estimate camera pose, which is then transformed into chassis pose using the measured mounting offset.

This arrangement lets image processing travel with the robot. It requires a sufficiently accurate marker map, camera calibration and useful marker coverage throughout the test area. Adding markers helps visibility and geometric constraints, but does not remove systematic calibration or map errors. A single camera can perform this task; stereo is optional.

Both arrangements are design proposals. No accuracy, detection rate, frame rate or end-to-end latency has been measured for this project's camera setup. Position estimates discussed during planning must not be presented as benchmark results.

## Aligning camera and motor measurements

The proposed visual stream would record frame identifiers, the best available capture timestamp, detected marker IDs, body pose and quality information. Capture settings, calibration and the source of each timestamp should accompany a trial. These camera fields are not implemented in the current JSONL runner.

Brain and Pi clocks are different. Pi receipt time includes USB delivery delay; camera processing completion time includes capture and processing delay. Neither is automatically the time of the underlying physical observation. A future alignment/fusion layer must estimate clock relationships and measurement age before comparing transitions or applying feedback. Simply subtracting timestamps from different clocks does not measure one-way latency.

External displacement can then be compared with motion predicted from wheel rotation after calibrating wheel geometry and direction signs. Disagreement can indicate slip, model error or timing error; it should not automatically be attributed to a particular wheel losing traction.

## Repeatable trials and analysis

Start by validating the zero-only telemetry plan and local stopping behaviour on a bench. Next characterize individual motors and direction signs, then validate camera measurements at independently measured positions and headings. Only then compare chassis trials under recorded conditions.

Keep surface, payload and command profile consistent when testing another variable. Preserve raw observations and missing samples. Report position/heading bias, repeatability, error distributions and measurement age separately; a stable coordinate readout alone does not establish absolute accuracy. Camera and motor data collection are additional work, so there are no recorded drivetrain performance results in this repository yet.

A person or AI planner can choose a bounded plan, inspect its journal and propose the next trial. Execution timing, stopping and any future fast feedback loop belong in local software. The repository does not include a deployed autonomous AI control service. Credentials, machine-specific connection details, raw journals and room recordings stay outside version control.

## Implementation and background

- [Current experiment setup, limits and log collection](EXPERIMENTS.md)
- [Protocol 2 fields and timing semantics](PROTOCOL_EXPERIMENTS_V2.md)
- [AprilTag pose estimation and calibration inputs](https://github.com/AprilRobotics/apriltag#pose-estimation)
- [OpenCV planar mappings and perspective correction](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html)
- [PhotonVision multiple-marker localization and map requirements](https://docs.photonvision.org/en/v2026.3.3/docs/apriltag-pipelines/multitag.html)
