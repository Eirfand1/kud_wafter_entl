"""Generate the ULJM06264 v1.03 CWCheat spacing mod for the English opening."""
import argparse
from pathlib import Path
import struct

from kud_text import encode_trial_text

BASE = 0x08800000
HOOK = 0x0887F6D0
PUNCT_HOOK = 0x0887F6B0
CODE = 0x08801000
TABLE = CODE + 0x100

# Advance in PSP pixels for a 15x15 quad. Unlisted glyphs keep their cell.
WIDTHS = {
    **dict.fromkeys('abcdefghknopqsuvxyz', 13),
    **dict.fromkeys('frt', 10), **dict.fromkeys('il', 6),
    'j': 9, 'm': 16, 'w': 15, 'I': 7, 'J': 13, 'M': 16, 'W': 17,
    "'": 6, '!': 8, ':': 8, '?': 13, '1': 11,
    '(': 10, ')': 10, '-': 13, ',': 5, '.': 5,
}
# JIS punctuation is not always centered in the cell.
# Commas and periods start at pixel 1. Trim only their trailing gap.
BEARINGS = {"'": 0, '(': -6, ')': 0, ',': 0, '.': 0}


def metrics(char):
    width = WIDTHS.get(char, 15)
    return width, BEARINGS.get(char, (width - 15) // 2)


def table(overrides=None, *, cell=15):
    # Two CP932 ranges, 8140..817F and 8240..829A, padded to a word.
    data = bytearray(0x9C * 2)
    entries = {char: metrics(char) for char in WIDTHS} if cell == 15 else {}
    entries.update(overrides or {})
    for char, (width, dx) in entries.items():
        code = int.from_bytes(encode_trial_text(char, 'fullwidth'), 'big')
        if 0x8140 <= code < 0x8180:
            index = code - 0x8140
        elif 0x8240 <= code <= 0x829A:
            index = code - 0x8240 + 0x40
        else:
            raise ValueError(f'Unsupported spacing key: {char}')
        struct.pack_into('bb', data, index * 2, width - cell, dx)
    return data


def jump(address):
    return 0x08000000 | (address >> 2)


def routine(cell=15):
    # Allegrex. t0 = record; t1 = X. Delay slot loads the record width.
    # Use v0 as scratch (dead in this loop); reload t3 on every exit.
    return [
        0x24020000 | cell,  # 00 li v0,cell
        0x1562001A,  # 01 bne   t3,v0,original
        0x8D0B0010,  # 02 lw    t3,0x10(t0)
        0x15620018,  # 03 bne   t3,v0,original
        0x950B0024,  # 04 lhu   t3,0x24(t0)
        0x34028140,  # 05 ori   v0,zero,0x8140
        0x01625823,  # 06 subu  t3,t3,v0
        0x2D620040,  # 07 sltiu v0,t3,0x40
        0x14400006,  # 08 bnez  v0,lookup
        0x00000000,  # 09 nop
        0x00000000,  # 10 nop
        0x256BFF00,  # 11 addiu t3,t3,-256
        0x2D62005B,  # 12 sltiu v0,t3,0x5b
        0x1040000E,  # 13 beqz  v0,original
        0x256B0040,  # 14 addiu t3,t3,0x40
        0x000B5840,  # 15 lookup: sll t3,t3,1
        0x3C020000 | (TABLE >> 16),  # lui v0,hi(table)
        0x01625821,  # 17 addu  t3,t3,v0
        0x81620000 | ((TABLE + 1) & 0xffff),  # lb v0,lo(table+1)(t3)
        0x816B0000 | (TABLE & 0xffff),  # lb t3,lo(table)(t3)
        0x01224821,  # 20 addu  t1,t1,v0
        0x85020026,  # 21 lh    v0,0x26(t0)
        0x01625821,  # 22 addu  t3,t3,v0
        # A 15px cell followed by one ASCII space has a 22px advance.
        0x38420016,  # 23 xori  v0,v0,22
        0x2C420001,  # 24 sltiu v0,v0,1
        0x00021040 if cell == 15 else 0x00001021,  # 25 double bonus; names already use 9px
        0x10000002,  # 26 b     store
        0x01625821,  # 27 addu  t3,t3,v0
        0x850B0026,  # 28 original: lh t3,0x26(t0)
        jump(HOOK + 8),  # 29 store: j 0887f6d8
        0xAD090004,  # sw t1,4(t0)
    ]


def punctuation():
    # The flag-0x80 path uses 7px for bare punctuation and 22px before
    # a space. Only adjust full-width commas and periods at dialogue scale.
    return [
        0x850B0026,  # 00 lh t3,0x26(t0)
        0x8D02000C,  # 01 lw v0,0xc(t0)
        0x3842000F,  # 02 xori v0,v0,15
        0x1440000E,  # 03 bnez v0,return
        0x8D020010,  # 04 lw v0,0x10(t0)
        0x3842000F,  # 05 xori v0,v0,15
        0x1440000B,  # 06 bnez v0,return
        0x95020024,  # 07 lhu v0,0x24(t0)
        0x24427EBD,  # 08 addiu v0,v0,0x7ebd
        0x3042FFFF,  # 09 andi v0,v0,0xffff
        0x2C420002,  # 10 sltiu v0,v0,2
        0x10400006,  # 11 beqz v0,return
        0x39620007,  # 12 xori v0,t3,7
        0x50400004,  # 13 beqzl v0,return
        0x240B0005,  # 14 li t3,5
        0x39620016,  # 15 xori v0,t3,22
        0x50400001,  # 16 beqzl v0,return
        0x240B000E,  # 17 li t3,14
        jump(PUNCT_HOOK + 8),
        0xAD090004,  # sw t1,4(t0)
    ]


def cheat(overrides=None):
    writes = []
    for address, words in [(CODE, routine() + punctuation()), (TABLE, [v for v, in struct.iter_unpack('<I', table(overrides))]),
                           (PUNCT_HOOK, [jump(CODE + 4 * len(routine())), 0]),
                           (HOOK + 4, [0x8D0B000C]), (HOOK, [jump(CODE)])]:
        writes.extend((0x20000000 + address - BASE + i * 4, word)
                      for i, word in enumerate(words))
    # Match both original instructions and unused start of the scratch area.
    # Once installed, the first check skips the entire block on later frames.
    for address, value in reversed([(HOOK, 0x850B0026), (HOOK + 4, 0xAD090004),
                                    (PUNCT_HOOK, 0x850B0026), (PUNCT_HOOK + 4, 0xAD090004),
                                    (CODE, 0), (TABLE, 0)]):
        for shift in (16, 0):
            if len(writes) > 0xff:
                raise ValueError('CWCheat conditional block too long')
            writes.insert(0, (0xE0000000 | len(writes) << 16 | ((value >> shift) & 0xffff),
                              address - BASE + shift // 8))
    return ('_S ULJM-06264\n_G Kud Wafter Converted Edition\n'
            '_C1 English spacing v1.03 - 85 percent\n'
            + ''.join(f'_L 0x{a:08X} 0x{v:08X}\n' for a, v in writes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', encoding='ascii') as stream:
        stream.write(cheat())
