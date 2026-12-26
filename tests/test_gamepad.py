"""Xbox/gamepad control tests (fake physical client, sim, static wiring)."""

import asyncio
import os
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("COZMO_SIM_AUDIO", "0")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from companion.robot import Robot, gamepad_wheel_speeds  # noqa: E402
from companion.sim_robot import SimRobot  # noqa: E402

try:
    from companion.server import Hub  # noqa: E402
except ModuleNotFoundError:  # FastAPI is present in Gregg's Companion venv.
    Hub = None


class FakeClient:
    def __init__(self):
        self.drive_calls = []
        self.head_calls = []
        self.lift_calls = []
        self.head_angle = SimpleNamespace(degrees=9.75)  # normalized 0.5
        self.lift_position = SimpleNamespace(ratio=0.2)

    def drive_wheels(self, lwheel_speed, rwheel_speed, duration):
        self.drive_calls.append((lwheel_speed, rwheel_speed, duration))

    def stop_all_motors(self):
        self.drive_calls.append(("stop_all",))

    def set_head_angle(self, angle):
        self.head_calls.append(angle)

    def set_lift_height(self, height):
        self.lift_calls.append(height)


class TestGamepadWheelSpeeds(unittest.TestCase):
    def test_forward_turn_and_boost_caps(self):
        self.assertEqual(gamepad_wheel_speeds(1, 0), (110.0, 110.0))
        # Turning defaults to half response; forward speed is unchanged.
        self.assertEqual(gamepad_wheel_speeds(0, 1), (55.0, -55.0))
        left, right = gamepad_wheel_speeds(1, 1)
        self.assertAlmostEqual(left, 110.0)
        self.assertAlmostEqual(right, 110.0 / 3.0)
        self.assertEqual(
            gamepad_wheel_speeds(1, 0, boost=True), (150.0, 150.0)
        )
        left, right = gamepad_wheel_speeds(5, -5)
        self.assertAlmostEqual(left, 110.0 / 3.0)
        self.assertAlmostEqual(right, 110.0)
        # The scale remains tunable back to the original response.
        self.assertEqual(
            gamepad_wheel_speeds(0, 1, turn_scale=1.0), (110.0, -110.0)
        )


class TestPhysicalGamepadControl(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.robot = Robot()
        self.robot._client = self.client
        self.robot._connected = True
        self.addCleanup(self.robot.shutdown)

    def test_drive_head_lift_accumulate_and_stop_once(self):
        result = self.robot.gamepad_control(
            forward=1, turn=0, head=1, lift=1
        )
        self.assertEqual(self.client.drive_calls, [(110.0, 110.0, 0.11)])
        self.assertAlmostEqual(result["head"], 0.5233)
        self.assertAlmostEqual(result["lift"], 0.23)
        self.assertEqual(len(self.client.head_calls), 1)
        self.assertEqual(len(self.client.lift_calls), 1)

        # Targets accumulate even though fake telemetry has not moved yet.
        result = self.robot.gamepad_control(head=1, lift=-1)
        self.assertAlmostEqual(result["head"], 0.5466)
        self.assertAlmostEqual(result["lift"], 0.2)
        # Returning drive axes to zero stops the wheels exactly once.
        self.assertEqual(self.client.drive_calls[-1], ("stop_all",))
        calls = list(self.client.drive_calls)
        self.robot.gamepad_control()
        self.assertEqual(self.client.drive_calls, calls)

    def test_targets_resync_after_inactivity(self):
        self.robot.gamepad_control(head=1, lift=1)
        self.client.head_angle.degrees = -25.0
        self.client.lift_position.ratio = 0.9
        self.robot._gamepad_last_ts -= 3.0
        result = self.robot.gamepad_control(head=1, lift=-1)
        self.assertAlmostEqual(result["head"], 0.0233)
        self.assertAlmostEqual(result["lift"], 0.87)

    def _block_robot_thread(self):
        started = threading.Event()
        release = threading.Event()

        def block():
            started.set()
            release.wait(2.0)

        self.robot.submit(block)
        self.assertTrue(started.wait(1.0))
        return release

    def test_queued_updates_are_replaced_not_replayed(self):
        release = self._block_robot_thread()
        # Simulate a burst arriving while the single robot thread is busy.
        for _ in range(20):
            self.robot.submit_gamepad_control(1, 0, 1, 1, False)
        self.robot.submit_gamepad_control(-1, 0, 0, 0, False)
        release.set()
        self.robot.submit(lambda: None).result(timeout=2.0)
        # Only the newest update ran; the 20 stale forward/head/lift
        # updates were discarded instead of replayed after release.
        self.assertEqual(self.client.drive_calls, [(-110.0, -110.0, 0.11)])
        self.assertEqual(self.client.head_calls, [])
        self.assertEqual(self.client.lift_calls, [])

    def test_stop_discards_pending_gamepad_update(self):
        release = self._block_robot_thread()
        self.robot.submit_gamepad_control(1, 0, 1, 1, False)
        self.robot.stop_gamepad_now()
        release.set()
        self.robot.submit(lambda: None).result(timeout=2.0)
        self.assertEqual(self.client.drive_calls, [("stop_all",)])
        self.assertEqual(self.client.head_calls, [])
        self.assertEqual(self.client.lift_calls, [])

    def test_watchdog_brakes_when_updates_stop(self):
        self.robot.submit_gamepad_control(1, 0, 0, 0, False)
        self.robot.submit(lambda: None).result(timeout=2.0)
        # No further controller updates arrive; the 300 ms watchdog brakes.
        deadline = threading.Event()
        deadline.wait(0.45)
        self.assertEqual(
            self.client.drive_calls,
            [(110.0, 110.0, 0.11), ("stop_all",)],
        )


class TestSimGamepadControl(unittest.TestCase):
    def test_sim_drive_head_lift_and_stop(self):
        robot = SimRobot()
        self.addCleanup(robot.shutdown)
        before = robot.telemetry()
        result = robot.gamepad_control(
            forward=1, turn=0, head=1, lift=1, boost=True
        )
        after = robot.telemetry()
        self.assertEqual((result["left"], result["right"]), (150.0, 150.0))
        self.assertGreater(after["pose"]["x"], before["pose"]["x"])
        self.assertAlmostEqual(result["head"], 0.5233)
        self.assertAlmostEqual(result["lift"], 0.53)
        robot.gamepad_control()
        self.assertFalse(robot._moving)


@unittest.skipIf(Hub is None, "FastAPI not installed in this test environment")
class TestServerGamepadAction(unittest.TestCase):
    def test_deadman_required_and_axes_clamped(self):
        calls = []
        stops = []
        fake_robot = SimpleNamespace(
            connected=True,
            submit_gamepad_control=lambda *args: calls.append(args),
            stop_gamepad_now=lambda: stops.append(True),
        )
        hub = Hub.__new__(Hub)
        hub.robot = fake_robot
        hub.emotions = SimpleNamespace(interact=lambda: None)
        ws = SimpleNamespace()

        asyncio.run(hub.dispatch(
            {"action": "gamepad", "deadman": False, "forward": 1}, ws
        ))
        self.assertEqual(calls, [])

        asyncio.run(hub.dispatch(
            {
                "action": "gamepad",
                "deadman": True,
                "forward": 5,
                "turn": -5,
                "head": "bad",
                "lift": float("nan"),
                "boost": True,
            },
            ws,
        ))
        self.assertEqual(calls, [(1.0, -1.0, 0.0, 0.0, True)])

        asyncio.run(hub.dispatch({"action": "stop"}, ws))
        self.assertEqual(stops, [True])


class TestGamepadStaticWiring(unittest.TestCase):
    def test_browser_server_and_panel_wiring(self):
        app_js = (ROOT / "companion/static/app.js").read_text()
        index_html = (ROOT / "companion/static/index.html").read_text()
        server_py = (ROOT / "companion/server.py").read_text()

        self.assertIn("navigator.getGamepads", app_js)
        self.assertIn("GAMEPAD_DEADZONE = 0.18", app_js)
        self.assertIn("GAMEPAD_POLL_MS = 100", app_js)
        self.assertIn("const deadman = pressed(4)", app_js)
        self.assertIn("deadman: true", app_js)
        self.assertIn('window.addEventListener("gamepadconnected"', app_js)
        self.assertIn('window.addEventListener("gamepaddisconnected"', app_js)
        self.assertIn('send({ action: "dance" })', app_js)
        self.assertIn('send({ action: "cube_play" })', app_js)
        self.assertIn('id="gamepad-status"', index_html)
        self.assertIn('data-help="gamepad"', index_html)
        self.assertIn('elif action == "gamepad":', server_py)
        self.assertIn('msg.get("deadman") is not True', server_py)
        self.assertIn("r.submit_gamepad_control", server_py)
        self.assertIn("r.stop_gamepad_now", server_py)


if __name__ == "__main__":
    unittest.main()
