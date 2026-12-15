# Raspberry Pi programs

| Program | Purpose |
| --- | --- |
| [run_experiment.py](run_experiment.py) | Execute a bounded plan and record command/sensor telemetry using protocol 2 |
| [experiment_protocol.py](experiment_protocol.py) | Validate protocol 2 commands and telemetry |
| [controller_input.py](controller_input.py) | Pygame gamepad input |
| [list_controllers.py](list_controllers.py) | List controllers |
| [read_controller.py](read_controller.py) | Inspect axes, buttons and hats |
| [robot_control.py](robot_control.py) | Legacy gamepad-to-USB example, using M,L,R,F,B |
| [motor_commands.py](motor_commands.py) | Legacy axes 3/2/0 mixer and integer ASCII packet |
| [omni_mixer.py](omni_mixer.py) | Separate coordinate/mixing and command slew helpers |
| [measure_latency.py](measure_latency.py) | PING/PONG diagnostic; requires a matching test program on the Brain |

See [experiment setup and SSH log collection](../docs/EXPERIMENTS.md). The new firmware/client pair is hardware-unverified; desktop tests use fake devices. The legacy sender and experiment runner use different protocols and cannot share the same Brain program.

Install `requirements.txt` into a local virtual environment for hardware use. The USB package is **pyserial**, imported as `serial`. Gamepad programs also need a graphical session for Pygame; the experiment runner can run headlessly over SSH.

Connection settings are supplied as arguments. Never commit a password, SSH key, personal home path, raw journal or recording.
