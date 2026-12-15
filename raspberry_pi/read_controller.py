"""Diagnostic display for the reusable controller_input library."""

import time

from controller_input import GameController, list_controllers


REPORT_INTERVAL_S = 0.2


def main() -> int:
    controllers = list_controllers()
    if not controllers:
        print("Контроллер не найден. Подключи его и запусти скрипт снова.")
        return 1

    print(f"Найдено контроллеров: {len(controllers)}")
    for device in controllers:
        print(
            f"[{device.index}] {device.name} | "
            f"axes={device.axis_count} "
            f"buttons={device.button_count} "
            f"hats={device.hat_count}"
        )

    print("\nЧитаю контроллер 0. Двигай стики/нажимай кнопки; остановка — Ctrl+C.\n")

    try:
        with GameController(device_index=0) as controller:
            while True:
                state = controller.read()
                axes = [round(value, 3) for value in state.axes]
                buttons = [i for i, pressed in enumerate(state.buttons) if pressed]
                print(f"axes={axes} | buttons={buttons} | hats={list(state.hats)}", flush=True)
                time.sleep(REPORT_INTERVAL_S)
    except KeyboardInterrupt:
        print("\nОстановлено.")
        return 0
    except RuntimeError as error:
        print(f"Контроллер недоступен: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
