#!/usr/bin/env python3
"""Decode every image candidate and create local review sheets and a report."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from inspect_tblpak import ROOT, inspect
from kud_text import Iso
from pt2_image import decode, png_bytes

CELL = 96
COLS = 8
PER_SHEET = 96


def thumbnail(width, height, rgba):
    out = bytearray(b'\x50\x50\x50\xff' * CELL * CELL)
    scale = min((CELL - 4) / width, (CELL - 4) / height)
    for y in range(max(1, int(height * scale))):
        for x in range(max(1, int(width * scale))):
            src = (min(height - 1, int(y / scale)) * width + min(width - 1, int(x / scale))) * 4
            r, g, b, a = rgba[src:src + 4]
            dst = ((y + 2) * CELL + x + 2) * 4
            out[dst:dst + 4] = bytes(((r * a + 80 * (255 - a)) // 255,
                                     (g * a + 80 * (255 - a)) // 255,
                                     (b * a + 80 * (255 - a)) // 255, 255))
    return out


def audit(iso_path, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    inventory = inspect(iso_path)
    decoded, failures, thumbs = [], [], []
    with Iso(iso_path) as iso:
        pak = iso.find('PSP_GAME/USRDIR/image00.pak')
        for item in inventory['assets']:
            if item['kind_hint'] not in ('PT2 header match', 'image-like header'):
                continue
            data = iso.read(pak['offset'] + item['offset'], item['size'])
            row = {'id': item['id'], 'source_sha256': hashlib.sha256(data).hexdigest(),
                   'bytes': len(data), 'version': int.from_bytes(data[:2], 'little'),
                   'mode': data[10]}
            try:
                w, h, rgba = decode(data)
            except ValueError as error:
                failures.append({**row, 'error': str(error)})
                continue
            index = len(decoded)
            row.update(width=w, height=h, sheet=index // PER_SHEET + 1,
                       row=(index % PER_SHEET) // COLS + 1, column=index % COLS + 1)
            decoded.append(row)
            thumbs.append(thumbnail(w, h, rgba))
    for first in range(0, len(thumbs), PER_SHEET):
        batch = thumbs[first:first + PER_SHEET]
        sheet_width = COLS * CELL
        sheet_height = ((len(batch) + COLS - 1) // COLS) * CELL
        pixels = bytearray(b'\x50\x50\x50\xff' * sheet_width * sheet_height)
        for index, thumb in enumerate(batch):
            x, y = (index % COLS) * CELL, (index // COLS) * CELL
            for dy in range(CELL):
                start = ((y + dy) * sheet_width + x) * 4
                pixels[start:start + CELL * 4] = thumb[dy * CELL * 4:(dy + 1) * CELL * 4]
        path = destination / f'sheet-{first // PER_SHEET + 1:02}.png'
        with path.open('xb') as handle:
            handle.write(png_bytes(sheet_width, sheet_height, pixels))
    report = {'scope': 'All image.tbl entries with the four recognized image signatures',
              'candidate_count': len(decoded) + len(failures), 'decoded_count': len(decoded),
              'failure_count': len(failures),
              'failure_reasons': dict(Counter(row['error'] for row in failures)),
              'decoded': decoded, 'failures': failures,
              'note': 'Structural decoding success is not proof of pixel accuracy or absence of fonts.'}
    with (destination / 'report.json').open('x') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n')
    return {key: report[key] for key in ('candidate_count', 'decoded_count', 'failure_count', 'failure_reasons')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso')
    parser.add_argument('--output', type=Path, required=True, help='New local directory for review sheets')
    args = parser.parse_args()
    print(json.dumps(audit(args.iso, args.output), indent=2))


if __name__ == '__main__':
    main()
