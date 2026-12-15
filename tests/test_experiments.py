"""Offline controller/serial integration; no real robot or sensor measurements."""

import importlib.util
import io
from contextlib import redirect_stderr, redirect_stdout
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'raspberry_pi'))
from experiment_protocol import command_packet, parse_state
from run_experiment import run, validate_plan


def load_brain():
    spec = importlib.util.spec_from_file_location('brain_under_test', ROOT / 'vex_iq/brain_experiments.py')
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'vex': ModuleType('vex')}):
        spec.loader.exec_module(module)
    return module


BRAIN = load_brain()
remote_spec = importlib.util.spec_from_file_location('remote_under_test', ROOT / 'tools/run_pi_experiment.py')
REMOTE = importlib.util.module_from_spec(remote_spec)
remote_spec.loader.exec_module(REMOTE)
RUN_ID = 'abcd1234'


class Clock:
    ns = 0

    def __call__(self):
        return self.ns

    def ms(self):
        return self.ns // 1_000_000

    def sleep(self, seconds):
        self.ns += round(seconds * 1_000_000_000)


class FakePort:
    """Deterministic firmware endpoint; sensor values are arbitrary test fixtures."""

    def __init__(self, clock, *, silent_after=None, disconnected_after=None, ignore_commands=False,
                 fragment_bytes=None):
        self.clock = clock
        self.silent_after = silent_after
        self.disconnected_after = disconnected_after
        self.ignore_commands = ignore_commands
        self.fragment_bytes = fragment_bytes
        self.output = bytearray()
        self.writes = []
        self.applied = []
        self.values = (0, 0, 0, 0)
        self.controller = BRAIN.ExperimentController(self.apply, self.stop, clock.ms)
        self.next_sample = 0
        self.sample = 0

    def stop(self):
        self.values = (0, 0, 0, 0)

    def apply(self, values):
        self.values = values
        self.applied.append((self.clock(), values))

    def connected(self):
        if self.disconnected_after is not None and self.clock() >= self.disconnected_after:
            raise OSError('USB unplugged (test fixture)')

    def write(self, data):
        self.connected()
        self.writes.append(data)
        request = BRAIN.parse_request(data.decode('ascii'))
        if request is not None and not (self.ignore_commands and request[0] == 'C2'):
            response = self.controller.handle(request, self.clock.ms())
            if response:
                self.output.extend((response + '\n').encode('ascii'))
        return len(data)

    @property
    def in_waiting(self):
        self.connected()
        self.controller.watchdog(self.clock.ms())
        if self.silent_after is not None and self.clock() >= self.silent_after:
            self.output.clear()
            return 0
        if self.controller.run_id is not None and self.clock() >= self.next_sample:
            packet = BRAIN.state_packet(self.controller.metadata(), self.sample,
                                       self.clock.ms(), self.clock.ms(),
                                       [1, 2, 3, 4], self.values, 1.25, -0.5)
            self.output.extend((packet + '\n').encode('ascii'))
            self.sample += 1
            self.next_sample = self.clock() + 20_000_000
        return len(self.output)

    def read(self, count):
        if self.fragment_bytes is not None:
            count = min(count, self.fragment_bytes)
        result = bytes(self.output[:count])
        del self.output[:count]
        return result


class ProtocolTests(unittest.TestCase):
    def test_lrfb_wire_order_and_range_rejection(self):
        self.assertEqual(command_packet(RUN_ID, 65535, (1, -2, 3, -4)),
                         b'C2,abcd1234,65535,1,-2,3,-4\n')
        for values in ((101, 0, 0, 0), (True, 0, 0, 0), (1, 2, 3), (1.0, 0, 0, 0)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                command_packet(RUN_ID, 0, values)

    def test_firmware_and_host_telemetry_agree(self):
        packet = BRAIN.state_packet((RUN_ID, 7, 1000, 1005, 'ACTIVE'), 8,
                                    1020, 1027, [10, -20, 30, -40], [1, 2, 3, 4], 720.5, -2.5)
        state = parse_state(packet)
        self.assertEqual(state.command_rx_ms, 1000)  # Milliseconds, not multiplied by 1000.
        self.assertEqual(state.position_deg, (10, -20, 30, -40))
        self.assertEqual(state.velocity_rpm, (1, 2, 3, 4))
        self.assertEqual(state.gyro_rotation_deg, 720.5)
        self.assertEqual(state.gyro_z_dps, -2.5)
        for bad in (packet.replace('720.50', 'nan'), packet.replace('1020,1027', '1020,1000'),
                    packet.replace('ACTIVE', 'UNKNOWN'), packet + ',extra'):
            with self.subTest(packet=bad), self.assertRaises(ValueError):
                parse_state(bad)

    def test_legacy_and_invalid_packets_cannot_actuate_new_firmware(self):
        for line in ('M,100,100,100,100', 'C2,abcd1234,0,101,0,0,0',
                     'C2,abcd1234,0,20.0,0,0,0', 'C2,invalid!,0,1,2,3,4'):
            self.assertIsNone(BRAIN.parse_request(line))


class BrainTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.port = FakePort(self.clock)
        self.control = self.port.controller
        self.control.handle(('HELLO2', RUN_ID), 0)

    def command(self, seq, values, received=None):
        self.control.handle(('C2', RUN_ID, seq, values),
                            self.clock.ms() if received is None else received)

    def test_first_command_must_be_zero_and_session_must_match(self):
        self.command(0, (12, 0, 0, 0))
        self.assertEqual(self.control.command_seq, -1)
        self.command(0, (0, 0, 0, 0))
        self.control.handle(('C2', '11111111', 1, (12, 0, 0, 0)), 0)
        self.assertEqual(self.port.values, (0, 0, 0, 0))

    def test_watchdog_expiry_is_latched_and_duplicate_does_not_refresh(self):
        self.command(0, (0, 0, 0, 0))
        self.command(1, (12, 0, 0, 0))
        self.clock.sleep(0.1)
        self.command(1, (12, 0, 0, 0))
        self.clock.sleep(0.05)
        self.control.watchdog(self.clock.ms())
        self.assertEqual(self.port.values, (0, 0, 0, 0))
        self.assertEqual(self.control.status, 'TIMEOUT')
        self.command(2, (12, 0, 0, 0))
        self.assertEqual(self.port.values, (0, 0, 0, 0))

    def test_stale_mailbox_request_does_not_move_motors(self):
        self.command(0, (0, 0, 0, 0))
        self.clock.sleep(0.1)
        self.command(1, (12, 0, 0, 0), received=-100)
        self.assertEqual(self.port.values, (0, 0, 0, 0))
        self.assertEqual(self.control.command_seq, 0)

    def test_sequence_wrap_and_stop_latch(self):
        self.command(65535, (0, 0, 0, 0))
        self.command(0, (12, -12, 0, 0))
        self.assertEqual(self.port.values, (12, -12, 0, 0))
        self.control.handle(('STOP2', RUN_ID), 0)
        self.command(1, (12, 0, 0, 0))
        self.assertEqual(self.port.values, (0, 0, 0, 0))
        self.assertEqual(self.control.status, 'STOPPED')


class ExperimentTests(unittest.TestCase):
    def plan(self):
        return validate_plan({'schema': 2, 'steps': [{'duration_s': 0.3, 'motors_pct': [12, 0, 0, 0]}]})

    def test_plan_bounds_and_no_hidden_overrange_normalization(self):
        for duration, values in ((float('nan'), [0]*4), (3, [0]*4), (0.3, [31, 0, 0, 0])):
            with self.subTest(duration=duration, values=values), self.assertRaises(ValueError):
                validate_plan({'schema': 2, 'steps': [{'duration_s': duration, 'motors_pct': values}]})
        with self.assertRaises(ValueError):
            validate_plan({'schema': 2, 'steps': [{'duration_s': 2, 'motors_pct': [0]*4}]*8})

    def test_complete_trial_logs_commands_sensor_frames_and_reported_stop(self):
        clock = Clock()
        port = FakePort(clock)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'trial.jsonl'
            result = run(self.plan(), port, path, run_id=RUN_ID, clock=clock, sleep=clock.sleep)
            events = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(result['brain_stop_reported'])
        self.assertEqual(result['missing_samples'], 0)
        self.assertGreater(result['samples_received'], 50)
        self.assertEqual(port.values, (0, 0, 0, 0))
        self.assertTrue(port.writes[-1].startswith(b'STOP2,'))
        motions = [(at, values) for at, values in port.applied if any(values)]
        self.assertTrue(motions)
        self.assertTrue(all(500_000_000 <= at < 801_000_000 for at, _ in motions))
        self.assertTrue(any(e['event'] == 'tx' and e['motors_pct'] == [12, 0, 0, 0] for e in events))
        states = [event for event in events if event['event'] == 'state']
        self.assertEqual(states[-1]['status'], 'STOPPED')
        self.assertEqual(states[0]['position_deg'], [1, 2, 3, 4])

    def test_missing_feedback_aborts_and_attempts_stop(self):
        clock = Clock()
        port = FakePort(clock, silent_after=650_000_000)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(TimeoutError, 'telemetry is stale|acknowledging'):
                run(self.plan(), port, Path(temporary)/'trial.jsonl', run_id=RUN_ID, clock=clock, sleep=clock.sleep)
        self.assertTrue(port.writes[-1].startswith(b'STOP2,'))
        self.assertEqual(port.controller.status, 'STOPPED')

    def test_usb_fragments_are_reassembled_before_parsing(self):
        clock = Clock()
        port = FakePort(clock, fragment_bytes=17)
        with tempfile.TemporaryDirectory() as temporary:
            result = run(self.plan(), port, Path(temporary)/'trial.jsonl', run_id=RUN_ID,
                         clock=clock, sleep=clock.sleep)
        self.assertTrue(result['brain_stop_reported'])
        self.assertEqual(result['missing_samples'], 0)

    def test_unacknowledged_commands_abort_before_motion(self):
        clock = Clock()
        port = FakePort(clock, ignore_commands=True)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(TimeoutError, 'acknowledging'):
                run(self.plan(), port, Path(temporary)/'trial.jsonl', run_id=RUN_ID, clock=clock, sleep=clock.sleep)
        self.assertTrue(all(b',12,' not in packet for packet in port.writes))

    def test_usb_disconnect_aborts_and_firmware_watchdog_stops_later(self):
        clock = Clock()
        port = FakePort(clock, disconnected_after=650_000_000)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'trial.jsonl'
            with self.assertRaisesRegex(OSError, 'USB unplugged'):
                run(self.plan(), port, path, run_id=RUN_ID, clock=clock, sleep=clock.sleep)
            self.assertFalse(json.loads(path.read_text(encoding='utf-8').splitlines()[-1])['brain_stop_reported'])
        clock.sleep(0.2)
        port.controller.watchdog(clock.ms())
        self.assertEqual(port.values, (0, 0, 0, 0))
        self.assertEqual(port.controller.status, 'TIMEOUT')

    def test_existing_log_is_not_overwritten_or_used_to_start_session(self):
        clock = Clock()
        port = FakePort(clock)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'existing.jsonl'
            path.write_text('preserve', encoding='utf-8')
            with self.assertRaises(FileExistsError):
                run(self.plan(), port, path, run_id=RUN_ID, clock=clock, sleep=clock.sleep)
            self.assertEqual(path.read_text(encoding='utf-8'), 'preserve')
        self.assertEqual(port.writes, [])

    def test_missing_new_firmware_never_sends_a_motor_command(self):
        clock = Clock()
        port = FakePort(clock)
        def ignore_request(data):
            port.writes.append(data)
            return len(data)
        port.write = ignore_request
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(TimeoutError, 'READY2'):
            run(self.plan(), port, Path(temporary)/'trial.jsonl', run_id=RUN_ID,
                clock=clock, sleep=clock.sleep)
        self.assertFalse(any(packet.startswith(b'C2,') for packet in port.writes))

    def test_keyboard_interrupt_during_motion_attempts_stop_and_logs_error(self):
        clock = Clock()
        port = FakePort(clock)
        interrupted = False
        def sleep(seconds):
            nonlocal interrupted
            clock.sleep(seconds)
            if clock() >= 650_000_000 and not interrupted:
                interrupted = True
                raise KeyboardInterrupt()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'trial.jsonl'
            with self.assertRaises(KeyboardInterrupt):
                run(self.plan(), port, path, run_id=RUN_ID, clock=clock, sleep=sleep)
            summary = json.loads(path.read_text(encoding='utf-8').splitlines()[-1])
        self.assertTrue(summary['brain_stop_reported'])
        self.assertIn('KeyboardInterrupt', summary['error'])
        self.assertEqual(port.values, (0, 0, 0, 0))


class RemoteTests(unittest.TestCase):
    def test_cli_requires_explicit_connection_configuration_without_ssh(self):
        arguments = ['run_pi_experiment.py', str(ROOT/'experiments/telemetry_only.json'),
                     '--host', 'robot.example', '--dry-run']
        with patch.object(REMOTE.sys, 'argv', arguments), patch.object(REMOTE.subprocess, 'run') as command:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                REMOTE.main()
            self.assertEqual(caught.exception.code, 2)
            command.assert_not_called()

    def test_configured_cli_dry_run_opens_neither_ssh_nor_usb(self):
        arguments = ['run_pi_experiment.py', str(ROOT/'experiments/telemetry_only.json'),
                     '--host', 'robot.example', '--user', 'robot',
                     '--remote-root', '/home/robot/trials', '--remote-python', '/usr/bin/python3', '--dry-run']
        output = io.StringIO()
        with patch.object(REMOTE.sys, 'argv', arguments), patch.object(REMOTE.subprocess, 'run') as command:
            with redirect_stdout(output):
                self.assertEqual(REMOTE.main(), 0)
            command.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertFalse(result['ssh_started'])
        self.assertFalse(result['hardware_opened'])
        self.assertEqual(result['destination'], 'robot@robot.example')

    def test_dry_run_starts_no_ssh_and_creates_no_directories(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(REMOTE.subprocess, 'run') as command:
            output = Path(temporary)/'jobs'
            result = REMOTE.execute(ROOT/'experiments/telemetry_only.json', 'robot.example', 'robot',
                                    '/home/robot/trials', '/usr/bin/python3', '/dev/ttyACM1',
                                    output, dry_run=True)
            command.assert_not_called()
            self.assertFalse(output.exists())
            self.assertFalse(result['ssh_started'])

    def test_remote_paths_and_destination_cannot_inject_shell_commands(self):
        for value in ('relative', '/home/robot/../other', '/home/robot/$(whoami)', '/tmp/a b'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                REMOTE.remote_path(value)
        with tempfile.TemporaryDirectory() as temporary, self.assertRaises(ValueError):
            REMOTE.execute(ROOT/'experiments/telemetry_only.json', '-oProxyCommand=bad', 'robot',
                           '/home/robot/trials', '/usr/bin/python3', '/dev/ttyACM1', temporary)

    def test_failed_remote_trial_still_downloads_its_log(self):
        calls = []
        def command(args, **kwargs):
            calls.append(args)
            if args[0] == 'ssh' and 'run_experiment.py' in args[-1]:
                return SimpleNamespace(returncode=1, stdout='', stderr='test failure')
            if args[0] == 'scp' and args[-2].endswith('/run.jsonl'):
                Path(args[-1]).write_text('{"event":"finish","error":"test failure"}\n', encoding='utf-8')
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with tempfile.TemporaryDirectory() as temporary, patch.object(REMOTE.subprocess, 'run', command):
            with self.assertRaisesRegex(RuntimeError, 'Trial or log collection failed'):
                REMOTE.execute(ROOT/'experiments/telemetry_only.json', 'robot.example', 'robot',
                               '/home/robot/trials', '/usr/bin/python3', '/dev/ttyACM1', temporary)
            jobs = list(Path(temporary).iterdir())
            collection = json.loads((jobs[0]/'collection.json').read_text(encoding='utf-8'))
            self.assertTrue(collection['log_collected'])
            self.assertFalse(collection['log_validated'])
        self.assertTrue(calls[-1][-2].endswith('/run.jsonl'))

    def test_success_requires_a_collected_matching_completed_journal(self):
        plan = validate_plan(json.loads((ROOT/'experiments/telemetry_only.json').read_text(encoding='utf-8')))
        def command(args, **kwargs):
            if args[0] == 'scp' and args[-2].endswith('/run.jsonl'):
                events = [{'event': 'start', 'source': 'hardware', 'plan_sha256': plan.sha256},
                          {'event': 'finish', 'error': None, 'brain_stop_reported': True}]
                Path(args[-1]).write_text(''.join(json.dumps(event)+'\n' for event in events), encoding='utf-8')
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with tempfile.TemporaryDirectory() as temporary, patch.object(REMOTE.subprocess, 'run', command):
            result = REMOTE.execute(ROOT/'experiments/telemetry_only.json', 'robot.example', 'robot',
                                    '/home/robot/trials', '/usr/bin/python3', '/dev/ttyACM1', temporary)
        self.assertTrue(result['log_collected'])
        self.assertTrue(result['log_validated'])


if __name__ == '__main__':
    unittest.main()
