import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import typography_probe as probe
import expanded
from kud_text import dialogue_records
from psb import BASE, string_packet


def source_script():
    header = bytearray(BASE)
    header[:4] = b'\x04\x18\x01\x00'
    header[12:16] = (7).to_bytes(4, 'big')
    data = bytes(header)
    for i in range(7):
        integer = b'\xf0\x00\x05\x01' + i.to_bytes(4, 'big')
        data += (b'\xf1\x00\x04' + i.to_bytes(4, 'big')
                 + string_packet('日本語'.encode('cp932'))
                 + string_packet('クド'.encode('cp932'))
                 + integer + b'\xf0\x00\x05\x01\0\0\0\0\x10\x11\x12')
    return data


class TypographyTests(unittest.TestCase):
    def test_opening_compiler_matches_selected_probe_profile(self):
        original = 'あ[enter]い[enter]う'
        translated = '[enter]'.join(probe.SAMPLE)
        raw, pages = expanded.compile_text(original, translated)
        self.assertEqual(raw, probe.encode_sample('ascii-space', 85))
        self.assertEqual(pages, [list(probe.SAMPLE)])

    def test_mixed_spaces_do_not_change_glyphs_or_jis_quotes(self):
        full = probe.encode_sample('fullwidth', 85)
        mixed = probe.encode_sample('ascii-space', 85)
        self.assertEqual(mixed, full.replace(b'\x81\x40', b' '))
        self.assertIn(b'\x81\x66', mixed)
        self.assertNotIn(b'\xee\xfb', mixed)

    def test_probe_preserves_ids_speakers_and_following_message(self):
        source = source_script()
        output, report = probe.prepare(source, hashlib.sha256(source).hexdigest())
        before = list(dialogue_records(source))
        after = list(dialogue_records(output))
        self.assertEqual([r['line_id'] for r in before], [r['line_id'] for r in after])
        self.assertEqual([r['speaker'] for r in before], [r['speaker'] for r in after])
        self.assertEqual(before[6]['source'], after[6]['source'])
        self.assertEqual(after[0]['source'], after[5]['source'])
        self.assertEqual(report['relocation']['strings_replaced'], 6)
        for row in after[:6]:
            self.assertEqual(row['source'].count('[enter]'), 2)
            self.assertNotIn('[cut]', row['source'])
            self.assertLessEqual(row['byte_budget'], 251)

    def test_wrong_source_rejected(self):
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            probe.prepare(source_script(), '0' * 64)


if __name__ == '__main__':
    unittest.main()
