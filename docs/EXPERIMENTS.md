# Bounded experiments and telemetry

An external planner or operator provides a JSON plan. The Pi executes it locally, sends motor commands, records sensor responses and stops the session. The host-side SSH tool downloads the journal for analysis. The new firmware/client pair is **hardware-unverified**.

For the research questions this platform is intended to support, and the planned use of an external or onboard AprilTag camera, see [motion research and experiment design](MOTION_RESEARCH.md). Camera capture, camera poses and fusion with motor telemetry are not part of the current runner.

## Programs

- [Brain firmware](../vex_iq/brain_experiments.py): VEXcode IQ source for protocol 2.
- [Pi runner](../raspberry_pi/run_experiment.py): one bounded plan and a JSONL journal.
- [Protocol parser](../raspberry_pi/experiment_protocol.py): command and telemetry validation.
- [Host SSH/SCP runner](../tools/run_pi_experiment.py): upload, execute, retrieve and validate the journal.

The protocol uses HELLO2/C2/S2/STOP2 and L/R/F/B wheel order. It is separate from [legacy M command compatibility](PROTOCOL_CURRENT.md). Load matching firmware before opening a session; the runner will not send motor commands without READY2 and a valid idle sensor frame.

## Bench validation before motion

1. Load the complete `vex_iq/brain_experiments.py` through VEXcode IQ. Keep the Brain stationary during calibration and wait for `EXPERIMENT V2` on its screen.
2. Run `experiments/telemetry_only.json`. It sends zeros only. Check the four encoder positions, four measured RPM values, inertial rotation and Z-axis rate.
3. With the wheels clear of the ground, check stopping when commands cease and when USB is unplugged. The watchdog task is separate from USB input, sensor reads and USB output, but VEX runtime scheduling and physical braking must be verified on the real hardware.
4. Verify L/R/F/B wiring and encoder signs. Relate the inertial sensor's axes and rotation sign to the actual Brain mounting.

A `STOPPED` message reports a completed motor-stop API call. It is not an external measurement of a stationary chassis. Desktop tests do not qualify this prototype as an emergency-stop system. Run only one serial owner; do not run the gamepad sender or a terminal on the same User Port during a trial.

## Plans

```json
{
  "schema": 2,
  "name": "left_motor",
  "metadata": {"surface": "bench", "load": "record before trial"},
  "steps": [{"duration_s": 0.3, "motors_pct": [12, 0, 0, 0]}]
}
```

`motors_pct` contains integer L/R/F/B velocity setpoints. Initial plans are limited to +/-30%, individual steps to 0.05–2 seconds, and total steps to 15 seconds. The runner adds 0.5 seconds of zeros before and after the plan. These are command limits, not measured chassis-speed or acceleration limits.

Examples: [zero-only telemetry](../experiments/telemetry_only.json) and [individual motors at low setpoints](../experiments/single_motors_low.json). The latter moves wheels and is initially a bench test. Command ramps and PID controllers are not applied automatically.

Validate a plan without opening USB:

```bash
python raspberry_pi/run_experiment.py experiments/telemetry_only.json --dry-run
```

## SSH execution and automatic log collection

Install OpenSSH (`ssh` and `scp`) on the host, configure your own authentication, and install pySerial in the selected Python environment on the Pi. The tool does not store passwords, add keys or install packages. `BatchMode=yes` fails if authentication needs an interactive password.

All connection settings are explicit arguments. The following values are examples: replace the hostname, username, home directory and Python environment with your own configuration.

```text
python tools/run_pi_experiment.py experiments/telemetry_only.json --host raspberrypi.local --user robot --remote-root /home/robot/robot-experiments --remote-python /home/robot/venvs/robot/bin/python --dry-run
```

The dry run validates the plan and prints the intended command without SSH or USB. After bench preparation, remove `--dry-run` to execute a real zero-only session. The remote root must be inside the selected user's home; existing project files are not overwritten. Each job gets a new subdirectory containing two Python files and its plan.

The host stores `logs/remote_experiments/<job>/run.jsonl`, stdout, stderr, the plan, SHA-256 hashes of uploaded files and a collection result. The journal must match the plan and end successfully with a reported Brain stop. Failed trials still attempt log collection. A network failure may leave the journal on the Pi; `collection.json` identifies the remote path, and a successful download is not claimed until it completes.

Direct execution on the Pi is also available:

```bash
python raspberry_pi/run_experiment.py experiments/telemetry_only.json --port /dev/ttyACM1
```

Use the currently detected VEX Robotics User Port. The example device path is not a persistent hardware identifier.

## Journal and interpretation

The journal contains the plan, its SHA-256, user-provided conditions, UTC start time, monotonic Pi timestamps, USB write intervals, raw response lines, parsed measurements and the final result. Existing journals are never overwritten. Logs and recordings are ignored by Git.

`run_id` and `command_seq` relate a measurement to the most recently applied command at sample start; `sample_seq` detects missing transmitted telemetry. Brain timestamps record receipt/application of a command and the start/end of sequential sensor reads. The two clocks are not synchronized: do not subtract a Brain timestamp from a Pi timestamp and label the result one-way latency.

Motor encoders measure motor rotation, and the gyro measures sensor rotation. Chassis coordinates, AprilTag tracking and translational slip measurements require additional work. Test fixtures contain synthetic values and provide no measurements of real motor performance.
