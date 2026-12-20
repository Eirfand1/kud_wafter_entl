import struct
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from pt2_image import decode, decompress, png_bytes, unswizzle


def literal_stream(raw):
    result = len(raw).to_bytes(3, 'little') + b'\x43'
    for start in range(0, len(raw), 16):
        chunk = raw[start:start + 16]
        result += ((1 << len(chunk)) - 1).to_bytes(2, 'little') + chunk
    return result


def sample(colors=256):
    offset = 40 + colors * 4
    header = bytearray(40)
    struct.pack_into('<HHHH', header, 0, 0x102, offset, 2, 2)
    header[8:12] = bytes((1, 1, 1 if colors == 256 else 11, 0))
    palette = b''.join(bytes((i, 0, 0, 255)) for i in range(colors))
    payload = literal_stream(bytes((0, 1, 2, 3)) if colors == 256 else b'\x10\x32')
    return bytes(header) + palette + struct.pack('<IIIHH', 16, offset + 16, len(payload), 2, 2) + payload


class Pt2Tests(unittest.TestCase):
    def test_unused_flag_word_only_after_full_token_group(self):
        raw = bytes(range(16))
        for tail in (b'\0\0', b'\xff\xff'):
            self.assertEqual(decompress(literal_stream(raw) + tail, 16), raw)
            with self.assertRaises(ValueError):
                decompress(literal_stream(raw[:-1]) + tail, 15)
        with self.assertRaises(ValueError):
            decompress(literal_stream(raw) + b'\xff\0', 16)

    def test_pixel_mode_selects_swizzled_layout(self):
        header = bytearray(sample()[:40])
        struct.pack_into('<HH', header, 4, 32, 8)
        header[10] = 2
        palette = b''.join(bytes((i, i, i, 255)) for i in range(256))
        indices = bytes(range(128)) + b'\xff' * 128
        stream = literal_stream(indices)
        data = bytes(header) + palette + struct.pack('<IIIHH', 16, 1080, len(stream), 32, 8) + stream
        w, h, rgba = decode(data)
        self.assertEqual((w, h), (32, 8))
        self.assertEqual(rgba[0:16 * 4:4], bytes(range(16)))
        self.assertEqual(rgba[16 * 4:32 * 4:4], b'\xff' * 16)
        self.assertNotEqual(decode(data, False)[2], rgba)

    def test_version_101_palette_offset(self):
        data = bytearray(sample())
        data[:4] = struct.pack('<HH', 0x101, 1048)
        del data[24:40]
        struct.pack_into('<I', data, 1052, 1064)
        self.assertEqual(decode(bytes(data)), decode(sample()))

    def test_observed_padded_grid_is_cropped_to_canvas(self):
        header = bytearray(sample()[:40])
        struct.pack_into('<HH', header, 4, 480, 360)
        header[8:10] = b'\x01\x02'
        palette = b''.join(bytes((i, 0, 0, 255)) for i in range(256))
        top = literal_stream(b'\x01' * (512 * 256))
        bottom = literal_stream(b'\x02' * (512 * 128))
        start = 1064 + 32
        descriptors = (struct.pack('<IIIHH', 16, start, len(top), 512, 256)
                       + struct.pack('<IIIHH', 16, start + len(top), len(bottom), 512, 128))
        w, h, rgba = decode(bytes(header) + palette + descriptors + top + bottom)
        self.assertEqual((w, h, len(rgba)), (480, 360, 480 * 360 * 4))
        self.assertEqual(rgba[(255 * 480) * 4:(255 * 480) * 4 + 4], b'\x01\0\0\xff')
        self.assertEqual(rgba[-4:], b'\x02\0\0\xff')

    def test_literals(self):
        self.assertEqual(decompress(literal_stream(b'abcd'), 4), b'abcd')

    def test_overlapping_reference_and_extended_length(self):
        stream = b'\x0c\0\0\x43\x01\0a\x0f\0\x01'
        self.assertEqual(decompress(stream, 12), b'a' * 12)

    def test_extended_distance(self):
        self.assertEqual(decompress(b'\x04\0\0\x43\x01\0a\0\0\x01\0', 4), b'aaaa')

    def test_bad_streams_rejected(self):
        for stream in (literal_stream(b'abcd')[:-1], literal_stream(b'abcd') + b'\0',
                       b'\x04\0\0\x43\0\0\x08\0',
                       b'\x04\0\0\x43\x01\0a\x0f\0\xff'):
            with self.assertRaises(ValueError):
                decompress(stream, 4)

    def test_palette_and_nibble_order(self):
        expected = b''.join(bytes((i, 0, 0, 255)) for i in range(4))
        for colors in (16, 256):
            self.assertEqual(decode(sample(colors)), (2, 2, expected))

    def test_truncated_image_and_bad_offset_rejected(self):
        data = sample()
        with self.assertRaises(ValueError):
            decode(data[:-1])
        broken = bytearray(data)
        struct.pack_into('<I', broken, 1068, 1)
        with self.assertRaises(ValueError):
            decode(bytes(broken))

    def test_tile_conversion(self):
        data = bytes(range(128)) + b'\xff' * 128
        result = unswizzle(data, 32, 8)
        self.assertEqual(result[:32], bytes(range(16)) + b'\xff' * 16)
        self.assertEqual(result[32:64], bytes(range(16, 32)) + b'\xff' * 16)

    def test_png_dimensions_and_signature(self):
        data = png_bytes(2, 1, b'\xff' * 8)
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack_from('>II', data, 16), (2, 1))


if __name__ == '__main__':
    unittest.main()
