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
        for i, (op, address) in enumerate(commands[:8]):
            self.assertEqual(op >> 24, 0xe0)
            self.assertEqual((op >> 16) & 255, len(commands) - i - 1)
        self.assertEqual(commands[-1], (0x2007f6d0, mod.jump(mod.CODE)))
        self.assertLessEqual(mod.CODE + 4 * len(mod.routine()), mod.TABLE)

    def test_key_offsets(self):
        table = mod.table()
        for key, pair in [(0x8149, (-7, -4)), (0x8260, (0, 0)), (0x8289, (-9, -5)),
                          (0x8276, (2, 1)), (0x828d, (1, 0)), (0x829a, (-2, -1))]:
            index = key - (0x8140 if key < 0x8180 else 0x8200)
            self.assertEqual(struct.unpack_from('bb', table, index * 2), pair)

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
                                cursor += 7
                                continue
                            width, dx = mod.metrics(char)
                            self.assertGreaterEqual(cursor + dx, 0, row['id'])
                            self.assertLessEqual(cursor + dx + 15, 480, row['id'])
                            cursor += width
        self.assertEqual(ids, [f'seen2718:{i}' for i in range(218)])
