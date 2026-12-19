import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('kud_text', Path(__file__).parents[1] / 'tools/kud_text.py')
kud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kud)


def string(text):
    raw = text.encode('cp932')
    return b'\xf0' + (len(raw) + 4).to_bytes(2, 'big') + b'\x02' + len(raw).to_bytes(2, 'big') + raw + b'\0'


def message(text='心臓がドキドキいっていた。', speaker='クド'):
    integer = b'\xf0\x00\x05\x01'
    return (b'\xf1\x00\x04\x00\x00\x00\x07' + string(text) + string(speaker)
            + integer + (7).to_bytes(4, 'big') + integer + (1).to_bytes(4, 'big')
            + b'\x10\x11\x12')


class Tests(unittest.TestCase):
    def test_decode_and_pair(self):
        rows = list(kud.dialogue_records(message()))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['line_id'], 7)
        self.assertEqual(rows[0]['speaker'], 'クド')
        self.assertEqual(rows[0]['source'], '心臓がドキドキいっていた。')

    def test_empty_speaker(self):
        self.assertEqual(list(kud.dialogue_records(message(speaker='')))[0]['speaker'], '')

    def test_truncated(self):
        data = message()
        for i in range(len(data)):
            self.assertEqual(list(kud.dialogue_records(data[:i])), [])

    def test_invalid_string(self):
        self.assertIsNone(kud.string_at(b'\xf0\x00\x05\x02\x00\x01\x81\0', 0))
        self.assertIsNone(kud.string_at(string('クド')[:-1] + b'x', 0))

    def test_fixed_size(self):
        data = string('クド')
        self.assertEqual(kud.replacement_bytes(data, 0, 'クド', 'Kud'), b'Kud ')
        self.assertEqual(len(kud.replacement_bytes(data, 0, 'クド', 'Kud')), 4)

    def test_fullwidth_encoding(self):
        self.assertEqual(kud.encode_trial_text('Hi! 2', 'fullwidth').decode('cp932'), 'Ｈｉ！　２')

    def test_quotes_use_standard_jis_not_vendor_extension(self):
        apostrophe = kud.encode_trial_text("we're", 'fullwidth')
        self.assertIn(b'\x81\x66', apostrophe)
        self.assertNotIn(b'\xee\xfb', apostrophe)
        self.assertEqual(apostrophe.decode('cp932'), 'ｗｅ’ｒｅ')
        quotes = kud.encode_trial_text('"Hi"', 'fullwidth')
        self.assertEqual(quotes.decode('cp932'), '”Ｈｉ”')
        self.assertNotIn(b'\xee\xfc', quotes)

    def test_fullwidth_padding(self):
        data = string('あいうえ')
        payload = kud.replacement_bytes(data, 0, 'あいうえ', 'Hi', 'fullwidth')
        self.assertEqual(payload.decode('cp932'), 'Ｈｉ　　')
        self.assertEqual(len(payload), 8)
        self.assertTrue(all(0x81 <= payload[i] <= 0xfc for i in range(0, len(payload), 2)))

    def test_fullwidth_rejects_overflow_and_odd_slots(self):
        with self.assertRaises(ValueError):
            kud.replacement_bytes(string('クド'), 0, 'クド', 'Kud', 'fullwidth')
        with self.assertRaises(ValueError):
            kud.replacement_bytes(string('abc'), 0, 'abc', 'A', 'fullwidth')
        with self.assertRaises(ValueError):
            kud.encode_trial_text('Hi', 'unknown')

    def test_native_scale_probe_keeps_tag_bytes_and_slot_size(self):
        source = 'あ' * 39
        payload = kud.replacement_bytes(string(source), 0, source,
                                        'The silence grows awkward.', 'fullwidth', 85)
        self.assertEqual(len(payload), 78)
        self.assertTrue(payload.startswith(b'[scale=85,85]'))
        self.assertIn(b'[/scale]', payload)
        self.assertEqual(payload.decode('cp932').rstrip(' \u3000'),
                         '[scale=85,85]Ｔｈｅ　ｓｉｌｅｎｃｅ　ｇｒｏｗｓ　ａｗｋｗａｒｄ．[/scale]')

    def test_unsupported_tagged_source_is_not_silently_replaced(self):
        for source in ['あ[cut]い', '[center]あ[/center]', 'あ\rい']:
            with self.assertRaises(ValueError):
                kud.replacement_bytes(string(source), 0, source, 'Hi', 'fullwidth')

    def test_scale_probe_overflow_and_invalid_scale(self):
        with self.assertRaises(ValueError):
            kud.replacement_bytes(string('クド'), 0, 'クド', 'Hi', 'fullwidth', 85)
        with self.assertRaises(ValueError):
            kud.replacement_bytes(string('クド'), 0, 'クド', 'Hi', 'fullwidth', 90)

    def test_reject_unsafe_edits(self):
        for original, translation in [('別', 'Kud'), ('クド', 'Kudryavka'),
                                      ('クド', 'K\0d'), ('クド', 'K\nd'), ('クド', 'クド')]:
            with self.assertRaises(ValueError):
                kud.replacement_bytes(string('クド'), 0, original, translation)

    def test_edit_validation(self):
        data = message()
        class FakeIso:
            def find(self, path):
                return {'offset': 0, 'size': len(data)}
            def read(self, offset, size):
                return data
        row = list(kud.dialogue_records(data))[0]
        row['translation'] = 'My heart was pounding.'
        row['speaker_translation'] = 'Kud'
        document = {'format': 1, 'path': kud.SCRIPT_DIR + '/test.psb',
                    'source_sha256': hashlib.sha256(data).hexdigest(), 'records': [row]}
        self.assertEqual(len(kud.prepare_changes(FakeIso(), [document])), 2)
        with self.assertRaises(ValueError):
            kud.prepare_changes(FakeIso(), [document, document])
        document['source_sha256'] = 'wrong'
        with self.assertRaises(ValueError):
            kud.prepare_changes(FakeIso(), [document])

    def test_byte_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / 'src', Path(folder) / 'dst'
            src.write_bytes(b'0123456789')
            dst.write_bytes(b'012ABC6789')
            kud.verify_changes(src, dst, [(3, b'ABC')])
            dst.write_bytes(b'X12ABC6789')
            with self.assertRaises(ValueError):
                kud.verify_changes(src, dst, [(3, b'ABC')])


if __name__ == '__main__':
    unittest.main()
