#!/usr/bin/env python3
"""Create a deliberately small English font/layout trial, not a full translation."""
import json
from pathlib import Path

from kud_text import save_new_json

ROOT = Path(__file__).resolve().parents[1]
TRANSLATIONS = {
    0: 'My heart was pounding.',
    1: 'I was so tense, my body hardly felt like my own.',
    2: "But surely I wasn't the only one.",
    3: '"W-well... p-please, come in."',
    4: 'She opens up, invites me in.',
    5: 'At night, the room feels oddly quiet.',
    6: 'When the door closes, the silence deepens. We are all too aware of each other.',
    7: 'Just the two of us, alone.',
    8: 'Just as I swallow nervously--',
    9: '"Waf!"',
    10: 'The lights go out.',
    22: '"Mmm..."',
    23: 'Sunlight and a faint, odd sound wake me.',
    24: 'I check my phone.',
    25: '"...Um..."',
    26: "It's... 7:30!",
    27: '"I overslept!"',
    28: 'I bolt upright.',
    29: 'I recheck my phone.',
    30: 'There are messages from Kud.',
    31: "'Good morning! (>w<)/'",
    32: "'Good morning...? (>w<)/'",
    33: "'Good morning, Riki? (>w<)'",
    34: "'...Riki...'",
    35: 'Aaaah!',
    36: '"Sorry, I just woke up."',
    37: 'Send.',
    38: 'My phone rings at once.',
    39: '"Morning, Kud."',
}


def main():
    source = ROOT / 'translations/source/seen2718.psb.json'
    document = json.loads(source.read_text(encoding='utf-8'))
    selected = []
    for row in document['records']:
        if row['line_id'] not in TRANSLATIONS:
            continue
        row['translation'] = TRANSLATIONS[row['line_id']]
        if len(row['translation'].encode('ascii')) > row['byte_budget']:
            raise ValueError(f'Line {row["line_id"]} exceeds its byte budget')
        row['speaker_translation'] = {'クド': 'Kud', '理樹': 'Riki'}.get(row['speaker'], '')
        selected.append(row)
    if len(selected) != len(TRANSLATIONS):
        raise ValueError('Trial lines missing from source export')
    document['records'] = selected
    save_new_json(ROOT / 'translations/trial/seen2718.psb.json', document)
    print(f'Created trial with {len(selected)} translated messages.')


if __name__ == '__main__':
    main()
