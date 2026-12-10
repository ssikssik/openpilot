import unittest
from dataclasses import replace

from openpilot.selfdrive.controls.lib.ev4_preview import Observation, PreviewPlanner
from openpilot.selfdrive.navigation.ev4_tbt import Turn

FORK = Turn("EV4 ccNC", "fork", "right", 1000)
CLEAR = Observation(timestamp_ms=0, side="right", speed_ms=22., freeway=True, lane_needed=True, dashed_white=True,
                    edge_clear=True, blindspot_clear=True, rear_clear=True, front_tracks=((30., -2.),), lateral_active=True, driver_override=False)


class TestPreview(unittest.TestCase):
  def setUp(self):
    self.planner = PreviewPlanner(right_m=1000, delay_ms=500)

  def tick(self, now, turn=FORK, **changes):
    return self.planner.update(now, turn, replace(CLEAR, timestamp_ms=now, **changes))

  def test_right_distance_and_single_candidate(self):
    for t in range(0, 1000, 100):
      self.assertIsNone(self.tick(t, replace(FORK, meters=1001)).lane_candidate)
    hits = [t for t in range(1000, 3000, 100) if self.tick(t).lane_candidate == "right"]
    self.assertEqual(hits, [1500])
    self.tick(3000, None)
    self.assertEqual(self.tick(3100).reason, "already reported")

  def test_interlocks_restart_timer(self):
    for change in ({"freeway": False}, {"lane_needed": False}, {"blindspot_clear": False}, {"dashed_white": False},
                   {"edge_clear": False}, {"rear_clear": False}, {"lateral_active": False}, {"driver_override": True},
                   {"side": 'left'}, {"speed_ms": 8.}, {"speed_ms": float('nan')}, {"front_tracks": None},
                   {"front_tracks": ((40., 0.), (16.9, -4.))}, {"front_tracks": ((float('nan'), 0.),)}):
      with self.subTest(change=change):
        self.planner = PreviewPlanner(right_m=1000, delay_ms=500)
        for t in range(0, 500, 100):
          self.tick(t)
        self.assertIsNone(self.tick(500, **change).lane_candidate)
        self.assertEqual([t for t in range(600, 1200, 100) if self.tick(t).lane_candidate], [1100])

  def test_disabled_and_direction(self):
    self.planner = PreviewPlanner()
    self.assertEqual(self.tick(0).reason, 'outside freeway window')
    self.planner = PreviewPlanner(left_m=1000, delay_ms=500)
    left = replace(FORK, direction="left")
    self.assertEqual(self.tick(0, left).reason, 'missing or stale side data')
    hits = [self.tick(t, left, side='left').lane_candidate for t in range(100, 700, 100)]
    self.assertEqual(hits, [None] * 5 + ["left"])

  def test_missing_inputs(self):
    self.assertEqual(self.planner.update(0, FORK, None).reason, "missing or stale side data")
    self.assertEqual(self.planner.update(300, FORK, CLEAR).reason, "missing or stale side data")
    self.assertEqual(self.tick(299).reason, "clock")
    self.assertEqual(self.tick(400, None).reason, "no guidance")
    self.assertEqual(self.tick(500, replace(FORK, kind="turn")).reason, "guidance only")

  def test_gap(self):
    for t in (0, 100, 200, 300, 400, 700):
      self.assertIsNone(self.tick(t).lane_candidate)

  def test_settings(self):
    for options in ({"right_m": -1}, {"left_m": 2001}, {"delay_ms": 0}):
      with self.assertRaises(ValueError):
        PreviewPlanner(**options)
