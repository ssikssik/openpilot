import math


def accepted_navigation_batch(cp, address, key):
  """Keep accepted payloads paired with their own receipts, including CAN bursts."""
  state = cp.message_states.get(address)
  values = cp.vl_all.get(address, {})
  count = len(values.get(key, ()))
  if state is None or not count or count > len(state.timestamps) or any(len(v) != count for v in values.values()):
    return
  for i, timestamp in enumerate(list(state.timestamps)[-count:]):
    if timestamp > 0 and 0 <= cp._last_update_nanos - timestamp <= 2_000_000_000:
      yield timestamp, {k: samples[i] for k, samples in values.items()}


class GentleRightFork:
  """EV9 display hint. Correlate a single selected-route horizon burst before tracking its position."""
  def __init__(self):
    self.segments = {}
    self.curves = {}
    self.stubs = {}
    self.clear()

  def clear(self):
    self.segments.clear()
    self.curves.clear()
    self.stubs.clear()
    self.target = None
    self.distance = 0.0

  def observe(self, address, values, timestamp, odometer):
    # Offsets in these three messages refer to the same short horizon burst.
    cutoff = timestamp - 2_000_000_000
    for cache in (self.segments, self.curves, self.stubs):
      for offset in [o for o, sample in cache.items() if sample[0] < cutoff]:
        del cache[offset]
    if address == 0x4B9:
      offset = int(values['BYTE_1']) | ((int(values['BYTE_2']) & 31) << 8)
      self.segments[offset] = (timestamp, int(values['BYTE_5']))
    elif address == 0x4BA:
      if int(values['PROSHORT_PROFILE_TYPE']) != 1:
        return
      offset = int(values['PROSHORT_OFFSET'])
      self.curves[offset] = (timestamp, int(values['PROSHORT_VALUE_0']))
    else:
      offset = int(values['STUB_OFFSET'])
      angle = float(values['STUB_TURN_ANGLE'])
      if not (0 < offset <= 2000 and 20 <= angle < 45):
        # A revised straight/left stub at the same junction supersedes a fork.
        for old in [o for o in self.stubs if abs(o - offset) <= 10]:
          del self.stubs[old]
        if self.target is not None and abs(self.target - odometer - offset) <= 10:
          self.target = None
        return
      self.stubs[offset] = (timestamp, int(values['STUB_LANE_FOW']), odometer + offset)

    for offset, (_, lane_fow, target) in self.stubs.items():
      if not any(abs(o - offset) <= 10 and sample[1] == lane_fow for o, sample in self.segments.items()):
        continue
      # Two distinct consecutive map samples on the outgoing road must bend right.
      # Repeated transmissions at the same offset count only once.
      curvature = [self.curves[o][1] for o in sorted(self.curves) if offset < o <= offset + 80]
      if any(raw >= 511 or raw == 0 for raw in curvature):
        if self.target is not None and abs(self.target - target) <= 10:
          self.target = None
      elif len(curvature) >= 2:
        if self.target is None or target < self.target - 10:
          self.target = target

  def advance(self, odometer):
    if self.target is not None and self.target <= odometer:
      self.target = None
    remaining = self.target - odometer if self.target is not None else 0
    self.distance = remaining if 0 < remaining <= 120 else 0.0


class NaviTurn:
  """Selected-route ADASIS turns, never the unguided most-probable path (MPP).

  The 8-byte payload is also carried at bytes 8..15 on the wrapped protocol.
  These are route hints for existing ATC, not steering angles or a full route.
  """
  def __init__(self, wrapped=False, *, gentle_right_fork=False):
    self.fork = GentleRightFork() if gentle_right_fork else None
    self.segment, self.stub, self.position = (0x099, 0x09A, 0x363) if wrapped else (0x4B9, 0x4BF, 0x4B4)
    self.seen = {self.segment: 0, self.stub: 0}
    self.path = None
    self.route_time = self.reset_time = 0
    self.points = []
    self.last_time = self.last_distance = None
    self.explicit_tbt_seen = False

  def update(self, cp, distance, *, hda_fresh, link_class, tbt_present=False):
    now = cp._last_update_nanos
    # A disappearing explicit instruction stream is a fault/cancel boundary,
    # not permission to replace it with less specific horizon geometry.
    self.explicit_tbt_seen |= tbt_present
    tbt_present = self.explicit_tbt_seen
    if self.fork is not None:
      self.fork.distance = 0.0
    if not math.isfinite(distance):
      if self.fork is not None:
        self.fork.clear()
      self.path, self.points = None, []
      return None
    if ((self.last_time is not None and now < self.last_time) or
        (self.last_distance is not None and distance < self.last_distance - 0.5)):
      self.path, self.points = None, []
      self.reset_time = now
      self.seen = {self.segment: now, self.stub: now}
      self.last_distance = distance
      if self.fork is not None:
        self.fork.clear()
    self.last_time = now
    # Filtered vEgo can be slightly negative at a standstill. Do not mistake
    # sub-metre odometer jitter for a reset, or move targets back with that jitter.
    self.last_distance = max(distance, self.last_distance if self.last_distance is not None else distance)
    distance = self.last_distance

    # POSITION provides stream liveness; its undocumented path bits are not
    # interchangeable with SEGMENT's path (recorded values alternate 8/40).
    position_state = cp.message_states.get(self.position)
    position_time = position_state.timestamps[-1] if position_state is not None and position_state.timestamps else 0
    position = cp.vl.get(self.position, {})
    live = (hda_fresh and position_time > 0 and 0 <= now - position_time <= 1_000_000_000 and
            int(position.get('POS_OFFSET', 8191)) != 8191 and
            int(position.get('POS_RANGE_AVG_SPEED', 511)) < 510)
    if not live or tbt_present:
      self.points = []

    fork_live = self.fork is not None and live and not tbt_present and link_class in (0, 5)
    if self.fork is not None and not fork_live:
      self.fork.clear()

    packets = []
    inputs = [(self.segment, 'BYTE_1'), (self.stub, 'STUB_OFFSET')]
    if fork_live:
      inputs.append((0x4BA, 'PROSHORT_OFFSET'))
    for address, key in inputs:
      state, values = cp.message_states.get(address), cp.vl_all.get(address, {})
      count = len(values.get(key, ()))
      if count and (state is None or count > len(state.timestamps) or any(len(v) != count for v in values.values())):
        if self.fork is not None:
          self.fork.clear()
          fork_live = False
        if address == 0x4BA:
          continue
        # A lost reset in an unalignable burst must not leave old turns armed.
        self.path, self.points = None, []
        self.reset_time = now
        self.seen = {self.segment: now, self.stub: now}
        return None
      for timestamp, values in accepted_navigation_batch(cp, address, key):
        if timestamp > self.seen.get(address, 0):
          packets.append((timestamp, address, values))
    # Recalculations cannot disappear behind a later SEGMENT in the same update.
    # Process SEGMENT first at equal receipts; discard stubs at the reset receipt.
    if len(packets) > 1:
      packets.sort(key=lambda item: (item[0], item[1] != self.segment))
    for timestamp, address, values in packets:
      self.seen[address] = max(self.seen.get(address, 0), timestamp)
      if address == self.segment:
        data = bytes(int(values[f'BYTE_{i + 1}']) for i in range(8))
        if data == b'\xff' * 8:
          continue  # Padding neither cancels nor renews the selected route.
        raw = int.from_bytes(data, 'little')
        route, path = (raw >> 22) & 3, (raw >> 13) & 63
        if raw & 8191 == 8191:
          route = 3
        changed = route != 1 or path in (0, 63) or path != self.path
        if self.fork is not None and (changed or timestamp - self.route_time > 600_000_000_000):
          self.fork.clear()
        if changed:
          self.points = []
          self.reset_time = timestamp
        self.path = path if route == 1 and path not in (0, 63) else None
        self.route_time = timestamp
        if fork_live and self.path is not None:
          self.fork.observe(address, values, timestamp, distance)
      elif address == 0x4BA:
        if fork_live and timestamp > self.reset_time and int(values['PROSHORT_PATH_INDEX']) == self.path:
          self.fork.observe(address, values, timestamp, distance)
      elif live and not tbt_present and timestamp > self.reset_time and self.path is not None:
        if (int(values['STUB_BRANCH_TYPE']) != 0xA9 or int(values['STUB_SUB_PATH_FLAGS']) != 0 or
            int(values['STUB_PATH_INDEX']) != self.path):
          continue
        if not int(values['STUB_ROAD_ATTR']) & 8:
          if self.fork is not None:
            self.fork.clear()
          self.points, self.path = [], None
          self.reset_time = timestamp
          continue
        if fork_live:
          self.fork.observe(address, values, timestamp, distance)
        offset, angle = float(values['STUB_OFFSET']), float(values['STUB_TURN_ANGLE'])
        # Only clear city left/right turns. Small bends/forks, U-turns and
        # roundabouts need explicit TBT; do not invent their maneuver type.
        if not (0 < offset <= 2000 and 45 <= abs(angle) <= 135):
          continue
        target = distance + offset
        side = 1 if angle < 0 else 2
        # Repeated horizon frames must not move the turn with the car. A nearby
        # contradictory direction invalidates this point rather than picking one.
        near = next((p for p in self.points if abs(p['target'] - target) < 15), None)
        if near is not None:
          if near['side'] != side:
            near['side'] = 0
          continue
        point = {'target': target, 'side': side, 'angle': angle, 'created': timestamp, 'passed': None}
        for other in self.points:
          # Two sharp nearby turns may describe a U-turn/compound junction.
          # Do not reduce that geometry to two independent city-turn commands.
          if abs(other['target'] - target) < 60 and abs(other['angle'] + angle) > 135:
            other['side'] = point['side'] = 0
        self.points.append(point)
        self.points.sort(key=lambda p: p['target'])
        del self.points[32:]

    if self.path is None or not 0 <= now - self.route_time <= 600_000_000_000:
      if self.fork is not None:
        self.fork.clear()
      self.path, self.points = None, []
    if fork_live:
      self.fork.advance(distance)
    if not live or tbt_present:
      return None
    remaining = []
    for point in self.points:
      offset = point['target'] - distance
      if offset <= 0 and point['passed'] is None:
        point['passed'] = now
      if offset > -35 and (point['passed'] is None or now - point['passed'] < 8_000_000_000):
        remaining.append(point)
    self.points = remaining
    # Only the observed ordinary-road classes; exclude motorway/IC/JC,
    # roundabout and unknown classes from geometry-derived city turns.
    if link_class not in (0, 5) or not self.points or self.points[0]['side'] == 0:
      return None
    point = self.points[0]
    # Neighboring horizon points arrive in separate bursts (~0.5 s apart).
    # Allow the next point to disambiguate compound turns before publishing.
    if now - point['created'] < 1_000_000_000:
      return None
    return point['side'], point['target'] - distance
