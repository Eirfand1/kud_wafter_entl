from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from iso_rebuild import both_endian, font_directory_edit
from kud_text import Iso, SECTOR
from story import SOURCE


@unittest.skipUnless(SOURCE.is_file(), 'requires local Japanese ISO')
class FontDiscTests(unittest.TestCase):
    def test_original_font_retained_and_replacement_indexed(self):
        module = b'\x7fELF' + b'KudNunito\0'
        with Iso(SOURCE) as iso:
            folder = iso.find('PSP_GAME/USRDIR/module')
            original = iso.read(folder['offset'], folder['size'])
            offset, edited = font_directory_edit(iso, 600000 * SECTOR, module)
            self.assertEqual(offset, folder['offset'])
            self.assertEqual(len(edited), SECTOR)
            self.assertEqual(edited[96:154], original[96:154].replace(b'libfont', b'kudfont'))
            self.assertEqual(edited[156:172], both_endian(600000) + both_endian(len(module)))
            self.assertEqual(edited[172:212], original[114:154])
            self.assertEqual(edited[212:], original[154:-58])
            with self.assertRaises(ValueError):
                font_directory_edit(iso, 600000 * SECTOR, b'wrong')
