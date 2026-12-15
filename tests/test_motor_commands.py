"""Test legacy command compatibility without hardware or source archives."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
PI = ROOT / "raspberry_pi"
sys.path.insert(0, str(PI))

from motor_commands import motor_commands, motor_message


class MotorCommandsTests(unittest.TestCase):
    def test_current_wire_format_and_wheel_order(self):
        cases = [
            ((0, 0, 0, 0), "M,0,0,0,0\n"),
            ((0, 0, 0, 1), "M,100,100,100,100\n"),
            ((0, 0, 1, 0), "M,-100,-100,100,100\n"),
            ((1, 0, 0, 0), "M,-100,100,-100,100\n"),
            ((-1, 0, 0, 0), "M,100,-100,100,-100\n"),
        ]
        for axes, expected in cases:
            with self.subTest(axes=axes):
                self.assertEqual(motor_message(motor_commands(axes)), expected)

    def test_original_rounding_to_tens(self):
        for value, expected in ((0.04, 0), (0.05, 0), (0.15, 20), (-0.15, -20)):
            with self.subTest(value=value):
                self.assertEqual(motor_commands((0, 0, 0, value)), (expected,) * 4)

    def test_imported_mixing_is_not_silently_clamped(self):
        self.assertEqual(motor_commands((1, 0, 1, 1)), (-100, 100, 100, 300))

    def test_short_controller_axis_list_has_a_clear_error(self):
        with self.assertRaises(ValueError):
            motor_commands((0, 0, 0))




class DriverTests(unittest.TestCase):
    def load_driver(self):
        serial_module = ModuleType("serial")
        serial_module.Serial = MagicMock()
        serial_module.SerialException = OSError
        controller_module = ModuleType("controller_input")
        controller_module.GameController = MagicMock()
        spec = importlib.util.spec_from_file_location("driver_under_test", PI / "robot_control.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"serial": serial_module, "controller_input": controller_module}):
            spec.loader.exec_module(module)
        return module, serial_module.Serial, controller_module.GameController

    def test_import_does_not_open_usb_or_initialize_a_controller(self):
        _, serial_factory, controller_factory = self.load_driver()
        serial_factory.assert_not_called()
        controller_factory.assert_not_called()

    def test_driver_writes_current_packet_without_waiting_for_ack(self):
        driver, serial_factory, controller_factory = self.load_driver()
        device = serial_factory.return_value.__enter__.return_value
        device.readline.side_effect = AssertionError("Current Brain sends no ACK")
        controller = controller_factory.return_value.__enter__.return_value
        controller.name = "Test gamepad"
        controller.read.side_effect = [SimpleNamespace(axes=(0, 0, 0, 1)), KeyboardInterrupt]
        with patch.object(driver.time, "sleep") as sleep, patch("builtins.print"):
            with self.assertRaises(KeyboardInterrupt):
                driver.run("test-port", controller_index=0)
        serial_factory.assert_called_once_with("test-port", 115200, timeout=1)
        device.write.assert_called_once_with(b"M,100,100,100,100\n")
        device.flush.assert_called_once()
        device.readline.assert_not_called()
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.3, 0.01, 0.02])
        serial_factory.return_value.__exit__.assert_called_once()
        controller_factory.return_value.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()
