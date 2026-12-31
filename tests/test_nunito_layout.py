from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from expanded import AUTO_CAPTION, can_restore, caption, compile_story_text
from nunito_layout import GLYPHS, Layout, LIMIT, pack
from nunito_pgf import TTF


class LayoutTests(unittest.TestCase):
    def setUp(self):
        widths = dict.fromkeys(GLYPHS, 10)
        widths.update(i=4, W=17)
        self.layout = Layout(pack(widths, {('d', 'i'): 1, ('r', 'e'): -1}))

    def test_no_stale_layout(self):
        for bad in (b'old module', b'KudLayout5:', b'KudLayout5:' * 2):
            with self.assertRaises(ValueError):
                Layout(bad)

    def test_pair_and_space_boundaries(self):
        self.assertEqual(self.layout.width('re di'), 19 + 9 + 15)
        self.assertEqual(self.layout.width('r e'), 29)
        self.assertEqual(self.layout.width(', .'), 19)
        self.assertEqual(self.layout.wrap('r\ne'), ['r', 'e'])

    def test_pixel_limit_and_native_breaks(self):
        narrow = 'i' * 40
        wide = 'W' * 15
        self.assertEqual(self.layout.wrap(narrow + ' ' + narrow), [narrow + ' ' + narrow])
        self.assertEqual(self.layout.wrap(wide + ' ' + wide), [wide, wide])
        full = 'i' * (LIMIT // 4)
        self.assertEqual(self.layout.wrap(full + ' i'), [full, 'i'])
        with self.assertRaises(ValueError):
            self.layout.wrap(full + 'i')
        raw, pages = compile_story_text('あ[enter]い[cut]う', 'a[enter]b[cut]c', layout=self.layout)
        self.assertEqual(pages, [['a', 'b'], ['c']])
        self.assertEqual(raw.count(b'[cut]'), 1)
        for text in ('i ' * 100, 'W' * 26, ('W' * 23 + ' ') * 4):
            with self.assertRaises(ValueError):
                compile_story_text('あ', text, layout=self.layout)

    def test_only_restore_untouched_machine_captions(self):
        text = ('iiii ' * 20).strip()
        row = dict(original='あ', translation=text, status='machine-draft',
                   notes=AUTO_CAPTION, display_translation=caption('あ', text))
        self.assertNotEqual(row['display_translation'], text)
        self.assertTrue(can_restore(row, self.layout))
        self.assertFalse(can_restore(row, None))
        self.assertFalse(can_restore(dict(row, display_translation='Edited.'), self.layout))
        self.assertFalse(can_restore(dict(row, status='reviewed'), self.layout))
        self.assertFalse(can_restore(dict(row, translation='i ' * 100), self.layout))

    def test_transparent_tile_edges_preserve_descenders(self):
        try:
            from PIL import ImageFont
        except ImportError:
            self.skipTest('Pillow unavailable')
        from psp_letters import BASELINE, FONT_SIZE, glyph_tile, letter
        font = ImageFont.truetype(str(TTF), FONT_SIZE)
        for char in GLYPHS:
            image, top = letter(font, char)
            tile = glyph_tile(image, top)
            left = (18 - image.width) // 2
            y = BASELINE - top
            self.assertEqual(tile.crop((left, y, left + image.width, y + image.height)).tobytes(),
                             image.tobytes(), char)
            self.assertIsNone(tile.crop((0, 0, 18, 1)).getbbox(), char)
            self.assertIsNone(tile.crop((0, 17, 18, 18)).getbbox(), char)
            if char in 'gjpqy':
                self.assertIsNotNone(tile.crop((0, 15, 18, 17)).getbbox(), char)

    def test_real_nunito(self):
        try:
            from PIL import ImageFont, features
        except ImportError:
            self.skipTest('Pillow unavailable')
        if not features.check('raqm'):
            self.skipTest('Pillow lacks RAQM')
        from psp_letters import FONT_SIZE, typography
        widths, _, pairs = typography(ImageFont.truetype(str(TTF), FONT_SIZE),
                                      ImageFont.truetype(str(TTF), 256))
        layout = Layout(pack(widths, pairs))
        self.assertEqual(layout.kern, pairs)
        self.assertLess(layout.width('re'), widths['r'] + widths['e'])
        self.assertGreater(layout.width('di'), widths['d'] + widths['i'])
        self.assertLess(layout.width('fe'), 19)
        for pair in ('ia', 'la', 'ea', 'ar', 'rt', 'dl'):
            self.assertGreaterEqual(layout.kern[tuple(pair)], 1, pair)
        self.assertEqual(layout.width('heart hardly'),
                         layout.width('heart') + 9 + layout.width('hardly'))
        line = "But surely I wasn't the only one feeling that way."
        self.assertEqual(layout.wrap(line), [line])
