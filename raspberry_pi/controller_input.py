"""Reusable Pygame game-controller input module.

Example:
    from controller_input import GameController

    with GameController(device_index=0) as controller:
        state = controller.read()
        print(state.axes, state.buttons, state.hats)

The module returns raw inputs only. It does not apply dead zones, map controls,
or send commands to the VEX Brain.
"""

from dataclasses import dataclass

import pygame


@dataclass(frozen=True)
class ControllerState:
    """One snapshot of raw controller inputs."""

    axes: tuple[float, ...]
    buttons: tuple[bool, ...]
    hats: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class ControllerInfo:
    """Basic information about a connected controller."""

    index: int
    name: str
    axis_count: int
    button_count: int
    hat_count: int


def list_controllers() -> list[ControllerInfo]:
    """Return information for all controllers currently visible to Pygame."""
    if not pygame.get_init():
        pygame.init()
    pygame.joystick.init()

    result = []
    for index in range(pygame.joystick.get_count()):
        joystick = pygame.joystick.Joystick(index)
        joystick.init()
        result.append(
            ControllerInfo(
                index=index,
                name=joystick.get_name(),
                axis_count=joystick.get_numaxes(),
                button_count=joystick.get_numbuttons(),
                hat_count=joystick.get_numhats(),
            )
        )
        joystick.quit()
    return result


class GameController:
    """Read raw axes, buttons, and hats from one Pygame controller."""

    def __init__(self, device_index: int = 0, create_window: bool = True) -> None:
        pygame.init()
        pygame.joystick.init()

        if create_window and not pygame.display.get_init():
            pygame.display.init()
        if create_window and pygame.display.get_surface() is None:
            # Pygame's event queue needs an initialized display. Keep it tiny;
            # callers can set create_window=False in an already managed app.
            pygame.display.set_mode((1, 1))
            pygame.display.set_caption("Controller input")

        count = pygame.joystick.get_count()
        if count == 0:
            raise RuntimeError("No game controller found")
        if not 0 <= device_index < count:
            raise IndexError(
                f"Controller index {device_index} is unavailable; found {count}"
            )

        self._joystick = pygame.joystick.Joystick(device_index)
        self._joystick.init()
        self._closed = False

    @property
    def name(self) -> str:
        return self._joystick.get_name()

    def read(self) -> ControllerState:
        """Pump Pygame events and return a fresh input snapshot."""
        if self._closed or not self._joystick.get_init():
            raise RuntimeError("Controller is closed or disconnected")

        pygame.event.pump()
        axes = tuple(
            self._joystick.get_axis(i)
            for i in range(self._joystick.get_numaxes())
        )
        buttons = tuple(
            bool(self._joystick.get_button(i))
            for i in range(self._joystick.get_numbuttons())
        )
        hats = tuple(
            self._joystick.get_hat(i)
            for i in range(self._joystick.get_numhats())
        )
        return ControllerState(axes=axes, buttons=buttons, hats=hats)

    def close(self) -> None:
        if not self._closed:
            self._joystick.quit()
            self._closed = True

    def __enter__(self) -> "GameController":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
