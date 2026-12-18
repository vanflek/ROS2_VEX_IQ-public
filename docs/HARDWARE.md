# Hardware arrangement

The physical prototype uses a Raspberry Pi, a VEX IQ second-generation Brain and four ordinary VEX IQ omni wheels. A wheel sits at the middle of each side, so adjacent wheel directions are 90 degrees apart. Each wheel shaft has two external bearings, eight in total.

| Wheel | Smart Port | Motor reverse flag |
| --- | --- | --- |
| L, left | 7 | True |
| R, right | 6 | False |
| F, front | 1 | True |
| B, back | 12 | False |

These are the configuration values used during development. Check them against the physical wiring before loading a program. The sign of a motor encoder and the sign of the Brain's gyro must be related to the chosen chassis axes by measurement.

The Brain connects to the Pi over USB. On Linux, select **VEX Robotics User Port**, not the communications/programming interface. Inspect the current enumeration with:

```bash
python -m serial.tools.list_ports -v
```

The local gamepad example uses Amazon Luna Controller input through Pygame. Axis layouts vary by controller; inspect them before relying on the legacy mixer.

AprilTag tracking is planned to measure chassis motion. The proposed arrangements are a fixed overhead camera tracking a marker on the robot, or a rigidly mounted onboard camera observing mapped markers on the ceiling. Neither camera capture nor position feedback is implemented in this software distribution. Stereo is not required for these marker-based arrangements. See [motion research and camera experiment design](MOTION_RESEARCH.md).

## Manufacturer resources

- [VEX IQ CAD downloads and usage notice](https://kb.vex.com/hc/en-us/articles/360044338912-CAD-Resources-for-VEX-IQ)
- [VEX IQ Python API](https://api.vex.com/iq2/home/python/index.html)

Mechanical libraries, STEP files and manufacturer STL models are obtained separately under the manufacturer's terms. They are not covered by this project's MIT license.
