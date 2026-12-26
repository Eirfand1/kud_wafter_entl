"""Read the exact integer metrics embedded in the Nunito PSP module."""
import string

from build_spacing import metrics
from kud_text import encode_trial_text

MAGIC = b'KudLayout5:'
LIMIT = 436  # 455px dialogue box, reserving space for the page indicator.
GLYPHS = string.digits + string.ascii_uppercase + string.ascii_lowercase
BASE = 0x824F
STRIDE = 0x829A - BASE + 1
COUNT = 0x9c


def index(char):
    code = int.from_bytes(encode_trial_text(char, 'fullwidth'), 'big')
    if 0x8140 <= code < 0x8180:
        return code - 0x8140
    if 0x8240 <= code <= 0x829a:
        return code - 0x8200
    return None


class Layout:
    def __init__(self, module):
        if module.count(MAGIC) != 1:
            raise ValueError('Regenerate letters.h and rebuild nunito.prx for pixel wrapping')
        pos = module.index(MAGIC) + len(MAGIC)
        size = COUNT + STRIDE * STRIDE
        data = memoryview(module)[pos:pos + size].cast('b')
        if len(data) != size or not all(0 < n <= 24 for n in data[:COUNT]):
            raise ValueError('Invalid Nunito metrics')
        self.widths = {' ': 9}
        for c in string.printable[:94]:
            i = index(c)
            self.widths[c] = data[i] if i is not None else 15
        offsets = {c: index(c) - (BASE - 0x8200) for c in GLYPHS}
        self.kern = {(a, b): data[COUNT + i * STRIDE + j]
                     for a, i in offsets.items() for b, j in offsets.items()}

    def width(self, text):
        return (sum(self.widths[c] for c in text)
                + sum(self.kern.get(pair, 0) for pair in zip(text, text[1:])))

    def wrap(self, paragraph):
        if not paragraph.strip() or any(c not in self.widths and c != '\n' for c in paragraph):
            raise ValueError('Expected printable English text')
        lines = []
        for part in paragraph.split('\n'):
            line, used = '', 0
            for word in part.split():
                width = self.width(word)
                if width > LIMIT:
                    raise ValueError('Word exceeds dialogue width')
                if line and used + self.widths[' '] + width > LIMIT:
                    lines.append(line)
                    line, used = '', 0
                if line:
                    used += self.widths[' ']
                    line += ' '
                line += word
                used += width
            lines.append(line)
        return lines


def pack(widths, kern):
    data = bytearray([15] * COUNT + [0] * (STRIDE * STRIDE))
    for c in string.punctuation:
        i = index(c)
        if i is not None:
            data[i] = metrics(c)[0]
    for c, width in widths.items():
        data[index(c)] = width
    for (a, b), delta in kern.items():
        i, j = (index(c) - (BASE - 0x8200) for c in (a, b))
        data[COUNT + i * STRIDE + j] = delta & 255
    return MAGIC + data
