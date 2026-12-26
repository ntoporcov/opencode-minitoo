import struct
import unittest

import zstandard
from display import choose_device, draw, encode


class DashboardTests(unittest.TestCase):
    def test_device_selection(self):
        address = 'AA:BB:CC:DD:EE:FF'
        self.assertEqual(choose_device(None, [address]), address)
        self.assertEqual(choose_device('aa-bb-cc-dd-ee-ff', []), address)
        for found in ([], [address, '11:22:33:44:55:66']):
            with self.assertRaises(RuntimeError):
                choose_device(None, found)

    def test_animation_round_trip(self):
        state = dict(running=1, waiting=0, rows=[dict(title='Long title ' * 6, status='RUN')])
        frames = [draw(state, i) for i in range(8)]
        stream = encode(frames)
        packets = []
        while stream:
            size = int.from_bytes(stream[:2], 'little')
            frame, stream = stream[2:2+size], stream[2+size:]
            self.assertEqual(frame[3], 0x8b)
            self.assertEqual(sum(frame[1:-3]) & 65535, int.from_bytes(frame[-3:-1], 'little'))
            packets.append(frame[4:-3])
        payload = b''.join(chunk[7:] for chunk in packets[1:])
        self.assertEqual(packets[0], struct.pack('<BI', 0, len(payload)))
        self.assertEqual(payload[:10], struct.pack('>BBHBBI', 0x25, 8, 180, 8, 10, len(payload)-10))
        rgb = zstandard.ZstdDecompressor().decompress(payload[10:])
        self.assertEqual(len(rgb), 8*160*128*3)
        self.assertEqual(rgb, b''.join(im.tobytes() for im in frames))
