import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import spacing_preview as spacing


def sample():
    data = bytearray(spacing.SIZE)
    offset = 0
    for line, text in enumerate(spacing.SAMPLE):
        x = 0
        words = text.split()
        for n, word in enumerate(words):
            for index, char in enumerate(word):
                code = int.from_bytes(spacing.encode_trial_text(char, 'fullwidth'), 'big')
                step = 22 if index == len(word) - 1 and n + 1 < len(words) else 15
                struct.pack_into('<5i', data, offset + 4, x, 23 * line, 15, 15, 3)
                struct.pack_into('<HH', data, offset + 36, code, step)
                x += step
                offset += 48
    return data


class SpacingTests(unittest.TestCase):
    def test_only_x_changes(self):
        data = sample()
        result, rows = spacing.preview(data)
        for i, (_, _, _, x) in enumerate(rows):
            struct.pack_into('<i', data, 48 * i + 4, x)
        self.assertEqual(result, data)
        for char, step in [('i', 6), ('W', 17), ('m', 16)]:
            xs = [x for _, c, _, x in rows if c == char]
            self.assertEqual(xs, [xs[0] + step * i for i in range(4)])
        with self.assertRaises(ValueError):
            spacing.preview(result)

    def test_reject_other_layouts(self):
        for offset in (4, 12, 36, 16 * 48 + 38, 38 * 48 + 36):
            data = sample()
            data[offset] ^= 1
            with self.assertRaises(ValueError):
                spacing.preview(data)
        with self.assertRaises(ValueError):
            spacing.preview(sample()[:-1])
