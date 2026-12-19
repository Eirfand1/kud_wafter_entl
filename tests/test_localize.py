from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import localize
from kud_text import Iso, dialogue_records, prepare_changes, write_patched_iso


def string_record(text):
    data = text.encode('cp932')
    return b'\xf0' + (len(data) + 4).to_bytes(2, 'big') + b'\x02' + len(data).to_bytes(2, 'big') + data + b'\0'


def sample_script():
    integer = b'\xf0\x00\x05\x01'
    return (b'\xf1\x00\x04\0\0\0\x07' + string_record('あ' * 24)
            + string_record('クド') + integer + (7).to_bytes(4, 'big')
            + integer + (1).to_bytes(4, 'big') + b'\x10\x11\x12')


def directory_record(name, sector, size, directory):
    name = name.encode('ascii') if isinstance(name, str) else name
    data = bytearray(33 + len(name) + (len(name) % 2 == 0))
    data[0] = len(data)
    struct.pack_into('<I', data, 2, sector)
    struct.pack_into('>I', data, 6, sector)
    struct.pack_into('<I', data, 10, size)
    struct.pack_into('>I', data, 14, size)
    data[25] = 2 if directory else 0
    data[32] = len(name)
    data[33:33 + len(name)] = name
    return data


def make_test_iso(path, script=None):
    data = bytearray(32 * 2048)
    pvd = 16 * 2048
    data[pvd:pvd + 7] = b'\x01CD001\x01'
    struct.pack_into('<H', data, pvd + 128, 2048)
    struct.pack_into('>H', data, pvd + 130, 2048)
    struct.pack_into('<I', data, pvd + 80, 32)
    struct.pack_into('>I', data, pvd + 84, 32)
    data[17 * 2048:17 * 2048 + 7] = b'\xffCD001\x01'
    root = directory_record(b'\0', 20, 2048, True)
    data[pvd + 156:pvd + 156 + len(root)] = root
    for parent, name, child in [(20, 'PSP_GAME', 21), (21, 'USRDIR', 22), (22, 'SCR', 23)]:
        record = directory_record(name, child, 2048, True)
        data[parent * 2048:parent * 2048 + len(record)] = record
    script = sample_script() if script is None else script
    record = directory_record('seen0001.psb;1', 24, len(script), False)
    data[23 * 2048:23 * 2048 + len(record)] = record
    data[24 * 2048:24 * 2048 + len(script)] = script
    path.write_bytes(data)


class LayoutTests(unittest.TestCase):
    def test_screenshot_regression(self):
        text, lines = localize.wrap_text('The hush makes us aware of each other.', 28, 3)
        self.assertEqual(lines, ['The hush makes us aware of', 'each other.'])
        self.assertEqual(len(text.encode('ascii')), 39)
        self.assertEqual(text[28:], 'each other.')

    def test_manual_break_and_blank_line(self):
        text, lines = localize.wrap_text('Hi\n\nKud', 8, 3)
        self.assertEqual(lines, ['Hi', '', 'Kud'])
        self.assertEqual(text[16:], 'Kud')

    def test_long_words_and_controls_rejected(self):
        for text in ['123456789', 'Hi\tthere', 'Hi\x00there', 'Ｈｉ', '   ']:
            with self.assertRaises(ValueError):
                localize.wrap_text(text, 8, 3)
        with self.assertRaises(ValueError):
            localize.wrap_text('one two three four', 5, 2)


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.iso = self.root / 'original.iso'
        self.project = self.root / 'project'
        make_test_iso(self.iso)
        with redirect_stdout(io.StringIO()):
            localize.create_project(self.iso, self.project, [])
        self.messages = self.project / 'messages/seen0001.psb.json'

    def edit(self, **fields):
        document = localize.load_json(self.messages)
        document['messages'][0].update(fields)
        self.messages.write_text(json.dumps(document, ensure_ascii=False), encoding='utf-8')

    def check(self):
        return localize.compile_project(self.iso, self.project)

    def test_empty_project_preserves_japanese(self):
        docs, report = self.check()
        self.assertTrue(report['ok'])
        self.assertEqual(docs, [])
        self.assertEqual(report['stats']['translated'], 0)

    def test_json_to_patched_iso(self):
        original = self.iso.read_bytes()
        self.edit(translation='Hello world', status='draft')
        docs, report = self.check()
        self.assertTrue(report['ok'])
        output = self.root / 'patched.iso'
        with Iso(self.iso) as iso:
            changes = prepare_changes(iso, docs)
        with redirect_stdout(io.StringIO()):
            write_patched_iso(self.iso, changes, output)
        self.assertEqual(self.iso.read_bytes(), original)
        with Iso(output) as iso:
            entry = iso.find('PSP_GAME/USRDIR/SCR/seen0001.psb')
            row = list(dialogue_records(iso.read(entry['offset'], entry['size'])))[0]
        self.assertEqual(row['source'].rstrip('\u3000'), 'Ｈｅｌｌｏ　ｗｏｒｌｄ')
        self.assertEqual(row['speaker'], 'クド')
        with redirect_stdout(io.StringIO()):
            with self.assertRaises(FileExistsError):
                write_patched_iso(self.iso, changes, output)

    def test_oversized_translation_rejected(self):
        self.edit(translation='This translation is too long for the available original slot.')
        docs, report = self.check()
        self.assertFalse(report['ok'])
        self.assertIn('budget', report['errors'][0]['error'])

    def test_modified_original_rejected(self):
        self.edit(original='Changed', translation='Hello')
        self.assertFalse(self.check()[1]['ok'])

    def test_modified_manifest_rejected(self):
        path = self.project / 'technical/seen0001.psb.json'
        document = localize.load_json(path)
        document['records'][0]['offset'] += 1
        path.write_text(json.dumps(document), encoding='utf-8')
        self.assertFalse(self.check()[1]['ok'])

    def test_modified_iso_rejected(self):
        data = bytearray(self.iso.read_bytes())
        data[24 * 2048 + 10] ^= 1
        self.iso.write_bytes(data)
        self.assertFalse(self.check()[1]['ok'])

    def test_duplicate_ids_and_missing_rows_rejected(self):
        doc = localize.load_json(self.messages)
        doc['messages'].append(doc['messages'][0].copy())
        self.messages.write_text(json.dumps(doc), encoding='utf-8')
        self.assertFalse(self.check()[1]['ok'])
        doc['messages'] = []
        self.messages.write_text(json.dumps(doc), encoding='utf-8')
        self.assertFalse(self.check()[1]['ok'])

    def test_name_glossary_not_silently_truncated(self):
        path = self.project / 'characters.json'
        doc = localize.load_json(path)
        doc['characters']['クド']['translation'] = 'Kud'
        path.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
        report = self.check()[1]
        self.assertFalse(report['ok'])
        self.assertIn('budget', report['errors'][0]['error'])

    def test_name_override(self):
        self.edit(speaker_translation='Ku')
        docs, report = self.check()
        self.assertTrue(report['ok'])
        self.assertEqual(docs[0]['records'][0]['speaker_translation'], 'Ku')

    def test_status_and_empty_translation(self):
        self.edit(status='reviewed')
        report = self.check()[1]
        self.assertTrue(report['ok'])
        self.assertTrue(report['warnings'])
        self.edit(status='wrong')
        self.assertFalse(self.check()[1]['ok'])

    def test_unknown_script_and_duplicate_json_keys(self):
        (self.project / 'messages/unlisted.json').write_text('{}')
        self.assertFalse(self.check()[1]['ok'])
        with self.assertRaises(ValueError):
            localize.reject_duplicate_keys([('id', 1), ('id', 2)])

    def test_path_traversal_config_rejected(self):
        path = self.project / 'project.json'
        doc = localize.load_json(path)
        doc['scripts'] = ['../../other.psb']
        path.write_text(json.dumps(doc), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.check()

    def test_existing_project_not_overwritten(self):
        with self.assertRaises(ValueError):
            localize.create_project(self.iso, self.project, [])


if __name__ == '__main__':
    unittest.main()
