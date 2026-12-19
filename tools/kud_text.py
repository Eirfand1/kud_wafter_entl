#!/usr/bin/env python3
"""Read unencrypted ISO9660 assets; export text and apply fixed-slot test edits.

No executable modification, decryption, pointer relocation, or integrity-field
rewriting is performed. A successful build is NOT proof of PSP compatibility.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct

SECTOR = 2048
SCRIPT_DIR = 'PSP_GAME/USRDIR/SCR'


class Iso:
    def __init__(self, path):
        self.path = Path(path)
        self.handle = self.path.open('rb')
        try:
            pvd = self.read(16 * SECTOR, SECTOR)
            if pvd[:7] != b'\x01CD001\x01':
                raise ValueError('Expected a primary ISO9660 volume descriptor')
            if struct.unpack_from('<H', pvd, 128)[0] != SECTOR:
                raise ValueError('Unsupported logical block size')
            self.root = self.record(pvd[156:190])
        except Exception:
            self.handle.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.handle.close()

    def read(self, offset, size):
        self.handle.seek(offset)
        data = self.handle.read(size)
        if len(data) != size:
            raise ValueError('Truncated ISO or extent')
        return data

    @staticmethod
    def record(data):
        if len(data) < 34 or data[0] < 34 or data[0] > len(data):
            raise ValueError('Invalid directory record')
        extent, size = struct.unpack_from('<I', data, 2)[0], struct.unpack_from('<I', data, 10)[0]
        if extent != struct.unpack_from('>I', data, 6)[0] or size != struct.unpack_from('>I', data, 14)[0]:
            raise ValueError('Inconsistent ISO directory record')
        if data[1] or data[26] or data[27] or data[25] & 0x80:
            raise ValueError('Extended, interleaved, or multi-extent files are unsupported')
        name = data[33:33 + data[32]].decode('ascii')
        return {'name': name.split(';')[0], 'offset': extent * SECTOR,
                'size': size, 'directory': bool(data[25] & 2)}

    def children(self, directory):
        data = self.read(directory['offset'], directory['size'])
        pos = 0
        while pos < len(data):
            size = data[pos]
            if not size:
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            item = self.record(data[pos:pos + size])
            item['record_offset'] = directory['offset'] + pos
            if item['name'] not in ('\x00', '\x01'):
                yield item
            pos += size

    def find(self, path):
        current = self.root
        for part in path.split('/'):
            if not current['directory']:
                raise ValueError('Not a directory: ' + path)
            current = next((entry for entry in self.children(current)
                            if entry['name'] == part), None)
            if current is None:
                raise ValueError('ISO path not found: ' + path)
        return current


def string_at(data, offset):
    if offset < 0 or offset + 7 > len(data) or data[offset] != 0xf0:
        return None
    size = int.from_bytes(data[offset + 1:offset + 3], 'big')
    length = int.from_bytes(data[offset + 4:offset + 6], 'big')
    end = offset + length + 7
    if data[offset + 3] != 2 or size != length + 4 or end > len(data):
        return None
    raw = data[offset + 6:end - 1]
    if data[end - 1] or b'\x00' in raw:
        return None
    try:
        text = raw.decode('cp932')
    except UnicodeDecodeError:
        return None
    return {'offset': offset, 'byte_budget': length, 'text': text, 'end': end}


def dialogue_records(data):
    """Recognize observed message + speaker pairs, not arbitrary binary strings."""
    for marker in re.finditer(rb'\xf1\x00\x04', data):
        offset = marker.start()
        text = string_at(data, offset + 7)
        if text is None:
            continue
        speaker = string_at(data, text['end'])
        if speaker is None:
            continue
        line_id = int.from_bytes(data[offset + 3:offset + 7], 'big')
        # Observed message tail: integer line ID, integer flag, 10 11 12.
        tail = speaker['end']
        expected = b'\xf0\x00\x05\x01' + line_id.to_bytes(4, 'big')
        if data[tail:tail + 8] != expected:
            continue
        if data[tail + 8:tail + 12] != b'\xf0\x00\x05\x01':
            continue
        if data[tail + 16:tail + 19] != b'\x10\x11\x12':
            continue
        yield {'line_id': line_id, 'offset': text['offset'],
               'byte_budget': text['byte_budget'], 'source': text['text'],
               'translation': '', 'speaker_offset': speaker['offset'],
               'speaker': speaker['text'], 'speaker_translation': ''}


def save_new_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write('\n')


def export(iso_path, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    summary = []
    with Iso(iso_path) as iso:
        directory = iso.find(SCRIPT_DIR)
        for entry in sorted(iso.children(directory), key=lambda item: item['name']):
            if entry['directory'] or not entry['name'].endswith('.psb'):
                continue
            data = iso.read(entry['offset'], entry['size'])
            records = list(dialogue_records(data))
            document = {'format': 1, 'path': SCRIPT_DIR + '/' + entry['name'],
                        'source_sha256': hashlib.sha256(data).hexdigest(),
                        'records': records}
            save_new_json(destination / (entry['name'] + '.json'), document)
            summary.append({'file': entry['name'], 'messages': len(records),
                            'characters': sum(len(row['source']) for row in records),
                            'speakers': sorted({row['speaker'] for row in records if row['speaker']})})
    save_new_json(destination / 'summary.json', summary)
    print(json.dumps({'scripts': len(summary), 'messages': sum(x['messages'] for x in summary),
                      'characters': sum(x['characters'] for x in summary)}, indent=2))


def encode_trial_text(translation, mode='ascii'):
    if not translation or any(ord(char) < 32 or ord(char) > 126 for char in translation):
        raise ValueError('Trial input accepts nonempty printable ASCII only')
    if mode == 'ascii':
        return translation.encode('ascii')
    if mode == 'fullwidth':
        # U+FF07/U+FF02 encode to CP932 vendor extensions EEFB/EEFC.
        # The PSP screenshot showed the apostrophe using the wrong glyph.
        # Prefer the standard JIS punctuation cells instead.
        punctuation = {"'": '\u2019', '"': '\u201d'}
        text = ''.join('\u3000' if char == ' ' else punctuation.get(char, chr(ord(char) + 0xfee0))
                       for char in translation)
        return text.encode('cp932')
    raise ValueError('Unsupported text mode: ' + str(mode))


def replacement_bytes(source, offset, original, translation, mode='ascii', font_scale=100):
    record = string_at(source, offset)
    if record is None or record['text'] != original:
        raise ValueError(f'Source mismatch at {offset:#x}')
    if re.search(r'\[[^\]\r\n]+\]', original) or any(ord(char) < 32 for char in original):
        raise ValueError('Source contains inline tags/control characters; preserve them until tag-aware compilation is implemented')
    if type(font_scale) is not int or font_scale not in (85, 100):
        raise ValueError('Only observed 85-percent scale or unchanged 100-percent scale is supported')
    encoded = encode_trial_text(translation, mode)
    if font_scale == 85:
        if mode != 'fullwidth':
            raise ValueError('Font scale probe requires fullwidth text')
        # Exact syntax observed in unmodified seen7002.psb. Not an executable patch.
        encoded = b'[scale=85,85]' + encoded + b'[/scale]'
    if len(encoded) > record['byte_budget']:
        raise ValueError(f'Text exceeds fixed byte budget at {offset:#x}: '
                         f'{len(encoded)} > {record["byte_budget"]}')
    remaining = record['byte_budget'] - len(encoded)
    if mode == 'fullwidth':
        if remaining % 2 and font_scale == 100:
            raise ValueError('Full-width trial requires an even-sized string slot')
        # The scale tags have odd byte length. A final ASCII space, outside
        # the closed scale tag, keeps the slot size exact without a half glyph.
        return encoded + '\u3000'.encode('cp932') * (remaining // 2) + b' ' * (remaining % 2)
    return encoded + b' ' * remaining


def prepare_changes(iso, documents):
    changes = []
    seen = set()
    for document in documents:
        path = document['path']
        mode = document.get('text_mode', 'ascii')
        scale = document.get('font_scale', 100)
        if type(scale) is not int or scale not in (85, 100):
            raise ValueError('Unsupported font scale')
        if mode not in ('ascii', 'fullwidth'):
            raise ValueError('Unsupported text mode')
        if document.get('format') != 1 or not path.startswith(SCRIPT_DIR + '/') or not path.endswith('.psb'):
            raise ValueError('Unsupported translation document')
        entry = iso.find(path)
        source = iso.read(entry['offset'], entry['size'])
        if hashlib.sha256(source).hexdigest() != document['source_sha256']:
            raise ValueError('Source script hash mismatch: ' + path)
        valid = {row['offset']: row for row in dialogue_records(source)}
        for row in document['records']:
            if row['offset'] not in valid:
                raise ValueError('Not a recognized message')
            observed = valid[row['offset']]
            for field in ('offset', 'source', 'speaker_offset', 'speaker'):
                if row[field] != observed[field]:
                    raise ValueError('Message metadata mismatch: ' + field)
            for offset, original, translated in (
                (row['offset'], row['source'], row.get('translation')),
                (row['speaker_offset'], row['speaker'], row.get('speaker_translation')),
            ):
                if not translated:
                    continue
                payload = replacement_bytes(source, offset, original, translated, mode,
                                            scale if offset == row['offset'] else 100)
                absolute = entry['offset'] + offset + 6
                span = set(range(absolute, absolute + len(payload)))
                if seen & span:
                    raise ValueError('Overlapping edits')
                seen.update(span)
                changes.append((absolute, payload))
    if not changes:
        raise ValueError('No translations to apply')
    return sorted(changes)


def build(iso_path, translation_paths, output):
    documents = [json.loads(Path(path).read_text(encoding='utf-8')) for path in translation_paths]
    with Iso(iso_path) as iso:
        changes = prepare_changes(iso, documents)
    write_patched_iso(iso_path, changes, output)


def write_patched_iso(iso_path, changes, output):
    print(f'Validated {len(changes)} fixed-size text edits.')
    if output is None:
        print('Validation only. Use --output to create a separate experimental ISO.')
        return
    output = Path(output)
    if output.resolve() == Path(iso_path).resolve():
        raise ValueError('Refusing to overwrite the original ISO')
    if shutil.disk_usage(output.parent).free < Path(iso_path).stat().st_size + 64 * 1024 * 1024:
        raise ValueError('Insufficient free space for a separate ISO and safety margin')
    with Path(iso_path).open('rb') as src, output.open('xb') as dst:
        shutil.copyfileobj(src, dst, 8 * 1024 * 1024)
        for offset, payload in changes:
            dst.seek(offset)
            dst.write(payload)
        dst.flush()
        os.fsync(dst.fileno())
    verify_changes(iso_path, output, changes)
    print(f'Created {output}. Byte audit passed; PSP runtime testing is still required.')


def verify_changes(original, patched, changes):
    """Ensure every output byte equals the input except the approved text slots."""
    if Path(original).stat().st_size != Path(patched).stat().st_size:
        raise ValueError('Output size changed')
    with Path(original).open('rb') as src, Path(patched).open('rb') as dst:
        position = 0
        for offset, payload in [*changes, (Path(original).stat().st_size, b'')]:
            remaining = offset - position
            while remaining:
                length = min(remaining, 8 * 1024 * 1024)
                if src.read(length) != dst.read(length):
                    raise ValueError('Unexpected change outside text slots')
                remaining -= length
            if dst.read(len(payload)) != payload:
                raise ValueError('Patched text verification failed')
            src.seek(len(payload), 1)
            position = offset + len(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    exp = sub.add_parser('export')
    exp.add_argument('iso')
    exp.add_argument('directory')
    patch = sub.add_parser('build')
    patch.add_argument('iso')
    patch.add_argument('translations', nargs='+')
    patch.add_argument('--output')
    args = parser.parse_args()
    try:
        if args.command == 'export':
            export(args.iso, args.directory)
        else:
            build(args.iso, args.translations, args.output)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
