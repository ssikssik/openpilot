"""Read-only EV4 ccNC turn instructions. No path synthesis or control output."""
from binascii import crc_hqx
from dataclasses import dataclass

TTL_NS = 2_000_000_000
SOURCES = ("EV4 ccNC", "EV4 CarPlay")


@dataclass(frozen=True, slots=True)
class Turn:
  source: str
  kind: str
  direction: str
  meters: int

  def write(self, instruction):
    instruction.maneuverPrimaryText = self.source
    instruction.maneuverType = self.kind
    instruction.maneuverModifier = self.direction
    instruction.maneuverDistance = self.meters


def decode(data: bytes) -> Turn | None:
  # The camera can also use 0x2A3 with a different DLC. Never change its DBC.
  if len(data) != 24 or any(data[3:8]) or any(data[22:]):
    return None
  if crc_hqx(data[2:] + b'\xa3\x02', 0) ^ 0x819D != int.from_bytes(data[:2], 'little'):
    return None
  icon = data[8]
  projected = data[9:11] == b'\xff\xff'
  meters = int.from_bytes(data[12:14], 'little')
  scale, decimal = data[14] & 15, data[15] >> 4
  if meters == 65535 or scale > 1 or (scale == 1 and decimal > 9):
    return None
  if scale:
    meters = meters * 1000 + decimal * 100

  # Do not guess a side for projected 0x95, or a road class for 0x47/0x51.
  if icon == 0x41:
    kind, direction = ('continue', 'straight') if projected else ('fork', 'left')
  elif icon in (0x93, 0xA1, 0xA4, 0x11) or (not projected and icon in (0x42, 0x95)):
    kind, direction = 'fork', 'right'
  elif icon in (0x43, 0x46, 0x63):
    kind, direction = 'turn', 'left' if icon == 0x46 else 'right'
  else:
    return None
  return Turn(SOURCES[projected], kind, direction, meters)


class TurnReader:
  def __init__(self):
    self.timestamp = 0
    self.previous: tuple[int, int] | None = None
    self.pending = False
    self.turn: Turn | None = None

  def feed(self, timestamp: int, data: bytes):
    if timestamp <= 0 or timestamp < self.timestamp:
      self.turn = None
      return
    turn = decode(data)
    if timestamp - self.timestamp > TTL_NS:
      self.previous = None
      self.pending = False
    self.timestamp = timestamp
    self.turn = turn
    if turn is None:
      return
    # The head unit can switch the icon before replacing the previous final distance.
    key = (data[8], turn.meters) if turn.source == SOURCES[1] and turn.meters <= 100 else None
    if key != self.previous:
      self.pending = key is not None and self.previous is not None and key[1] == self.previous[1]
    self.previous = key
    if self.pending:
      self.turn = None

  def current(self, now: int) -> Turn | None:
    return self.turn if 0 <= now - self.timestamp <= TTL_NS else None

  def consume(self, events):
    for event in events:
      if not event.valid:
        self.turn = None
        continue
      for frame in event.can:
        if frame.address == 0x2A3 and frame.src == 0:
          self.feed(event.logMonoTime, frame.dat)
