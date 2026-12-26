"""Build a local Japanese PGF with Nunito full-width Latin letters and digits."""
import argparse
import hashlib
from pathlib import Path
import string
import struct

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path.home() / '.config/ppsspp/PSP/NAND/flash0/font/jpn0.pgf'
TTF = ROOT / 'static/Nunito-SemiBold.ttf'
SOURCE_HASH = '7a5773a751725ca041b62425b7714d247f268ec954717d365584108fa82bcebb'
CHARS = string.ascii_letters + string.digits
# Extra rows skipped by the game's glyph copier at 08898140..088981AC.
SKIP = {'g': 2, 'p': 2, 'q': 2, 'j': 1, 'y': 1}


def bits(data, bit, width):
    start = bit // 8
    return (int.from_bytes(data[start:start + 4], 'little') >> (bit % 8)) & ((1 << width) - 1)


def layout(data):
    # Rev 2: four metric tables, shadow map, char map, word offsets.
    if data[4:12] != b'PGF0\x02\0\0\0' or len(data) < 392:
        raise ValueError('Expected a revision 2 PGF')
    count, entries, cb, pb = struct.unpack_from('<4I', data, 16)
    if (count, entries, cb, pb) != (65504, 9778, 14, 19):
        raise ValueError('Unexpected jpn0 table dimensions')
    shadows, sb = struct.unpack_from('<II', data, 364)
    cmap = 392 + 8 * sum(data[258:262]) + 4 * ((shadows * sb + 31) // 32)
    pointers = cmap + 4 * ((count * cb + 31) // 32)
    base = pointers + 4 * ((entries * pb + 31) // 32)
    offsets = [base + 4 * bits(data, pointers * 8 + i * pb, pb)
               for i in range(entries)] + [len(data)]
    if offsets[0] != base or any(a >= b for a, b in zip(offsets, offsets[1:])):
        raise ValueError('Invalid glyph extents')
    first = struct.unpack_from('<H', data, 182)[0]
    targets = {bits(data, cmap * 8 + (ord(c) + 0xfee0 - first) * cb, cb): c
               for c in CHARS}
    if len(targets) != len(CHARS) or max(targets) >= entries:
        raise ValueError('Missing or aliased full-width glyph')
    return pointers, offsets, targets


def encode_pixels(pixels):
    # PGF permits literal groups of up to eight 4-bit samples.
    nibbles = []
    for i in range(0, len(pixels), 8):
        block = pixels[i:i + 8]
        nibbles.append(16 - len(block))
        nibbles.extend((v + 8) // 17 for v in block)
    nibbles.append(0)
    return bytes(a | (b << 4) for a, b in zip(nibbles[::2], nibbles[1::2]))


def spacing(data):
    """Fit the visible ink to 15px quads, leaving about 2px between letters."""
    _, offsets, targets = layout(data)
    result = {}
    for i, char in targets.items():
        bit = offsets[i] * 8
        width, left = bits(data, bit + 14, 7), bits(data, bit + 28, 7)
        if not width or left + width > 18:
            raise ValueError(f'Unsupported glyph geometry for {char}')
        result[char] = (round(width * 15 / 18) + 2, 1 - round(left * 15 / 18))
    return result


def raster(font, char, *, tail_rows=3):
    from PIL import Image, ImageDraw
    image = Image.new('L', (48, 48))
    ImageDraw.Draw(image).text((24, 24), char, font=font, anchor='ms', fill=255)
    box = image.getbbox()
    if not box:
        raise ValueError(f'Empty raster for {char}')
    top = 24 - box[1]
    image = image.crop(box)
    if image.width > 18:
        image = image.resize((18, image.height), Image.Resampling.LANCZOS)
    if top > 16 or image.height - top > 5:
        raise ValueError(f'{char} exceeds the 18-pixel baseline window')
    if top > 15:
        # Fit tall capitals into the tile without moving the baseline.
        head = image.crop((0, 0, image.width, top))
        image = image.crop((0, top - 15, image.width, image.height))
        image.paste(head.resize((image.width, 15), Image.Resampling.LANCZOS), (0, 0))
        top = 15
    # The stock baseline is row 16. Use row 15, retaining three rows for
    # descenders. Resample only the tail so the bowls of p and o align.
    if image.height - top > tail_rows:
        tail = image.crop((0, top, image.width, image.height))
        image = image.crop((0, 0, image.width, top + tail_rows))
        image.paste(tail.resize((image.width, tail_rows), Image.Resampling.LANCZOS), (0, top))
    return image, top


def replace_record(original, font, char):
    image, top = raster(font, char)
    top += 1 - SKIP.get(char, 0)
    w, h = image.size
    left = (18 - w) // 2
    old_size = bits(original, 0, 14)
    flags = bits(original, 42, 6)
    if not flags & 32 or not 8 <= old_size <= len(original):
        raise ValueError('Unexpected original glyph metrics')
    advance = original[8 + sum(1 if flags & mask else 8 for mask in (4, 8, 16))]
    # Horizontal rows, inline 26.6 metrics, original indexed advance and shadow.
    body = struct.pack('<6iB', w * 64, h * 64, left * 64, (left - 9) * 64,
                       top * 64, (16 - top) * 64, advance) + encode_pixels(image.tobytes())
    header = (8 + len(body) | w << 14 | h << 21 | left << 28 | top << 35 | 33 << 42)
    record = header.to_bytes(6, 'little') + original[6:8] + body + original[old_size:]
    return record + bytes(-len(record) % 4)


def build(data, ttf):
    if hashlib.sha256(data).hexdigest() != SOURCE_HASH:
        raise ValueError('Expected the original supported jpn0.pgf; refusing to repatch')
    from PIL import ImageFont
    font = ImageFont.truetype(str(ttf), 20)
    pointers, offsets, targets = layout(data)
    out = bytearray(data[:pointers])
    packed = 0
    records = bytearray()
    for i, (start, end) in enumerate(zip(offsets, offsets[1:])):
        word = len(records) // 4
        if word >= 1 << 19:
            raise ValueError('Glyph offset exceeds PGF pointer width')
        packed |= word << (19 * i)
        record = data[start:end]
        records.extend(replace_record(record, font, targets[i]) if i in targets else record)
    out.extend(packed.to_bytes(offsets[0] - pointers, 'little'))
    out.extend(records)
    layout(out)
    return bytes(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--ttf', type=Path, default=TTF)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = build(args.source.read_bytes(), args.ttf)
    with args.output.open('xb') as stream:
        stream.write(result)
    print(f'{args.output}: {len(CHARS)} glyphs replaced, {len(result)} bytes')
