# Legacy USB command compatibility

The development robot previously used this ASCII line format at 115200 baud:

```text
M,<L>,<R>,<F>,<B>\n
```

There are five fields, no sequence number, and integer percentages in L/R/F/B order. For example, `M,0,0,0,0` followed by LF is the zero command.

[robot_control.py](../raspberry_pi/robot_control.py) implements the legacy Pi sender and [brain_usb_drive.py](../vex_iq/brain_usb_drive.py) is a compact compatibility example for the Brain. It uses L=7/True, R=6/False, F=1/True, B=12/False.

This legacy example starts each motor with `spin(FORWARD)` before its first received command. It does not explicitly initialize the velocity to zero, clamp values, implement a watchdog or send USB replies. It updates the Brain screen and motor setpoints after accepting a line. Blocking input does not stop a motor when communication is lost. These properties describe the compatibility example, not a recommended experiment controller.

The legacy mixer preserves axes 3/2/0 and rounding to tens; its sums may exceed +/-100. Its sender does not wait for ACK and does not send an explicit zero command on exit. Do not assume it has the experiment runner's protections.

For bounded trials and telemetry, use the separate [experiment programs](EXPERIMENTS.md) with [protocol 2](PROTOCOL_EXPERIMENTS_V2.md). A legacy `M` program cannot answer a protocol 2 handshake.
