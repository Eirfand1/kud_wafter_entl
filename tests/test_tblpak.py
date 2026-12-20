import struct
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from inspect_tblpak import parse_table, describe_header


class TableTests(unittest.TestCase):
    def test_header_hints_do_not_classify_arbitrary_data_as_images(self):
        self.assertEqual(describe_header(b'\x02\x01\x28\x04' + struct.pack('<HH', 480, 272)),
                         {'kind_hint': 'PT2 header match', 'candidate_width': 480, 'candidate_height': 272})
        self.assertEqual(describe_header(b'\x02\x01\x28\x04'), {'kind_hint': 'unknown'})
        self.assertEqual(describe_header(bytes(range(32))), {'kind_hint': 'unknown'})

    def test_unaligned_records_and_field_limits(self):
        records = [(0xabcdef1, 0, 1, 7), (0xfffffff, 15, 0xfffff, 0x1ffffff)]
        header = bytearray(32)
        struct.pack_into('<HHIH', header, 0, 0x150, 32, 2, 2048)
        header[16:20] = b'abcd'
        bits = ''.join(f'{id_:028b}{pkg:04b}{pos:020b}{size:025b}'
                       for id_, pkg, pos, size in records)
        bits += '0' * (-len(bits) % 8)
        table = bytes(header) + int(bits, 2).to_bytes(len(bits) // 8, 'big')
        package_id, rows = parse_table(table)
        self.assertEqual(package_id, b'abcd')
        for row, (id_, pkg, pos, size) in zip(rows, records):
            self.assertEqual(row, {'id': f'{id_:07x}', 'package': pkg,
                                   'offset': pos * 2048, 'size': size})
        with self.assertRaisesRegex(ValueError, 'length mismatch'):
            parse_table(table[:-1])

    def test_unsupported_header_rejected(self):
        with self.assertRaises(ValueError):
            parse_table(bytes(32))


if __name__ == '__main__':
    unittest.main()
