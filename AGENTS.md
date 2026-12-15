# Project context

- Four ordinary omni wheels: one at each side, in L/R/F/B order. This is not a mecanum drivetrain.
- `vex_iq/brain_experiments.py` and `raspberry_pi/run_experiment.py` implement protocol 2. Prefixes are HELLO2/C2/S2/STOP2; run IDs and command/sample counters connect commands with telemetry.
- The experiment firmware, timing and watchdog have only been tested offline. Do not claim hardware validation, measured slip, measured latency or a working autonomous AI service without real evidence.
- The separate legacy `brain_usb_drive.py` example uses M,L,R,F,B. It has no watchdog, no USB reply and no telemetry; it must not be paired with the protocol 2 client. Its initial spin behaviour is documented in `docs/PROTOCOL_CURRENT.md`.
- Hardware mapping: L=7/True, R=6/False, F=1/True, B=12/False. Physical direction signs require bench validation.
- Brain Timer.system() already returns milliseconds. The experiment motor/watchdog task is separate from USB input and sensor/output tasks; runtime scheduling still needs validation on VEX hardware.
- Keep machine-specific configuration, SSH credentials, private addresses, raw logs and recordings outside Git. SSH connection settings are explicit CLI arguments; never introduce a person's home directory as a default.
- Manufacturer CAD, geometry libraries, source archives and Git history from other distributions are not included. Use official download links and respect their separate terms.
- ROS 2, AprilTag localization, external camera coordinates and automatic chassis tuning are planned, not implemented.
- Motion timing belongs in the local controller; higher-level planning and analysis happen between bounded trials.

## Verification

```bash
python -m compileall -q raspberry_pi vex_iq tools
python -m unittest discover -s tests -v
python raspberry_pi/run_experiment.py experiments/telemetry_only.json --dry-run
```

Tests use fake devices. Do not open real serial ports or run a moving experiment as part of desktop verification. A VEXcode runtime check and a physical watchdog/USB-disconnect bench test are required before floor trials.
