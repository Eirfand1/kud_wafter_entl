"""Generate Nunito's PSP glyph tiles and matching dialogue advances."""
from pathlib import Path
import string

from build_spacing import punctuation, routine, table
from nunito_pgf import raster, ROOT, SKIP, TTF


def layout_words():
    dialogue = routine()
    # On width mismatch, reload the width clobbered by the branch delay slot.
    dialogue[1] = 0x15620000 | (len(dialogue) - 2)
    return dialogue + [0x8D0B000C] + routine(18)


def header():
    from PIL import Image, ImageFont
    font = ImageFont.truetype(str(TTF), 21)
    widths = {}
    names = {}
    chars = string.digits + string.ascii_uppercase + string.ascii_lowercase
    rows = []
    for char in chars:
        image, top = raster(font, char)
        left = (18 - image.width) // 2
        widths[char] = (round(image.width * 15 / 18) + 2, 1 - round(left * 15 / 18))
        names[char] = (image.width + 2, 1 - left)
        tile = Image.new('L', (18, 18))
        tile.paste(image, (left, 15 - top))
        p = [(v + 8) // 17 for v in tile.tobytes()]
        rows.append('{' + numbers(a | b << 4 for a, b in zip(p[::2], p[1::2])) + '}')
    return (
        'const unsigned char nunito_license[] = {'
        + numbers((ROOT / 'OFL.txt').read_bytes()) + ',0};\n'
        '#define NAME_INDEX ' + str(len(routine()) + 1) + '\n'
        '#define PUNCT_INDEX ' + str(len(layout_words())) + '\n'
        '#define LAYOUT_WORDS ' + numbers(layout_words() + punctuation()) + '\n'
        'static const unsigned char metrics[] __attribute__((aligned(64))) = {'
        + numbers(table(widths)) + '};\n'
        'static const unsigned char name_metrics[] __attribute__((aligned(64))) = {'
        + numbers(table(names, cell=18)) + '};\n'
        'static const unsigned char skips[] = {' + numbers(SKIP.get(c, 0) for c in chars)
        + '};\nstatic const unsigned char letters[][162] = {\n' + ',\n'.join(rows) + '\n};\n'
    )


def numbers(values):
    return ','.join(map(hex, values))


if __name__ == '__main__':
    Path(__file__).with_name('psp_font').joinpath('letters.h').write_text(header())
