"""Current joystick mixing and ASCII commands for the four-wheel IQ robot.

The wheel order is L, R, F, B. Formulas and rounding match the imported Pi
program; this module does not normalize, clamp or ramp the motor commands.
"""

from collections.abc import Sequence


WheelCommands = tuple[int, int, int, int]


def motor_commands(axes: Sequence[float]) -> WheelCommands:
    """Convert the original controller axes 3, 2 and 0 to motor percentages."""
    if len(axes) < 4:
        raise ValueError("The configured controller must provide at least four axes")

    axis_3 = axes[3] * 100
    axis_2 = axes[2] * 100
    turn = axes[0] * 100

    front = int(round(axis_3 + axis_2 - turn, -1))
    back = int(round(axis_3 + axis_2 + turn, -1))
    left = int(round(axis_3 - axis_2 - turn, -1))
    right = int(round(axis_3 - axis_2 + turn, -1))
    return left, right, front, back


def motor_message(wheels: WheelCommands) -> str:
    """Build the current five-field command, including its final newline."""
    left, right, front, back = wheels
    return f"M,{left},{right},{front},{back}\n"
