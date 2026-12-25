import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import nunito_pgf as pgf
import play_nunito


class FontTests(unittest.TestCase):
    def test_profile_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            psp = root / 'original'
            (psp / 'SYSTEM').mkdir(parents=True)
            ini = psp / 'SYSTEM/ppsspp.ini'
            ini.write_text('[General]\nAutoUpgradeFirmware = True\n')
            original = psp / 'NAND/flash0/font/jpn0.pgf'
            original.parent.mkdir(parents=True)
            original.write_bytes(b'original')
            with patch.object(play_nunito, 'spacing', return_value={'p': (10, -2)}):
                play_nunito.prepare_profile(root / 'session', psp, b'compact')
            session = root / 'session/PSP'
            self.assertEqual((session / 'NAND/flash0/font/jpn0.pgf').read_bytes(), b'compact')
            self.assertEqual(original.read_bytes(), b'original')
            self.assertIn('True', ini.read_text())
            self.assertIn('False', (session / 'SYSTEM/ppsspp.ini').read_text())
            self.assertTrue((session / 'SAVEDATA').samefile(psp / 'SAVEDATA'))
            self.assertFalse((psp / 'Cheats').exists())
            self.assertNotEqual((session / 'Cheats/ULJM06264.ini').read_text(), play_nunito.cheat())

    def test_invalid_source(self):
        with self.assertRaises(ValueError):
            pgf.build(b'PGF0', pgf.TTF)

    def test_literal_pixels(self):
        self.assertEqual(pgf.encode_pixels(bytes([0, 255, 17])), b'\x0d\x1f')
        self.assertEqual(pgf.encode_pixels(bytes(9)), b'\x08\0\0\0\xf0\0')

    @unittest.skipUnless(pgf.SOURCE.is_file() and pgf.TTF.is_file() and
                         importlib.util.find_spec('PIL'), 'Requires local fonts and Pillow')
    def test_local_font(self):
        original = pgf.SOURCE.read_bytes()
        if pgf.hashlib.sha256(original).hexdigest() != pgf.SOURCE_HASH:
            self.skipTest('Different PGF revision')
        result = pgf.build(original, pgf.TTF)
        start, old, targets = pgf.layout(original)
        _, new, mapped = pgf.layout(result)
        self.assertEqual(mapped, targets)
        self.assertEqual(original[:start], result[:start])
        spacing = pgf.spacing(result)
        self.assertEqual(spacing['p'][0], 10)
        self.assertLess(spacing['i'][0], spacing['p'][0])
        self.assertGreater(spacing['W'][0], spacing['p'][0])
        tops = {char: pgf.bits(result, new[i] * 8 + 35, 7) + pgf.SKIP.get(char, 0)
                for i, char in targets.items()}
        for char in 'gpqy':
            self.assertEqual(tops[char], tops['o'])
        self.assertEqual(tops['j'], tops['i'])
        for i in range(len(new) - 1):
            before = original[old[i]:old[i + 1]]
            after = result[new[i]:new[i + 1]]
            if i not in targets:
                self.assertEqual(before, after)
                continue
            self.assertNotEqual(before, after)
            self.assertTrue(after[pgf.bits(after, 0, 14):].startswith(before[pgf.bits(before, 0, 14):]))
            width, height = pgf.bits(after, 14, 7), pgf.bits(after, 21, 7)
            self.assertTrue(0 < width <= 18 and 0 < height <= 18)
            start_y = 16 - tops[targets[i]]
            self.assertGreaterEqual(start_y, 0)
            self.assertLessEqual(start_y + height, 18)
            self.assertEqual(pgf.bits(after, 42, 6), 33)
            pos = 33 * 8
            remaining = width * height
            while remaining:
                length = 16 - pgf.bits(after, pos, 4)
                self.assertTrue(1 <= length <= min(remaining, 8))
                pos += 4 * (1 + length)
                remaining -= length
            self.assertEqual((pos + 7) // 8, pgf.bits(after, 0, 14))
