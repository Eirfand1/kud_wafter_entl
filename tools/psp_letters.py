"""Generate Nunito's PSP glyph tiles and matching dialogue advances."""
from pathlib import Path
import string

from build_spacing import routine, table
from nunito_pgf import raster, ROOT, SKIP, TTF


def header():
    from PIL import Image, ImageFont
    font = ImageFont.truetype(str(TTF), 20)
    widths = {}
    chars = string.digits + string.ascii_uppercase + string.ascii_lowercase
    rows = []
    for char in chars:
        image, top = raster(font, char)
        left = (18 - image.width) // 2
        widths[char] = (round(image.width * 15 / 18) + 2, 1 - round(left * 15 / 18))
        tile = Image.new('L', (18, 18))
        tile.paste(image, (left, 15 - top))
        p = [(v + 8) // 17 for v in tile.tobytes()]
        rows.append('{' + numbers(a | b << 4 for a, b in zip(p[::2], p[1::2])) + '}')
    return (
        'const unsigned char nunito_license[] = {'
        + numbers((ROOT / 'OFL.txt').read_bytes()) + ',0};\n'
        '#define LAYOUT_WORDS ' + numbers(routine()) + '\n'
        'static const unsigned char metrics[] __attribute__((aligned(64))) = {'
        + numbers(table(widths)) + '};\n'
        'static const unsigned char skips[] = {' + numbers(SKIP.get(c, 0) for c in chars)
        + '};\nstatic const unsigned char letters[][162] = {\n' + ',\n'.join(rows) + '\n};\n'
    )


def numbers(values):
    return ','.join(map(hex, values))


if __name__ == '__main__':
    Path(__file__).with_name('psp_font').joinpath('letters.h').write_text(header())
