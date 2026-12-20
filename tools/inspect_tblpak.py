#!/usr/bin/env python3
"""Read the game's image archive index and summarize asset signatures."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from kud_text import Iso

ROOT = Path(__file__).resolve().parents[1]


def describe_header(raw):
    """Conservative signature hints, not proof of an asset's runtime purpose."""
    signature = raw[:4].hex()
    if signature in ('02012804', '02016800', '00011804', '01011804') and len(raw) >= 8:
        width, height = struct.unpack_from('<HH', raw, 4)
        return {'kind_hint': 'PT2 header match' if signature == '02012804' else 'image-like header',
                'candidate_width': width, 'candidate_height': height}
    if raw.startswith(b'RIFF'):
        return {'kind_hint': 'RIFF container'}
    if raw.startswith(b'VAGp'):
        return {'kind_hint': 'VAG audio'}
    return {'kind_hint': 'unknown' if raw else 'empty'}


def parse_table(data):
    if len(data) < 32:
        raise ValueError('Truncated table')
    magic, header_size, count, block_size = struct.unpack_from('<HHIH', data)
    if magic != 0x150 or header_size != 32 or block_size != 2048:
        raise ValueError('Unsupported table variant')
    if len(data) != header_size + (count * 77 + 7) // 8:
        raise ValueError('Table length mismatch')

    def bits(start, width):
        end = (start + width + 7) // 8
        value = int.from_bytes(data[start // 8:end], 'big')
        return (value >> (end * 8 - start - width)) & ((1 << width) - 1)

    entries = []
    for index in range(count):
        start = header_size * 8 + index * 77
        entries.append({'id': f'{bits(start, 28):07x}',
                        'package': bits(start + 28, 4),
                        'offset': bits(start + 32, 20) * block_size,
                        'size': bits(start + 52, 25)})
    return data[16:20], entries


def inspect(iso_path):
    with Iso(iso_path) as iso:
        table = iso.find('PSP_GAME/USRDIR/image.tbl')
        package_id, entries = parse_table(iso.read(table['offset'], table['size']))
        pak = iso.find('PSP_GAME/USRDIR/image00.pak')
        if iso.read(pak['offset'], 8) != b'\x44\x01\x10\x00' + package_id:
            raise ValueError('PAK header or package ID mismatch')
        counts = Counter()
        for row in entries:
            if row['package'] != 0 or row['offset'] < 2048 or row['offset'] + row['size'] > pak['size']:
                raise ValueError('Invalid or unsupported asset extent')
            raw = iso.read(pak['offset'] + row['offset'], min(row['size'], 32))
            signature = raw[:4].hex() if raw else 'empty'
            row['header_hex'] = raw.hex()
            row.update(describe_header(raw))
            counts[signature] += 1
        end = 2048
        for row in sorted(entries, key=lambda item: item['offset']):
            if not row['size']:
                continue
            if row['offset'] < end:
                raise ValueError('Overlapping asset extents')
            end = row['offset'] + row['size']
    return {'entries': len(entries), 'signatures': dict(counts),
            'kind_hints': dict(Counter(row['kind_hint'] for row in entries)), 'assets': entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso')
    parser.add_argument('--details', action='store_true', help='Include each asset ID, extent and header')
    args = parser.parse_args()
    report = inspect(args.iso)
    if not args.details:
        del report['assets']
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
