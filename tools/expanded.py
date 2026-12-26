#!/usr/bin/env python3
"""Experimental full-width/85% translation compiler with growing script records.

This is separate from the known fixed-slot builder until PSP runtime checks pass.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile

from iso_rebuild import build_iso
from kud_text import Iso, encode_trial_text, save_new_json
from localize import (index_messages, load_json, read_characters, read_settings,
                      source_manifest, wrap_text)
from psb import parse, rebuild

TAG = re.compile(r'(\[[^\]\r\n]+\])')
SUPPORTED = {'[cut]', '[enter]'}
# Compatibility guard, NOT a proven engine buffer limit. Keep both inline
# length fields below 256 after the first >255-byte message returned to title.
MAX_STRING_BYTES = 251
AUTO_CAPTION = 'Review automatic display caption against full draft.'


def encode_display_text(text):
    """Probe 4 profile: full-width Latin/JIS punctuation with ASCII spaces."""
    return encode_trial_text(text, 'fullwidth').replace(b'\x81\x40', b' ')


def compile_text(original, translated, columns=32, lines_per_page=3, paginate=False, *, layout=None):
    if paginate:
        raise ValueError('Automatic pagination disabled after PSP return-to-title report; use an explicit display_translation instead')
    if not isinstance(translated, str) or not translated.strip():
        raise ValueError('Empty/non-string translation')
    original_tags = TAG.findall(original)
    translated_tags = TAG.findall(translated)
    if original_tags != translated_tags:
        raise ValueError('Original inline tag sequence must be preserved in the draft')
    if any(tag not in SUPPORTED for tag in original_tags):
        raise ValueError('Only native cut/enter tags are supported by this experimental compiler')
    if any(ord(char) < 32 for char in original):
        raise ValueError('Source control characters require manual analysis')
    pages = []
    for segment in translated.split('[cut]'):
        # Keep source cut/enter boundaries. New line/page boundaries are emitted
        # using observed engine tags, not spaces or invented script opcodes.
        paragraph = segment.replace('[enter]', '\n')
        lines = layout.wrap(paragraph) if layout else wrap_text(paragraph, columns, 10000)[1]
        if len(lines) > lines_per_page:
            raise ValueError('Text exceeds screen capacity; provide a reviewed display_translation (automatic pagination is disabled)')
        pages.append(lines)
    encoded_pages = []
    for lines in pages:
        body = b'[enter]'.join(encode_display_text(line) if line else b'' for line in lines)
        encoded_pages.append(b'[scale=85,85]' + body + b'[/scale]')
    encoded = b'[cut]'.join(encoded_pages)
    if encoded.count(b'[cut]') != original.count('[cut]'):
        raise ValueError('Refusing to introduce an extra cut tag')
    if len(encoded) > MAX_STRING_BYTES:
        raise ValueError(f'Encoded string exceeds temporary {MAX_STRING_BYTES}-byte compatibility guard: {len(encoded)}')
    return encoded, pages


def compile_story_text(original, translated, columns=32, lines_per_page=3, paginate=False, *, layout=None):
    """Handle the extra native formatting found beyond the opening."""
    if paginate or TAG.findall(original) != TAG.findall(translated):
        raise ValueError('Story drafts must preserve the source tags and pages')
    if original.endswith('\r'):
        if not translated.endswith('\r'):
            raise ValueError('Missing trailing CR')
        data, pages = compile_text(original[:-1], translated[:-1], columns, lines_per_page, layout=layout)
        if len(data) + 1 > MAX_STRING_BYTES:
            raise ValueError('Trailing CR exceeds string guard')
        return data + b'\r', pages
    if '[scale=85,85]' in original:
        if not re.fullmatch(r'「\[scale=85,85\][^\[\]]+\[/scale\]」', original):
            raise ValueError('Unexpected scale context')
        match = re.fullmatch(r'\[scale=85,85\]([^\[\]]+)\[/scale\]', translated)
        if not match:
            raise ValueError('Expected one scaled paragraph')
        return compile_text('text', match[1], columns, lines_per_page, layout=layout)
    if '[center]' not in original:
        return compile_text(original, translated, columns, lines_per_page, paginate, layout=layout)
    pages, encoded = [], []
    for page in translated.split('[cut]'):
        lines, body = [], []
        for line in page.split('[enter]'):
            if not line and not lines and pages:
                lines.append('')
                body.append(b'')
                continue
            match = re.fullmatch(r'\[center\]([^\[\]]+)\[/center\]', line)
            if not match or len(match[1]) > columns:
                raise ValueError('Invalid centered line or line too long')
            lines.append(match[1])
            body.append(b'[center]' + encode_display_text(match[1]) + b'[/center]')
        if len(lines) > lines_per_page:
            raise ValueError('Too many centered lines')
        pages.append(lines)
        encoded.append(b'[scale=85,85]' + b'[enter]'.join(body) + b'[/scale]')
    data = b'[cut]'.join(encoded)
    if len(data) > MAX_STRING_BYTES:
        raise ValueError('Centered text exceeds string guard')
    return data, pages


def caption(original, text):
    """Generate the fixed-column fallback used by the machine draft importer."""
    try:
        compile_story_text(original, text)
        return text
    except ValueError:
        pass
    parts = TAG.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r'\S{33,}', lambda m: m[0][:29] + '...', parts[i])
    while True:
        candidate = ''.join(parts)
        try:
            compile_story_text(original, candidate)
            return candidate
        except ValueError:
            index = max(range(0, len(parts), 2), key=lambda n: len(parts[n].split()))
            words = parts[index].split()
            if len(words) < 2:
                raise ValueError(f'Cannot fit caption: {original!r}')
            parts[index] = ' '.join(words[:-1]).rstrip(' ,.!?;:') + '...'


def can_restore(row, layout):
    """Only bypass an untouched automatic caption when the whole draft fits."""
    if (layout is None or not row or not row.get('display_translation')
            or row.get('status') != 'machine-draft' or row.get('notes') != AUTO_CAPTION):
        return False
    try:
        compile_story_text(row['original'], row['translation'], layout=layout)
        return caption(row['original'], row['translation']) == row['display_translation']
    except ValueError:
        return False


def compile_project(iso_path, project, drafts=(), name_map=None, columns=32, lines_per_page=3, paginate=False,
                    story=False, layout=None):
    if paginate:
        raise ValueError('Automatic pagination disabled after PSP return-to-title report; remove --paginate')
    project = Path(project)
    config = read_settings(project)
    glossary = read_characters(project)
    expected_files = {name + '.json' for name in config['scripts']}
    for directory in ('messages', 'technical'):
        extra = {path.name for path in (project / directory).glob('*.json')} - expected_files
        if extra:
            raise ValueError('Unlisted project files: ' + ', '.join(sorted(extra)))
    if type(columns) is not int or not 1 <= columns <= 80:
        raise ValueError('Columns must be from 1 to 80')
    if type(lines_per_page) is not int or not 1 <= lines_per_page <= 10:
        raise ValueError('Lines per page must be from 1 to 10')
    names = dict(name_map or {})
    extras = load_json(project / 'story-extras.json') if story else {}
    used_extras = set()
    for original, translated in names.items():
        if not isinstance(original, str) or not original or not isinstance(translated, str):
            raise ValueError('Name map must contain original-to-English string pairs')
        encode_trial_text(translated, 'fullwidth')
    overlays = {}
    for draft_path in drafts:
        draft = load_json(draft_path)
        if draft.get('format') != 1 or draft.get('script') not in config['scripts']:
            raise ValueError('Unsupported/unlisted draft')
        key = draft['script']
        if key not in overlays:
            overlays[key] = []
        overlays[key].append(draft)
    rebuilt_files = {}
    errors = []
    reports = []
    previews = []
    totals = Counter(messages=0, translated=0, name_edits=0, added_pages=0, caption_overrides=0)
    with Iso(iso_path) as iso:
        for filename in config['scripts']:
            manifest = load_json(project / 'technical' / (filename + '.json'))
            entry = iso.find(manifest['path'])
            source = iso.read(entry['offset'], entry['size'])
            if source_manifest(filename, source) != manifest:
                raise ValueError('Source/technical manifest mismatch: ' + filename)
            document = load_json(project / 'messages' / (filename + '.json'))
            indexed = index_messages(document, filename, manifest)
            proposed = {}
            for overlay in overlays.get(filename, []):
                if overlay.get('source_sha256') != manifest['source_sha256']:
                    raise ValueError('Draft source hash mismatch')
                for row in overlay['messages']:
                    id_ = row['id']
                    if id_ in proposed or id_ not in indexed:
                        raise ValueError('Duplicate/unknown draft ID: ' + id_)
                    if (row.get('original') != indexed[id_]['original'] or
                            row.get('speaker_original') != indexed[id_]['speaker_original']):
                        raise ValueError('Draft original changed: ' + id_)
                    if not isinstance(row.get('translation'), str) or not row['translation'].strip():
                        raise ValueError('Draft translation missing: ' + id_)
                    if ('display_translation' in row and
                            (not isinstance(row['display_translation'], str) or not row['display_translation'].strip())):
                        raise ValueError('display_translation must be a nonempty English string: ' + id_)
                    proposed[id_] = row
            edits = {}
            for original in manifest['records']:
                id_ = original['id']
                row = indexed[id_]
                totals['messages'] += 1
                if row['original'] != original['source'] or row['speaker_original'] != original['speaker']:
                    raise ValueError('Project original changed: ' + id_)
                overlay = proposed.get(id_)
                full_translation = overlay['translation'] if overlay else row['translation']
                display_override = overlay.get('display_translation') if overlay else None
                if story and can_restore(overlay, layout):
                    display_override = None
                    totals['restored_captions'] += 1
                translated = display_override if display_override is not None else full_translation
                try:
                    if translated:
                        compiler = compile_story_text if story else compile_text
                        encoded, pages = compiler(original['source'], translated, columns, lines_per_page,
                                                  paginate, layout=layout)
                        edits[original['offset']] = encoded
                        totals['translated'] += 1
                        totals['caption_overrides'] += display_override is not None
                        source_pages = original['source'].count('[cut]') + 1
                        added_pages = max(0, len(pages) - source_pages)
                        totals['added_pages'] += added_pages
                        previews.append({'id': id_, 'pages': pages, 'bytes': len(encoded),
                                         'old_byte_budget': original['byte_budget'], 'added_pages': added_pages,
                                         'caption_override': display_override is not None,
                                         'full_translation': full_translation, 'display_translation': translated})
                    name = (row['speaker_translation'] or
                            glossary.get(original['speaker'], {}).get('translation', '') or
                            (names.get(original['speaker'], '') if translated else ''))
                    if name:
                        name_bytes = encode_trial_text(name, 'fullwidth')
                        if len(name_bytes) > MAX_STRING_BYTES:
                            raise ValueError('Name exceeds temporary string compatibility guard')
                        edits[original['speaker_offset']] = name_bytes
                        totals['name_edits'] += 1
                except (ValueError, UnicodeError) as exc:
                    errors.append({'id': id_, 'error': str(exc)})
            if story:
                # Some choices, date labels and alternate takes lack the F1
                # message marker. Match only known text outside dialogue slots.
                known = {r[key] for r in manifest['records'] for key in ('offset', 'speaker_offset')}
                for token in parse(source):
                    if not token.is_string or token.offset in known:
                        continue
                    text = token.payload[3:-1].decode('cp932', errors='replace')
                    if text not in extras:
                        if re.search('[ぁ-ヿ一-龥]', text):
                            raise ValueError(f'Unmapped text in {filename} at {token.offset}')
                        continue
                    target = extras[text]
                    if '[' in text or len(target) > 24:
                        payload, _ = compile_text(text, target, layout=layout)
                    else:
                        payload = encode_display_text(target)
                    used_extras.add(text)
                    edits[token.offset] = payload
                    totals['extra_strings'] += 1
            if edits:
                try:
                    rebuilt, info = rebuild(source, edits)
                    info.update(path=manifest['path'], source_sha256=manifest['source_sha256'],
                                output_sha256=hashlib.sha256(rebuilt).hexdigest())
                    rebuilt_files[manifest['path']] = rebuilt
                    reports.append(info)
                except ValueError as exc:
                    errors.append({'id': filename, 'error': str(exc)})
    if set(extras) != used_extras:
        raise ValueError('Unused entries in story-extras.json')
    return rebuilt_files, {'experimental': True, 'ok': not errors, 'stats': dict(totals),
                           'font_scale': 85, 'columns': columns, 'lines_per_page': lines_per_page,
                           'pagination_enabled': False, 'max_string_bytes': MAX_STRING_BYTES, 'scripts': reports,
                           'errors': errors, 'previews': previews}


def write_bundle(path, scripts, report):
    if not report['ok'] or not scripts:
        raise ValueError('Cannot bundle invalid/empty compilation')
    manifest = {key: value for key, value in report.items() if key != 'previews'}
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        for name, data in sorted(scripts.items()):
            archive.writestr(name, data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check', 'preview', 'bundle', 'build'))
    parser.add_argument('iso')
    parser.add_argument('project')
    parser.add_argument('--draft', action='append', default=[])
    parser.add_argument('--names', help='JSON object mapping original speaker labels to English')
    parser.add_argument('--columns', type=int, default=32)
    parser.add_argument('--lines', type=int, default=3)
    parser.add_argument('--paginate', action='store_true', help='Disabled compatibility flag: automatic extra pages are not permitted')
    parser.add_argument('--message', help='ID to preview')
    parser.add_argument('--output')
    parser.add_argument('--report', help='Detailed report; filename must be new')
    args = parser.parse_args(argv)
    try:
        names = load_json(args.names) if args.names else None
        scripts, report = compile_project(args.iso, args.project, args.draft, names,
                                          args.columns, args.lines, args.paginate)
        print(json.dumps({key: value for key, value in report.items() if key not in ('previews', 'errors')}, indent=2))
        for error in report['errors'][:20]:
            print(f'ERROR {error["id"]}: {error["error"]}')
        if args.report:
            save_new_json(args.report, report)
        if not report['ok']:
            parser.exit(1, 'Expanded compilation failed; no ISO/bundle written.\n')
        if args.command == 'preview':
            row = next((row for row in report['previews'] if row['id'] == args.message), None)
            if row is None:
                raise ValueError('Use --message with a translated ID')
            print(json.dumps(row, ensure_ascii=False, indent=2))
        elif args.command in ('bundle', 'build'):
            if not args.output:
                raise ValueError('--output is required')
            if args.command == 'bundle':
                write_bundle(args.output, scripts, report)
            else:
                print(json.dumps(build_iso(args.iso, args.output, scripts), indent=2))
            print('Written. Experimental result still requires PSP testing, including dialogue transitions and save/load.')
    except (ValueError, OSError, KeyError, TypeError, AttributeError, UnicodeError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
