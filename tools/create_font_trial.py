#!/usr/bin/env python3
"""Generate an independent full-width trial after observed ASCII overlap on PSP."""
import hashlib
from pathlib import Path

from kud_text import Iso, SCRIPT_DIR, dialogue_records, encode_trial_text, save_new_json

ROOT = Path(__file__).resolve().parents[1]
# Deliberately shortened layout probes, not final editorial translations.
TRANSLATIONS = {
    0: 'Heart racing.',
    1: 'Too tense to feel myself.',
    2: 'Not just me, surely.',
    3: 'Well... come in.',
    4: 'She lets me in',
    5: 'So quiet at night.',
    6: 'The hush makes us aware of each other.',
    7: 'Us, alone.',
    8: 'I gulp, then...',
    9: 'Wafu!',
    10: 'Lights out',
}


def main():
    iso_path = ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso'
    script_path = SCRIPT_DIR + '/seen2718.psb'
    with Iso(iso_path) as iso:
        entry = iso.find(script_path)
        data = iso.read(entry['offset'], entry['size'])
    document = {'format': 1, 'path': script_path,
                'source_sha256': hashlib.sha256(data).hexdigest(),
                'records': list(dialogue_records(data))}
    selected = []
    for row in document['records']:
        if row['line_id'] not in TRANSLATIONS:
            continue
        row['translation'] = TRANSLATIONS[row['line_id']]
        encoded = encode_trial_text(row['translation'], 'fullwidth')
        if len(encoded) > row['byte_budget'] or row['byte_budget'] % 2:
            raise ValueError(f'Line {row["line_id"]} does not fit a full-width slot')
        # Full-width Kud/Riki do not fit the original four-byte name slots.
        # Preserve source names rather than truncate or overwrite neighbouring data.
        row['speaker_translation'] = ''
        selected.append(row)
    if len(selected) != len(TRANSLATIONS):
        raise ValueError('Font trial messages missing')
    document['records'] = selected
    document['text_mode'] = 'fullwidth'
    save_new_json(ROOT / 'font-trial/seen2718.psb.json', document)
    print(f'Created full-width trial with {len(selected)} messages; speaker names unchanged.')


if __name__ == '__main__':
    main()
