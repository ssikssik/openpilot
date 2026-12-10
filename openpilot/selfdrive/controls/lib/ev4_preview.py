"""Offline only. Classify ATC intent and one-lane opportunities, never actuators or model desires."""
from dataclasses import dataclass
from math import isfinite

from openpilot.selfdrive.navigation.ev4_tbt import Turn

MAX_SAMPLE_GAP_MS = 200
MIN_SPEED_MS = 20 * 0.44704  # stock DesireHelper, 20 mph


@dataclass(frozen=True, slots=True)
class Observation:
  # A producer must explicitly supply fresh evidence for the requested side.
  timestamp_ms: int
  side: str
  speed_ms: float
  freeway: bool
  lane_needed: bool
  dashed_white: bool
  edge_clear: bool
  blindspot_clear: bool
  rear_clear: bool
  front_tracks: tuple[tuple[float, float], ...] | None  # meters, relative m/s. None = unavailable
  lateral_active: bool
  driver_override: bool


@dataclass(frozen=True, slots=True)
class Preview:
  intent: str
  reason: str
  lane_candidate: str | None = None


def front_clear(tracks):
  return tracks is not None and all(isfinite(d) and isfinite(v) and d >= 5 and d + 3 * v >= 5 for d, v in tracks)


class PreviewPlanner:
  def __init__(self, *, right_m=0, left_m=0, delay_ms=1000):
    if not all(type(d) is int and 0 <= d <= 2000 for d in (left_m, right_m)):
      raise ValueError("invalid preparation distance")
    if delay_ms not in (500, 1000, 2000, 3000):
      raise ValueError("invalid confirmation delay")
    self.limit = {"left": left_m, "right": right_m}
    self.delay = delay_ms
    self.since: int | None = None
    self.last = -1
    self.key: tuple[str, str, str] | None = None
    self.consumed = False

  def update(self, now_ms: int, turn: Turn | None, obs: Observation | None) -> Preview:
    # Pass TurnReader.current() each tick. A short dropout cancels the timer but
    # must not re-arm a candidate already emitted for the same maneuver.
    if now_ms < 0 or now_ms <= self.last:
      self.since = None
      return Preview("none", "clock")
    if now_ms - self.last > MAX_SAMPLE_GAP_MS:
      self.since = None
    self.last = now_ms
    if turn is None or turn.meters <= 0:
      self.since = None
      return Preview("none", "no guidance")
    key = (turn.source, turn.kind, turn.direction)
    if key != self.key:
      self.key, self.since, self.consumed = key, None, False
    intent = f"{turn.kind} {turn.direction}"
    if turn.kind != 'fork' or turn.direction not in self.limit:
      return Preview(intent, "guidance only")
    if self.consumed:
      return Preview(intent, "already reported")

    reason = None
    if obs is None or obs.side != turn.direction or not 0 <= now_ms - obs.timestamp_ms <= MAX_SAMPLE_GAP_MS:
      reason = "missing or stale side data"
    elif obs.freeway is not True or not 0 < turn.meters <= self.limit[turn.direction]:
      reason = "outside freeway window"
    elif obs.lateral_active is not True or obs.driver_override is not False or not isfinite(obs.speed_ms) or obs.speed_ms < MIN_SPEED_MS:
      reason = "driver or speed"
    elif obs.lane_needed is not True or obs.dashed_white is not True or obs.edge_clear is not True:
      reason = "lane or boundary"
    elif obs.blindspot_clear is not True or obs.rear_clear is not True or not front_clear(obs.front_tracks):
      reason = "traffic"
    if reason:
      self.since = None
      return Preview(intent, reason)
    if self.since is None:
      self.since = now_ms
    if now_ms - self.since < self.delay:
      return Preview(intent, "confirming")
    self.consumed = True
    return Preview(intent, "candidate", turn.direction)
