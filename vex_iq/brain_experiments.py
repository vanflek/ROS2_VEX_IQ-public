#vex:disable=repl
"""Standalone VEXcode IQ program for experiment protocol 2.

Bench validation is required; desktop tests cannot validate VEX scheduling/USB.
brain_usb_drive.py is the separate legacy compatibility example.
"""
from vex import *
import sys

PERIOD_MS = 20
WATCHDOG_MS = 150
CONTROL_MS = 5


def parse_request(line):
    fields = line.strip().split(",")
    if len(fields) < 2 or len(fields[1]) != 8:
        return None
    run_id = fields[1]
    if any(c not in "0123456789abcdef" for c in run_id):
        return None
    if len(fields) == 2 and fields[0] in ("HELLO2", "STOP2"):
        return (fields[0], run_id)
    if len(fields) != 7 or fields[0] != "C2":
        return None
    try:
        seq = int(fields[2])
        values = tuple(int(value) for value in fields[3:7])
    except ValueError:
        return None
    if not 0 <= seq <= 65535 or any(value < -100 or value > 100 for value in values):
        return None
    return ("C2", run_id, seq, values)


class ExperimentController:
    """Single-owner state machine; the USB reader only publishes mailbox tuples."""

    def __init__(self, apply, stop, clock_ms):
        self.apply = apply
        self.stop = stop
        self.clock_ms = clock_ms
        self.run_id = None
        self.sample_seq = 0
        self.command_seq = -1
        self.command_rx_ms = -1
        self.command_apply_ms = -1
        self.status = "IDLE"
        self.stop()

    def fault(self):
        self.status = "FAULT"
        try:
            self.stop()
        except Exception:
            pass

    def watchdog(self, now_ms):
        age = now_ms - self.command_rx_ms
        if self.status == "ACTIVE" and (age >= WATCHDOG_MS or age < 0):
            self.stop()
            self.status = "TIMEOUT"

    def handle(self, request, received_ms):
        now = self.clock_ms()
        self.watchdog(now)
        kind, run_id = request[:2]
        if kind == "HELLO2":
            self.stop()
            self.run_id = run_id
            self.sample_seq = 0
            self.command_seq = -1
            self.command_rx_ms = -1
            self.command_apply_ms = -1
            self.status = "IDLE"
            return "READY2,{},{},{}".format(run_id, PERIOD_MS, WATCHDOG_MS)
        if run_id != self.run_id:
            return None
        if kind == "STOP2":
            self.stop()
            self.status = "STOPPED"
            return None
        if self.status not in ("IDLE", "ACTIVE"):
            return None
        seq, values = request[2:4]
        if self.command_seq < 0:
            if any(values):
                return None  # Every session must first receive an explicit zero command.
        elif not 0 < ((seq - self.command_seq) & 65535) < 32768:
            return None  # A duplicate/replayed command does not refresh the watchdog.
        if not 0 <= now - received_ms < WATCHDOG_MS:
            return None
        self.apply(values)
        self.command_seq = seq
        self.command_rx_ms = received_ms
        self.command_apply_ms = self.clock_ms()
        self.status = "ACTIVE"
        return None

    def metadata(self):
        return (self.run_id, self.command_seq, self.command_rx_ms,
                self.command_apply_ms, self.status)


def state_packet(metadata, sample_seq, start_ms, end_ms, positions, velocities, angle, rate):
    run_id, command_seq, received_ms, applied_ms, status = metadata
    fields = ["S2", run_id, str(sample_seq), str(command_seq), str(received_ms),
              str(applied_ms), str(start_ms), str(end_ms)]
    fields += ["{:.2f}".format(value) for value in positions]
    fields += ["{:.2f}".format(value) for value in velocities]
    fields += ["{:.2f}".format(angle), "{:.2f}".format(rate), status]
    return ",".join(fields)


def main():
    brain = Brain()
    inertial = Inertial()
    motors = (Motor(Ports.PORT7, True), Motor(Ports.PORT6, False),
              Motor(Ports.PORT1, True), Motor(Ports.PORT12, False))

    def clock_ms():
        # VEX Timer.system() ALREADY returns milliseconds; do not multiply by 1000.
        return int(brain.timer.system())

    def stop_all():
        failed = False
        for motor in motors:
            try:
                motor.stop(BRAKE)
            except Exception:
                failed = True
        if failed:
            raise RuntimeError("Motor stop failed")

    def apply(values):
        for motor, value in zip(motors, values):
            if value == 0:
                motor.stop(BRAKE)
            else:
                motor.spin(FORWARD if value > 0 else REVERSE, abs(value), PERCENT)

    stop_all()
    brain.screen.clear_screen()
    brain.screen.set_cursor(1, 1)
    brain.screen.print("CALIBRATING")
    inertial.calibrate()
    while inertial.is_calibrating():
        wait(20, MSEC)
    controller = ExperimentController(apply, stop_all, clock_ms)
    brain.screen.clear_screen()
    brain.screen.set_cursor(1, 1)
    brain.screen.print("EXPERIMENT V2")
    # Only the reader writes mailbox; publishing one immutable tuple avoids clearing races.
    mailbox = [(-1, None, 0)]
    published = [None]
    sensor_fault = [False]

    def control_task():
        handled = -1
        generation = 0
        ready_response = None
        while True:
            try:
                if sensor_fault[0] or controller.status == "FAULT":
                    controller.fault()
                else:
                    controller.watchdog(clock_ms())
                    event_id, request, received_ms = mailbox[0]
                    if event_id != handled:
                        handled = event_id
                        response = controller.handle(request, received_ms)
                        if response:
                            generation += 1
                            ready_response = response
            except Exception:
                controller.fault()
            # Motor control/watchdog never waits for sensor reads or USB output.
            published[0] = (generation, ready_response, controller.metadata())
            wait(CONTROL_MS, MSEC)

    def telemetry_task():
        generation = -1
        sample_seq = 0
        next_sample = clock_ms()
        while True:
            snapshot = published[0]
            if snapshot is not None:
                snapshot_generation, ready_response, metadata = snapshot
                if metadata[0] is not None:
                    try:
                        if snapshot_generation != generation:
                            print(ready_response)
                            generation = snapshot_generation
                            sample_seq = 0
                            next_sample = clock_ms()
                        if metadata[4] == "FAULT":
                            print("FAULT2," + metadata[0])
                        elif clock_ms() >= next_sample:
                            # Metadata is as of sample start. Sensor reads are sequential.
                            start = clock_ms()
                            positions = [motor.position(DEGREES) for motor in motors]
                            velocities = [motor.velocity(RPM) for motor in motors]
                            angle = inertial.rotation(DEGREES)
                            rate = inertial.gyro_rate(ZAXIS)
                            end = clock_ms()
                            print(state_packet(metadata, sample_seq, start, end,
                                               positions, velocities, angle, rate))
                            sample_seq += 1
                            next_sample += PERIOD_MS
                            if next_sample < clock_ms():
                                next_sample = clock_ms() + PERIOD_MS
                    except Exception:
                        sensor_fault[0] = True
            wait(5, MSEC)

    tasks = (Thread(control_task), Thread(telemetry_task))
    event_id = 0
    buffer = ""
    discarding = False
    while True:
        character = sys.stdin.read(1)
        if not character:
            wait(5, MSEC)
            continue
        if character == "\n":
            if not discarding:
                request = parse_request(buffer)
                if request is not None:
                    mailbox[0] = (event_id, request, clock_ms())
                    event_id += 1
            buffer = ""
            discarding = False
        elif not discarding:
            buffer += character
            if len(buffer) > 96:
                buffer = ""
                discarding = True


if __name__ == "__main__":
    main()
