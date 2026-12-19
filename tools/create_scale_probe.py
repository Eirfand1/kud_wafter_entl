#!/usr/bin/env python3
"""Isolated 85% text scale probe, using a tag observed in the original game."""
import hashlib
from pathlib import Path

from kud_text import Iso, SCRIPT_DIR, dialogue_records, replacement_bytes, save_new_json

ROOT = Path(__file__).resolve().parents[1]


def main():
    iso_path = ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso'
    target = SCRIPT_DIR + '/seen2718.psb'
    with Iso(iso_path) as iso:
        sample = iso.find(SCRIPT_DIR + '/seen7002.psb')
        sample_data = iso.read(sample['offset'], sample['size'])
        if b'[scale=85,85]' not in sample_data or b'[/scale]' not in sample_data:
            raise ValueError('Expected native scale-tag example missing')
        entry = iso.find(target)
        data = iso.read(entry['offset'], entry['size'])
    # Other messages remain Japanese, so the test clearly isolates one variable.
    row = next(record for record in dialogue_records(data) if record['line_id'] == 6)
    row['translation'] = 'The silence grows awkward.'
    replacement_bytes(data, row['offset'], row['source'], row['translation'], 'fullwidth', 85)
    document = {'format': 1, 'path': target,
                'source_sha256': hashlib.sha256(data).hexdigest(),
                'text_mode': 'fullwidth', 'font_scale': 85, 'records': [row]}
    save_new_json(ROOT / 'scale-probe/seen2718.psb.json', document)
    print('Created one-message 85% scale probe at seen2718:6; all other messages unchanged.')


if __name__ == '__main__':
    main()
