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

from companion.robot import GOTO_MAX_DISTANCE_MM, Robot, wrap_degrees  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
