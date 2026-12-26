"""Generate Nunito's PSP glyph tiles and matching dialogue advances."""
from pathlib import Path
from build_spacing import routine, table, WIDTHS, metrics
from nunito_layout import GLYPHS, MAGIC, COUNT, STRIDE, pack
from nunito_pgf import raster, ROOT, SKIP, TTF


def layout_words():
    dialogue = routine()
    # The parser already computed the advances. Only apply the bearing here.
    dialogue[25] = 0x00001021
    # On width mismatch, reload the width clobbered by the branch delay slot.
    dialogue[1] = 0x15620000 | (len(dialogue) - 2)
    return dialogue + [0x8D0B000C] + routine(18)


def ink_rows(image, top, shift):
    """Visible left/right edges on each row of a 15px dialogue quad."""
    from PIL import Image
    tile = Image.new('L', (18, 18))
    tile.paste(image, ((18 - image.width) // 2, 15 - top))
    quad = tile.resize((15, 15), Image.Resampling.BILINEAR)
    for y in range(15):
        ink = [x + shift for x in range(15) if quad.getpixel((x, y)) >= 100]
        yield (min(ink), max(ink)) if ink else None


def typography(font, design):
    """Sample unhinted Nunito spacing, then quantize once for the PSP."""
    scale = 21 * 15 / 18 / design.size
    lengths = {c: design.getlength(c) for c in GLYPHS}
    widths, shifts, kern, edges = {}, {}, {}, {}
    for char in GLYPHS:
        image, top = raster(font, char)
        mask, offset = design.getmask2(char)
        bearing = (mask.getbbox()[0] + offset[0]) * scale
        # W and M may be resampled horizontally to fit an 18px tile.
        width = min(17, round(lengths[char] * scale))
        left = (18 - image.width) // 2
        shifts[char] = round(bearing) - round(left * 15 / 18)
        widths[char] = width
        edges[char] = list(ink_rows(image, top, shifts[char]))
    corrections = {'di': 1, 're': -1}
    for a in GLYPHS:
        for b in GLYPHS:
            length = design.getlength(a + b, features=['-liga', '-clig'])
            delta = round((length - lengths[a] - lengths[b]) * scale)
            # Keep one clear pixel between strokes after quantization.
            minimum = max((x[1] + 2 - y[0] for x, y in zip(edges[a], edges[b])
                           if x and y), default=0)
            kern[a, b] = max(corrections.get(a + b, delta), minimum - widths[a])
    return widths, shifts, kern


def header():
    from PIL import Image, ImageFont
    font = ImageFont.truetype(str(TTF), 21)
    widths, shifts, kern = typography(font, ImageFont.truetype(str(TTF), 256))
    bearings = {c: (15, metrics(c)[1]) for c in WIDTHS}
    bearings.update({c: (15, dx) for c, dx in shifts.items()})
    names = {}
    chars = GLYPHS
    rows = []
    for char in chars:
        image, top = raster(font, char)
        left = (18 - image.width) // 2
        names[char] = (image.width + 2, 1 - left)
        tile = Image.new('L', (18, 18))
        tile.paste(image, (left, 15 - top))
        p = [(v + 8) // 17 for v in tile.tobytes()]
        rows.append('{' + numbers(a | b << 4 for a, b in zip(p[::2], p[1::2])) + '}')
    return (
        'const unsigned char nunito_license[] = {'
        + numbers((ROOT / 'OFL.txt').read_bytes()) + ',0};\n'
        '#define NAME_INDEX ' + str(len(routine()) + 1) + '\n'
        '#define LAYOUT_WORDS ' + numbers(layout_words()) + '\n'
        f'#define HEADER_SIZE {len(MAGIC)}\n#define WIDTH_COUNT {COUNT}\n#define STRIDE {STRIDE}\n'
        'const signed char nunito_layout[] = {' + numbers(pack(widths, kern)) + '};\n'
        'static const unsigned char metrics[] __attribute__((aligned(64))) = {'
        + numbers(table(bearings)) + '};\n'
        'static const unsigned char name_metrics[] __attribute__((aligned(64))) = {'
        + numbers(table(names, cell=18)) + '};\n'
        'static const unsigned char skips[] = {' + numbers(SKIP.get(c, 0) for c in chars)
        + '};\nstatic const unsigned char letters[][162] = {\n' + ',\n'.join(rows) + '\n};\n'
    )


def numbers(values):
    return ','.join(map(hex, values))


if __name__ == '__main__':
    Path(__file__).with_name('psp_font').joinpath('letters.h').write_text(header())
