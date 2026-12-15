#vex:disable=repl
"""Legacy M,L,R,F,B compatibility example, with no watchdog or telemetry.

Use brain_experiments.py for the separate experimental protocol 2.
This example preserves the legacy spin-before-first-command behaviour.
"""
from vex import *
import sys


def main():
    brain = Brain()
    motors = (Motor(Ports.PORT7, True), Motor(Ports.PORT6, False),
              Motor(Ports.PORT1, True), Motor(Ports.PORT12, False))
    brain.screen.clear_screen()
    brain.screen.set_cursor(1, 1)
    brain.screen.print("LEGACY M FORMAT")
    for motor in motors:
        motor.spin(FORWARD)
    while True:
        fields = sys.stdin.readline().strip().split(",")
        if len(fields) != 5 or fields[0] != "M":
            continue
        try:
            values = [int(value) for value in fields[1:5]]
        except ValueError:
            continue
        brain.screen.clear_screen()
        for row, (motor, value) in enumerate(zip(motors, values), 1):
            brain.screen.set_cursor(row, 1)
            brain.screen.print(value)
            motor.set_velocity(value, PERCENT)


if __name__ == "__main__":
    main()
