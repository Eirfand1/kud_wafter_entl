"""Generate Nunito's PSP glyph tiles and matching dialogue advances."""
from pathlib import Path
from build_spacing import routine, table, WIDTHS, metrics
from nunito_layout import GLYPHS, MAGIC, COUNT, STRIDE, pack
from nunito_pgf import raster, ROOT, SKIP, TTF


def letter(font, char):
    return raster(font, char, tail_rows=4 if char in 'gpqy' else 3)


def layout_words():
    dialogue = routine()
    # The parser already computed the advances. Only apply the bearing here.
    dialogue[25] = 0x00001021
    # On width mismatch, reload the width clobbered by the branch delay slot.
    dialogue[1] = 0x15620000 | (len(dialogue) - 2)
    return dialogue + [0x8D0B000C] + routine(18)


def glyph_tile(image, top):
    """Reserve a transparent scanline on both edges of every cache tile."""
    from PIL import Image
    left = (18 - image.width) // 2
    tile = Image.new('L', (18, 18))
    if image.height - top == 4:
        # The vertex hook moves these short letters back down two rows.
        tile.paste(image, (left, 13 - top))
        return tile
    body = image.crop((0, 0, image.width, top))
    if top > 14:
        body = body.resize((image.width, 14), Image.Resampling.LANCZOS)
    tile.paste(body, (left, 15 - body.height))
    if image.height > top:
        tail = image.crop((0, top, image.width, image.height))
        if tail.height > 2:
            tail = tail.resize((image.width, 2), Image.Resampling.LANCZOS)
        tile.paste(tail, (left, 15))
    return tile


def ink_rows(image, top, shift):
    """Visible left/right edges on each row of a 15px dialogue quad."""
    from PIL import Image
    tile = glyph_tile(image, top)
    quad = tile.crop((0, 1, 18, 17)).resize((15, 15), Image.Resampling.BILINEAR)
    offset = 2 if image.height - top == 4 else 0
    for y in range(17):
        ink = [x + shift for x in range(15) if 0 <= y-offset < 15
               and quad.getpixel((x, y-offset)) >= 100]
        yield (min(ink), max(ink)) if ink else None


def typography(font, design):
    """Sample unhinted Nunito spacing, then quantize once for the PSP."""
    scale = 21 * 15 / 18 / design.size
    lengths = {c: design.getlength(c) for c in GLYPHS}
    widths, shifts, kern, edges = {}, {}, {}, {}
    for char in GLYPHS:
        image, top = letter(font, char)
        mask, offset = design.getmask2(char)
        bearing = (mask.getbbox()[0] + offset[0]) * scale
        # W and M may be resampled horizontally to fit an 18px tile.
        width = min(17, round(lengths[char] * scale))
        left = (18 - image.width) // 2
        shifts[char] = round(bearing) - round(left * 15 / 18)
        widths[char] = width
        edges[char] = list(ink_rows(image, top, shifts[char]))
    corrections = {'di': 1, 're': -1, 'ia': 1, 'la': 1, 'ea': 1, 'rt': 1, 'rd': -1}
    for a in GLYPHS:
        for b in GLYPHS:
            length = design.getlength(a + b, features=['-liga', '-clig'])
            delta = round((length - lengths[a] - lengths[b]) * scale)
            # Keep one clear pixel between strokes after quantization.
            gaps = [widths[a] + y[0] - x[1] - 1 for x, y in zip(edges[a], edges[b])
                    if x and y]
            adjust = max(corrections.get(a + b, delta), 1 - min(gaps, default=widths[a]))
            # A one-pixel gap between long parallel stems looks much tighter
            # than the same gap at a single corner (e.g. "ar" and "dl").
            if sum(gap + adjust == 1 for gap in gaps) >= 6:
                adjust += 1
            kern[a, b] = adjust
    return widths, shifts, kern


def header():
    from PIL import ImageFont
    font = ImageFont.truetype(str(TTF), 21)
    widths, shifts, kern = typography(font, ImageFont.truetype(str(TTF), 256))
    bearings = {c: (15, metrics(c)[1]) for c in WIDTHS}
    bearings[','] = (15, 1)
    widths[','] = 6
    bearings.update({c: (15, dx) for c, dx in shifts.items()})
    names = {}
    chars = GLYPHS
    rows = []
    for char in chars:
        image, top = letter(font, char)
        left = (18 - image.width) // 2
        names[char] = (image.width + 2, 1 - left)
        tile = glyph_tile(image, top)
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
