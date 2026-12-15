"""Drive the VEX IQ robot from a Pygame controller using M,L,R,F,B commands.

This legacy example preserves the development mixer, rounding and loop delays.
"""

import argparse
import sys
import time

import serial

from controller_input import GameController
from motor_commands import motor_commands, motor_message


DEFAULT_PORT = "/dev/ttyACM1"
BAUDRATE = 115200
STARTUP_DELAY_S = 0.3
INPUT_DELAY_S = 0.01
LOOP_DELAY_S = 0.02


def run(port: str = DEFAULT_PORT, controller_index: int = 0) -> None:
    """Read the controller and write commands; the current Brain sends no ACK."""
    with GameController(device_index=controller_index) as controller:
        with serial.Serial(port, BAUDRATE, timeout=1) as vex:
            time.sleep(STARTUP_DELAY_S)
            vex.reset_input_buffer()
            print(f"Controller: {controller.name}")

            while True:
                state = controller.read()
                time.sleep(INPUT_DELAY_S)
                message = motor_message(motor_commands(state.axes))
                print(message, end="")
                vex.write(message.encode("ascii"))
                vex.flush()
                time.sleep(LOOP_DELAY_S)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=DEFAULT_PORT, help="VEX Robotics User Port")
    parser.add_argument("--controller-index", type=int, default=0)
    args = parser.parse_args()

    try:
        run(port=args.port, controller_index=args.controller_index)
    except KeyboardInterrupt:
        print("\nStopped")
        return 0
    except (serial.SerialException, RuntimeError, IndexError, ValueError) as error:
        print(f"Cannot run robot control: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
