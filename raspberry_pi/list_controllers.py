"""Print the available Pygame controllers without opening the robot USB port."""

from controller_input import list_controllers


def main() -> int:
    controllers = list_controllers()
    print(f"Gamepads: {len(controllers)}")
    for device in controllers:
        print(
            f"[{device.index}] {device.name} | "
            f"axes={device.axis_count} "
            f"buttons={device.button_count} "
            f"hats={device.hat_count}"
        )
    return 0 if controllers else 1


if __name__ == "__main__":
    raise SystemExit(main())
