#!/usr/bin/env python3
"""Build an isolated PSP typography comparison using existing script tags."""
import argparse
import hashlib
import json
from pathlib import Path

from iso_rebuild import build_iso
from kud_text import Iso, SCRIPT_DIR, dialogue_records, encode_trial_text, save_new_json
from psb import rebuild

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SCRIPT_DIR + '/seen2718.psb'
SAMPLE = ('HAMBURGEFONTS', 'iiii WWWW mmmm', "Agjpqy 0123 '!?")
CASES = (
    ('fullwidth', 85),
    ('ascii', 85),
    ('fullwidth', 100),
    ('ascii', 100),
    ('ascii-space', 85),
    ('fullwidth', 85),
)


def encode_sample(mode, scale):
    if mode not in ('ascii', 'fullwidth', 'ascii-space') or scale not in (85, 100):
        raise ValueError('Unsupported probe case')
    lines = [encode_trial_text(line, 'ascii' if mode == 'ascii' else 'fullwidth')
             for line in SAMPLE]
    if mode == 'ascii-space':
        lines = [line.replace(b'\x81\x40', b' ') for line in lines]
    raw = b'[enter]'.join(lines)
    if scale == 85:
        raw = b'[scale=85,85]' + raw + b'[/scale]'
    # Match the current opening builder's conservative string guard.
    if len(raw) > 251:
        raise ValueError('Probe exceeds string compatibility guard')
    return raw


def prepare(source, expected_hash):
    if hashlib.sha256(source).hexdigest() != expected_hash:
        raise ValueError('Source script hash mismatch')
    records = list(dialogue_records(source))
    edits = {}
    cases = []
    for line_id, (mode, scale) in enumerate(CASES):
        matches = [row for row in records if row['line_id'] == line_id]
        if len(matches) != 1:
            raise ValueError('Missing or duplicate probe message')
        row = matches[0]
        if '[' in row['source'] or any(ord(c) < 32 for c in row['source']):
            raise ValueError('Probe requires plain source messages')
        raw = encode_sample(mode, scale)
        edits[row['offset']] = raw
        cases.append({'id': f'seen2718:{line_id}', 'mode': mode,
                      'scale': scale, 'lines': list(SAMPLE), 'bytes': len(raw)})
    result, relocation = rebuild(source, edits)
    return result, {'format': 1, 'purpose': 'typography comparison, not a translation build',
                    'path': SCRIPT, 'source_sha256': expected_hash,
                    'output_sha256': hashlib.sha256(result).hexdigest(),
                    'cases': cases, 'relocation': relocation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso')
    parser.add_argument('--output', type=Path, help='Build a separate ISO; omit to validate only')
    parser.add_argument('--report', type=Path, help='Write a new JSON report')
    args = parser.parse_args()
    if args.report and args.report.exists():
        parser.error('Report already exists')
    metadata = json.loads((ROOT / 'localization/technical/seen2718.psb.json').read_text())
    with Iso(args.iso) as iso:
        entry = iso.find(SCRIPT)
        source = iso.read(entry['offset'], entry['size'])
    result, report = prepare(source, metadata['source_sha256'])
    if args.output:
        report['iso'] = build_iso(args.iso, args.output, {SCRIPT: result})
    if args.report:
        save_new_json(args.report, report)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
