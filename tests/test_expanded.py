from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_localize import make_test_iso, sample_script
import expanded
import iso_rebuild
from kud_text import Iso
import localize
import psb


def integer(value):
    return b'\xf0\0\x05\x01' + value.to_bytes(4, 'big')


def header(capacity=1):
    data = bytearray(psb.BASE)
    data[:4] = b'\x04\x18\x01\0'
    data[4:8] = b'ABCD'
    data[12:16] = capacity.to_bytes(4, 'big')
    return data


def branch_script():
    first = psb.string_packet('短い'.encode('cp932'))
    middle = psb.string_packet('間'.encode('cp932'))
    label_relative = 1 + len(first) + 8 + 1 + 8 + 1 + len(middle)
    body = (b'\xa4' + first + integer(label_relative) + b'\xa2'
            + integer(label_relative) + b'\x0d' + middle + b'\xa4'
            + integer(0) + b'\xa3' + b'\xf1\0\x04\0\0\0\0'
            + psb.string_packet('終'.encode('cp932')) + b'\x0e')
    data = header()
    data[20:24] = label_relative.to_bytes(4, 'big')
    return bytes(data) + body, label_relative


class PsbTests(unittest.TestCase):
    def test_round_trip_exact(self):
        source, _ = branch_script()
        rebuilt, info = psb.rebuild(source, {})
        self.assertEqual(rebuilt, source)
        self.assertEqual(info['branches_relocated'], 0)

    def test_expansion_relocates_branch_and_entry_not_ordinary_integer(self):
        source, original_label = branch_script()
        replacement = 'A much longer English sentence.'.encode('cp932')
        rebuilt, info = psb.rebuild(source, {psb.BASE + 1: replacement})
        delta = len(replacement) - len('短い'.encode('cp932'))
        self.assertEqual(len(rebuilt), len(source) + delta)
        self.assertEqual(int.from_bytes(rebuilt[20:24], 'big'), original_label + delta)
        tokens = psb.parse(rebuilt)
        self.assertEqual(tokens[2].payload, b'\x01' + original_label.to_bytes(4, 'big'))
        self.assertEqual(tokens[4].payload, b'\x01' + (original_label + delta).to_bytes(4, 'big'))
        self.assertEqual(rebuilt[:20], source[:20])
        self.assertEqual(rebuilt[24:psb.BASE], source[24:psb.BASE])
        self.assertEqual(info['branches_relocated'], 1)
        self.assertEqual(info['entry_points_relocated'], 1)

    def test_shrink_and_empty_strings(self):
        source, target = branch_script()
        rebuilt, _ = psb.rebuild(source, {psb.BASE + 1: b''})
        self.assertEqual(int.from_bytes(rebuilt[20:24], 'big'), target - 4)
        self.assertEqual(psb.parse(rebuilt)[1].payload, b'\x02\0\0\0')

    def test_non_string_offsets_and_bad_payload_rejected(self):
        source, _ = branch_script()
        for replacements in ({psb.BASE: b'Hi'}, {psb.BASE + 2: b'Hi'}, {psb.BASE + 1: b'Hi\0there'}):
            with self.assertRaises(ValueError):
                psb.rebuild(source, replacements)
        with self.assertRaises(ValueError):
            psb.string_packet(b'x' * 65532)

    def test_unknown_opcode_and_invalid_label_rejected(self):
        source, _ = branch_script()
        bad = bytearray(source)
        bad[psb.BASE] = 0xff
        with self.assertRaises(ValueError):
            psb.parse(bytes(bad))
        bad = bytearray(source)
        bad[20:24] = (1).to_bytes(4, 'big')
        with self.assertRaises(ValueError):
            psb.parse(bytes(bad))

    def test_computed_branch_rejected(self):
        with self.assertRaises(ValueError):
            psb.parse(bytes(header(0)) + psb.string_packet(b'not an integer') + b'\x0d')


class TextTests(unittest.TestCase):
    def test_long_text_can_exceed_original_slot(self):
        encoded, pages = expanded.compile_text('短い', 'A complete English translation.', 32, 3)
        self.assertGreater(len(encoded), len('短い'.encode('cp932')))
        self.assertTrue(encoded.startswith(b'[scale=85,85]'))
        self.assertEqual(pages, [['A complete English translation.']])

    def test_native_enter_and_cut_preserved(self):
        encoded, pages = expanded.compile_text('あ[enter]い[cut]う', 'Hi[enter]there[cut]Bye', 32, 3)
        self.assertEqual(encoded.count(b'[enter]'), 1)
        self.assertEqual(encoded.count(b'[cut]'), 1)
        self.assertEqual(len(pages), 2)

    def test_automatic_pagination_blocked_after_psp_failure(self):
        text = 'one two three four five six seven eight'
        with self.assertRaises(ValueError):
            expanded.compile_text('あ', text, 8, 2)
        with self.assertRaisesRegex(ValueError, 'disabled'):
            expanded.compile_text('あ', text, 8, 2, True)

    def test_first_return_to_title_message_cannot_compile_in_unsafe_form(self):
        text = ("Since we'll be living in the same room, of course the thought crossed my mind! "
                "B-but, um, please don't think I was expecting anything...")
        with self.assertRaises(ValueError):
            expanded.compile_text('あ', text)
        caption = "I knew what sharing a room could mean! B-but I wasn't expecting anything..."
        encoded, pages = expanded.compile_text('あ', caption)
        self.assertLessEqual(len(encoded), 251)
        self.assertEqual(encoded.count(b'[cut]'), 0)
        self.assertEqual(len(pages), 1)
        self.assertNotIn(b'\xee\xfb', encoded)

    def test_packet_length_compatibility_guard_even_with_wide_layout(self):
        with self.assertRaisesRegex(ValueError, '251-byte'):
            expanded.compile_text('あ', 'word ' * 40, 80, 10)

    def test_missing_tags_unknown_tags_and_controls_rejected(self):
        for original, translated in [('あ[cut]い', 'Hi there'),
                                     ('[center]あ[/center]', '[center]Hi[/center]'),
                                     ('あ', 'Hi\tthere')]:
            with self.assertRaises(ValueError):
                expanded.compile_text(original, translated)


class IsoRebuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'original.iso'
        self.output = self.root / 'rebuilt.iso'
        self.path = 'PSP_GAME/USRDIR/SCR/seen0001.psb'
        make_test_iso(self.source)

    def test_append_and_read_directory_and_audit(self):
        original = self.source.read_bytes()
        replacement = b'Script test data' * 300
        info = iso_rebuild.build_iso(self.source, self.output, {self.path: replacement})
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(info['scripts_relocated'], 1)
        with Iso(self.output) as iso:
            entry = iso.find(self.path)
            self.assertEqual(entry['offset'], len(original))
            self.assertEqual(iso.read(entry['offset'], entry['size']), replacement)
            self.assertEqual(iso.read(16 * 2048 + 80, 8),
                             iso_rebuild.both_endian(self.output.stat().st_size // 2048))
        with self.assertRaises(ValueError):
            iso_rebuild.build_iso(self.source, self.output, {self.path: replacement})

    def test_no_source_overwrite_or_executable_replacement(self):
        with self.assertRaises(ValueError):
            iso_rebuild.build_iso(self.source, self.source, {self.path: b'x'})
        for path in ['PSP_GAME/SYSDIR/EBOOT.BIN', 'PSP_GAME/USRDIR/SCR/../../x.psb']:
            with self.assertRaises(ValueError):
                iso_rebuild.plan_extents(self.source, {path: b'x'})

    def test_audit_rejects_unrelated_change(self):
        replacements = {self.path: b'Rebuilt'}
        edits, appended, size = iso_rebuild.plan_extents(self.source, replacements)
        iso_rebuild.build_iso(self.source, self.output, replacements)
        with self.output.open('r+b') as handle:
            handle.write(b'X')
        with self.assertRaises(ValueError):
            iso_rebuild.audit_rebuilt_iso(self.source, self.output, edits, appended, size)

    def test_low_space_rejected_before_write(self):
        class Usage:
            free = 0
        with patch('iso_rebuild.shutil.disk_usage', return_value=Usage()):
            with self.assertRaises(ValueError):
                iso_rebuild.build_iso(self.source, self.output, {self.path: b'x'})
        self.assertFalse(self.output.exists())

    def test_end_to_end_draft_expansion_and_name(self):
        script = bytes(header(8)) + sample_script()
        make_test_iso(self.source, script)
        project = self.root / 'project'
        with redirect_stdout(io.StringIO()):
            localize.create_project(self.source, project, [])
        manifest = localize.load_json(project / 'technical/seen0001.psb.json')
        message = localize.load_json(project / 'messages/seen0001.psb.json')['messages'][0]
        draft = self.root / 'draft.json'
        draft.write_text(json.dumps({'format': 1, 'script': 'seen0001.psb',
                                     'source_sha256': manifest['source_sha256'],
                                     'messages': [{**message, 'translation': 'A complete English sentence that exceeds the original storage slot.'}]}))
        files, report = expanded.compile_project(self.source, project, [draft], {'クド': 'Kud'})
        self.assertTrue(report['ok'], report['errors'])
        self.assertEqual(report['stats']['name_edits'], 1)
        self.assertGreater(len(files[self.path]), len(script))
        iso_rebuild.build_iso(self.source, self.output, files)
        with Iso(self.output) as iso:
            entry = iso.find(self.path)
            patched = iso.read(entry['offset'], entry['size'])
        tokens = psb.parse(patched)
        self.assertIn('Ｋｕｄ'.encode('cp932'), patched)
        self.assertEqual(sum(token.opcode == 0xf1 for token in tokens), 1)

    def test_full_draft_kept_while_display_override_is_compiled(self):
        make_test_iso(self.source, bytes(header(8)) + sample_script())
        project = self.root / 'project'
        with redirect_stdout(io.StringIO()):
            localize.create_project(self.source, project, [])
        manifest = localize.load_json(project / 'technical/seen0001.psb.json')
        message = localize.load_json(project / 'messages/seen0001.psb.json')['messages'][0]
        full = 'This is the complete draft kept for editorial review. ' * 6
        caption = 'A concise display line.'
        draft = self.root / 'draft.json'
        draft.write_text(json.dumps({'format': 1, 'script': 'seen0001.psb',
                                     'source_sha256': manifest['source_sha256'],
                                     'messages': [{**message, 'translation': full, 'display_translation': caption}]}))
        original_draft = draft.read_bytes()
        files, report = expanded.compile_project(self.source, project, [draft])
        self.assertTrue(report['ok'], report['errors'])
        self.assertEqual(report['stats']['caption_overrides'], 1)
        self.assertEqual(report['stats']['added_pages'], 0)
        self.assertEqual(report['previews'][0]['full_translation'], full)
        self.assertEqual(report['previews'][0]['display_translation'], caption)
        self.assertEqual(draft.read_bytes(), original_draft)
        self.assertNotIn(b'[cut]', files[self.path])


if __name__ == '__main__':
    unittest.main()
