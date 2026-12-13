"""Navigation tests: pose snapshot + go_to_pose target math (fake pycozmo client).

No robot needed: a fake client records the Pose objects Robot.go_to_pose
builds, so angle/distance handling and the safety cap are verified offline.
"""
import sys
import time
import unittest
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.robot import (  # noqa: E402
    GOTO_MAX_DISTANCE_MM,
    Robot,
    dock_staging_pose,
    same_pose_origin,
    should_auto_return,
    wrap_degrees,
)


class FakeClient:
    def __init__(self, pose):
        self.pose = pose
        self.pose_frame_id = 7
        self.calls = []

    def go_to_pose(self, pose, relative_to_robot=False):
        self.calls.append(pose)


def _robot_at(x, y, angle_deg):
    import pycozmo.util as util

    pose = util.Pose(x, y, 0.0, angle_z=util.Angle(degrees=angle_deg), origin_id=1)
    robot = Robot()
    fake = FakeClient(pose)
    robot._client = fake
    robot._connected = True
    # Fresh heartbeat (firmware 2458 leaves pose_frame_id at 0; freshness
    # comes from the wrapper heartbeat, verified live).
    robot._heartbeat_count = 1
    robot._last_heartbeat_ts = time.time()
    return robot, fake


class TestWrapDegrees(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(wrap_degrees(45), 45)
        self.assertEqual(wrap_degrees(190), -170)
        self.assertEqual(wrap_degrees(-190), 170)
        self.assertEqual(wrap_degrees(360), 0)
        self.assertEqual(wrap_degrees(540), -180)


class TestPoseSnapshot(unittest.TestCase):
    def test_snapshot_fields(self):
        import pycozmo.util as util

        fake = FakeClient(util.Pose(100, 200, 0.0, angle_z=util.Angle(degrees=30), origin_id=1))
        snap = Robot._pose_snapshot(fake)
        self.assertEqual(snap["x"], 100.0)
        self.assertEqual(snap["y"], 200.0)
        self.assertEqual(snap["angle_deg"], 30.0)
        self.assertEqual(snap["origin_id"], 1)
        self.assertEqual(snap["frame_id"], 7)

    def test_snapshot_without_pose(self):
        self.assertEqual(Robot._pose_snapshot(SimpleNamespace()), {})


class TestGoToPose(unittest.TestCase):
    def test_absolute_keeps_current_heading_by_default(self):
        robot, fake = _robot_at(100, 200, 30)
        self.assertTrue(robot.go_to_pose(400, 200))
        self.assertEqual(len(fake.calls), 1)
        target = fake.calls[0]
        self.assertEqual(target.position.x, 400)
        self.assertEqual(target.position.y, 200)
        self.assertAlmostEqual(target.rotation.angle_z.degrees, 30)

    def test_absolute_with_explicit_angle_wrapped(self):
        robot, fake = _robot_at(0, 0, 0)
        robot.go_to_pose(100, 0, angle_deg=190)
        self.assertAlmostEqual(fake.calls[0].rotation.angle_z.degrees, -170)

    def test_relative_delta(self):
        robot, fake = _robot_at(100, 200, 30)
        robot.go_relative(150, -50)
        target = fake.calls[0]
        self.assertEqual(target.position.x, 250)
        self.assertEqual(target.position.y, 150)

    def test_distance_cap_rejects_far_targets(self):
        robot, fake = _robot_at(0, 0, 0)
        with self.assertRaises(ValueError):
            robot.go_to_pose(GOTO_MAX_DISTANCE_MM + 100, 0)
        self.assertEqual(fake.calls, [])
        # Exactly at the cap is allowed.
        self.assertTrue(robot.go_to_pose(GOTO_MAX_DISTANCE_MM, 0))
        self.assertEqual(len(fake.calls), 1)

    def test_no_pose_yet_raises(self):
        robot, fake = _robot_at(0, 0, 0)
        robot._last_heartbeat_ts = 0.0  # never heard from the robot
        robot.probe_link = lambda: False  # no link to wake
        robot.poll_heartbeat = lambda: None  # ...and no packets arrive either
        with self.assertRaises(RuntimeError):
            robot.go_to_pose(100, 0)
        self.assertEqual(fake.calls, [])


class TestReturnToBaseHelpers(unittest.TestCase):
    def test_staging_pose_along_heading(self):
        self.assertEqual(dock_staging_pose({"x": 0, "y": 0, "angle_deg": 0}),
                         {"x": 180.0, "y": 0.0, "angle_deg": 0.0})
        north = dock_staging_pose({"x": 10, "y": 20, "angle_deg": 90})
        self.assertAlmostEqual(north["x"], 10)
        self.assertAlmostEqual(north["y"], 200)
        west = dock_staging_pose({"x": 0, "y": 0, "angle_deg": 180})
        self.assertAlmostEqual(west["x"], -180)
        self.assertAlmostEqual(west["y"], 0, places=6)

    def test_same_pose_origin(self):
        self.assertTrue(same_pose_origin({"origin_id": 1}, {"origin_id": 1}))
        self.assertFalse(same_pose_origin({"origin_id": 1}, {"origin_id": 2}))
        self.assertFalse(same_pose_origin({}, {"origin_id": 1}))
        self.assertFalse(same_pose_origin(None, {"origin_id": 1}))

    def _auto_kwargs(self, **over):
        base = dict(
            voltage=3.5, telemetry={},
            marked_pose={"x": 0, "y": 0, "angle_deg": 0, "origin_id": 1, "on_charger": True},
            current_pose={"x": 100, "y": 0, "origin_id": 1},
            streak=3, attempted=False,
        )
        base.update(over)
        return base

    def test_should_auto_return_happy_path(self):
        self.assertTrue(should_auto_return(**self._auto_kwargs()))

    def test_should_auto_return_guards(self):
        self.assertFalse(should_auto_return(**self._auto_kwargs(attempted=True)))
        self.assertFalse(should_auto_return(**self._auto_kwargs(streak=2)))
        self.assertFalse(should_auto_return(**self._auto_kwargs(voltage=3.7)))
        self.assertFalse(should_auto_return(**self._auto_kwargs(auto_enabled=False)))
        self.assertFalse(should_auto_return(
            **self._auto_kwargs(marked_pose={"x": 0, "y": 0, "origin_id": 1, "on_charger": False})))
        self.assertFalse(should_auto_return(
            **self._auto_kwargs(current_pose={"x": 100, "y": 0, "origin_id": 2})))
        self.assertFalse(should_auto_return(
            **self._auto_kwargs(current_pose={"x": 900, "y": 0, "origin_id": 1})))
        self.assertFalse(should_auto_return(
            **self._auto_kwargs(telemetry={"picked_up": True})))
        self.assertFalse(should_auto_return(
            **self._auto_kwargs(telemetry={"on_charger": True})))


class DockFakeClient:
    """Minimal pycozmo client surface for Robot.dock_reverse/telemetry."""

    def __init__(self, dock_after_bursts=3):
        import pycozmo.robot as robot_mod
        import pycozmo.util as util

        self._flags = robot_mod.RobotStatusFlag
        self.pose = util.Pose(0, 0, 0.0, angle_z=util.Angle(degrees=0), origin_id=1)
        self.pose_frame_id = 7
        self.head_angle = util.Angle(degrees=0)
        self.robot_orientation = None
        self.robot_status = 0
        self.drive_calls = []
        self._dock_after = dock_after_bursts

    def drive_wheels(self, lwheel_speed, rwheel_speed, duration=None, **_kw):
        self.drive_calls.append((lwheel_speed, rwheel_speed, duration))
        reverses = sum(1 for left, _r, _d in self.drive_calls if left < 0)
        if reverses >= self._dock_after:
            self.robot_status = int(self._flags.IS_ON_CHARGER)

    def go_to_pose(self, pose, relative_to_robot=False):
        raise AssertionError("dock_reverse must not call go_to_pose")


class TestDockReverse(unittest.TestCase):
    def _robot(self, dock_after):
        robot = Robot()
        fake = DockFakeClient(dock_after_bursts=dock_after)
        robot._client = fake
        robot._connected = True
        robot._heartbeat_count = 1
        robot._last_heartbeat_ts = time.time()
        return robot, fake

    def test_reverse_until_contacts(self):
        robot, fake = self._robot(dock_after=3)
        self.assertTrue(robot.dock_reverse(max_reverse_mm=280))
        reverses = [c for c in fake.drive_calls if c[0] < 0]
        self.assertEqual(len(reverses), 3)
        self.assertTrue(all(c[0] == -60.0 and c[1] == -60.0 for c in reverses))

    def test_reverse_budget_exhausted(self):
        robot, fake = self._robot(dock_after=999)
        self.assertFalse(robot.dock_reverse(max_reverse_mm=30))
        reverses = [c for c in fake.drive_calls if c[0] < 0]
        self.assertEqual(len(reverses), 3)  # 0/15/30mm starts, 45mm travelled


if __name__ == "__main__":
    unittest.main()
