import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_spacing as mod
from expanded import compile_text


class ModTests(unittest.TestCase):
    def test_generated_mod_and_guards(self):
        text = mod.cheat()
        self.assertEqual(text, (ROOT / 'font-trial/ULJM06264.ini').read_text())
        commands = [tuple(int(x, 16) for x in line.split()[1:])
                    for line in text.splitlines() if line.startswith('_L ')]
        for i, (op, address) in enumerate(commands[:12]):
            self.assertEqual(op >> 24, 0xe0)
            self.assertEqual((op >> 16) & 255, len(commands) - i - 1)
        self.assertEqual(commands[-1], (0x2007f6d0, mod.jump(mod.CODE)))
        self.assertLessEqual(mod.CODE + 4 * len(mod.routine() + mod.punctuation()), mod.TABLE)

    def test_punctuation_path(self):
        words = mod.punctuation()
        for i in (3, 6, 11, 13, 16):
            self.assertEqual(words[i + 1 + (words[i] & 65535)], mod.jump(mod.PUNCT_HOOK + 8))
        matches = [c for c in range(65536) if ((c + words[8]) & 65535) < 2]
        self.assertEqual(matches, [0x8143, 0x8144])
        self.assertEqual([words[i] & 65535 for i in (12, 14, 15, 17)], [7, 5, 22, 14])

    def test_key_offsets(self):
        table = mod.table()
        for key, pair in [(0x8149, (-7, -4)), (0x8260, (0, 0)), (0x8289, (-9, -5)),
                          (0x8276, (2, 1)), (0x828d, (1, 0)), (0x829a, (-2, -1))]:
            index = key - (0x8140 if key < 0x8180 else 0x8200)
            self.assertEqual(struct.unpack_from('bb', table, index * 2), pair)

    def test_comma_and_period_retain_their_origin(self):
        for key in (0x8143, 0x8144):
            delta, dx = struct.unpack_from('bb', mod.table(), (key - 0x8140) * 2)
            self.assertEqual(dx, 0)
            self.assertEqual(15 + delta, 5)

    def test_word_space_adjustment_and_fallback(self):
        words = mod.routine()
        for i in (1, 3, 13):
            self.assertEqual(words[i + 1 + (words[i] & 65535)], 0x850B0026)
        self.assertEqual(words[23:25], [0x38420016, 0x2C420001])
        self.assertEqual(words[25], 0x00021040)
        for advance, expected in [(15, 5), (22, 14), (29, 19)]:
            extra = (advance ^ (words[23] & 65535)) < (words[24] & 65535)
            self.assertEqual(advance - 10 + 2 * extra, expected)

    def test_name_layout(self):
        from psp_letters import layout_words
        words = layout_words()
        target = 2 + (words[1] & 65535)
        self.assertEqual(words[target], 0x8D0B000C)
        self.assertEqual(words[target + 1:], mod.routine(18))
        data = mod.table({'K': (14, -2)}, cell=18)
        self.assertEqual(struct.unpack_from('bb', data, (0x826a - 0x8200) * 2), (-4, -2))
        self.assertEqual(data.count(0), len(data) - 2)

    def test_opening_estimated_bounds(self):
        ids = []
        for path in sorted((ROOT / 'localization/drafts').glob('seen2718-????-????.json')):
            for row in json.loads(path.read_text())['messages']:
                if int(row['id'].split(':')[1]) >= 218:
                    continue
                ids.append(row['id'])
                _, pages = compile_text(row['original'], row.get('display_translation', row['translation']))
                for page in pages:
                    for line in page:
                        cursor = 12
                        for char in line:
                            if char == ' ':
                                cursor += 9
                                continue
                            width, dx = mod.metrics(char)
                            self.assertGreaterEqual(cursor + dx, 0, row['id'])
                            self.assertLessEqual(cursor + dx + 15, 480, row['id'])
                            cursor += width
        self.assertEqual(ids, [f'seen2718:{i}' for i in range(218)])
