import unittest
from binascii import crc_hqx
from unittest.mock import Mock, patch

from openpilot.cereal import log
from openpilot.selfdrive.navigation.ev4_tbt import TTL_NS, Turn, TurnReader, decode
from openpilot.selfdrive.navigation.navd import publish_vehicle_turn


def payload(icon=0x42, distance=800, scale=0, decimal=0, projected=False):
  data = bytearray(24)
  data[8] = icon
  if projected:
    data[9:11] = b'\xff\xff'
  data[12:14] = distance.to_bytes(2, 'little')
  data[14], data[15] = scale, decimal << 4
  data[:2] = (crc_hqx(data[2:] + b'\xa3\x02', 0) ^ 0x819D).to_bytes(2, 'little')
  return bytes(data)


def event(data, bus=0, address=0x2A3, valid=True):
  return log.Event.new_message(logMonoTime=100, valid=valid, can=[{'src': bus, 'address': address, 'dat': data}])


class TestEV4(unittest.TestCase):
  def test_source(self):
    self.assertEqual(decode(payload(0x41)), Turn("EV4 ccNC", "fork", "left", 800))
    self.assertEqual(decode(payload(0x41, projected=True)), Turn("EV4 CarPlay", "continue", "straight", 800))
    self.assertIsNone(decode(payload(0x95, projected=True)))
    self.assertIsNone(decode(payload(0x42, projected=True)))

  def test_scale(self):
    self.assertEqual(decode(payload(0x46, 2, 1, 7)), Turn("EV4 ccNC", "turn", "left", 2700))
    self.assertEqual(decode(payload(0x43)), Turn("EV4 ccNC", "turn", "right", 800))

  def test_corrupt_or_unsupported(self):
    bad = bytearray(payload())
    bad[12] ^= 1
    for data in (bad, payload() + bytes(8), payload()[:-1], payload(9), payload(0xff), payload(distance=65535),
                 payload(scale=2), payload(scale=1, decimal=10)):
      with self.subTest(data=data):
        self.assertIsNone(decode(data))

  def test_filter_and_expire(self):
    reader = TurnReader()
    reader.consume([event(payload(), bus=1), event(payload(), address=0x41), event(payload(), valid=False)])
    self.assertIsNone(reader.current(100))
    reader.consume([event(payload())])
    self.assertIsNotNone(reader.current(100))
    self.assertIsNone(reader.current(99))
    self.assertIsNone(reader.current(101 + TTL_NS))
    reader.feed(101, payload(0x09))
    self.assertIsNone(reader.current(101))

  def test_icon_ahead_of_distance(self):
    reader = TurnReader()
    reader.feed(1, payload(0x41, 5, projected=True))
    for t in (2, 3, 4):
      reader.feed(t, payload(0x93, 5, projected=True))
      self.assertIsNone(reader.current(t))
    reader.feed(5, payload(0x93, 38, projected=True))
    self.assertEqual(reader.current(5), Turn("EV4 CarPlay", "fork", "right", 38))

  @patch('openpilot.selfdrive.navigation.navd.messaging.drain_sock')
  @patch('openpilot.selfdrive.navigation.navd.time.monotonic_ns', return_value=101)
  def test_publisher(self, clock, drain):
    reader, pm = TurnReader(), Mock()
    for icon, valid in ((0x42, True), (0x09, False)):
      drain.return_value = [event(payload(icon))]
      publish_vehicle_turn(reader, Mock(), pm)
      service, msg = pm.send.call_args.args
      self.assertEqual(service, 'navInstruction')
      self.assertEqual(msg.valid, valid)
      if valid:
        self.assertEqual(msg.navInstruction.maneuverDistance, 800)
        self.assertEqual(msg.navInstruction.maneuverModifier, 'right')
        self.assertEqual(msg.navInstruction.timeRemaining, 0)

  def test_process_modes(self):
    from openpilot.system.manager.process_config import navigation, turn_instructions
    params = Mock()
    for started in (True, False):
      for stock, native in ((False, False), (False, True), (True, False), (True, True)):
        params.get_bool.side_effect = {'NavigationEnabled': stock, 'EV4Navigation': native}.__getitem__
        self.assertEqual(turn_instructions(started, params, Mock()), started and (stock or native))
        self.assertEqual(navigation(started, params, Mock()), started and stock)

  def test_native_mode_has_no_map_or_route_publisher(self):
    from openpilot.selfdrive.navigation import navd
    with patch.object(navd, 'Params') as params, patch.object(navd.messaging, 'PubMaster') as pm, \
         patch.object(navd.messaging, 'sub_sock') as sock, patch.object(navd, 'Ratekeeper') as loop, \
         patch.object(navd.messaging, 'drain_sock', return_value=[]):
      params.return_value.get_bool.side_effect = {'NavigationEnabled': False, 'EV4Navigation': True}.__getitem__
      loop.return_value.keep_time.side_effect = StopIteration
      with self.assertRaises(StopIteration):
        navd.main()
      pm.assert_called_once_with(['navInstruction'])
      sock.assert_called_once_with('can')
      self.assertFalse(pm.return_value.send.call_args.args[1].valid)

  def test_stock_priority(self):
    from openpilot.selfdrive.navigation import navd
    with patch.object(navd, 'Params') as params, patch.object(navd.messaging, 'PubMaster') as pm, \
         patch.object(navd.messaging, 'sub_sock') as sock, patch.object(navd.messaging, 'SubMaster'), \
         patch.object(navd, 'RouteEngine', side_effect=StopIteration):
      params.return_value.get_bool.return_value = True
      with self.assertRaises(StopIteration):
        navd.main()
      pm.assert_called_once_with(['navInstruction', 'navRoute'])
      sock.assert_not_called()
