#!/usr/bin/env python3
"""Translator-facing JSON project, fixed-slot validation, preview, and ISO build."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from kud_text import (Iso, SCRIPT_DIR, dialogue_records, encode_trial_text,
                      prepare_changes, replacement_bytes, save_new_json,
                      string_at, write_patched_iso)

FORMAT = 1
STATUSES = ('untranslated', 'draft', 'reviewed')
SCRIPT_NAME = re.compile(r'[A-Za-z0-9_]+\.psb\Z')


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                          object_pairs_hook=reject_duplicate_keys)
    except (OSError, ValueError) as exc:
        raise ValueError(f'{path}: {exc}') from exc


def message_id(filename, line_id):
    return f'{Path(filename).stem}:{line_id}'


def source_manifest(filename, data):
    rows = list(dialogue_records(data))
    ids = [row['line_id'] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(f'Repeated message IDs in {filename}; cannot export safely')
    records = []
    for row in rows:
        record = {key: value for key, value in row.items()
                  if key not in ('translation', 'speaker_translation')}
        record['id'] = message_id(filename, row['line_id'])
        records.append(record)
    return {'format': FORMAT, 'path': SCRIPT_DIR + '/' + filename,
            'source_sha256': hashlib.sha256(data).hexdigest(), 'records': records}


def create_project(iso_path, destination, seed_paths):
    destination = Path(destination)
    if destination.exists():
        raise ValueError('Project destination already exists; refusing to overwrite it')
    seeds = [load_json(path) for path in seed_paths]
    seed_rows = {}
    scripts = []
    characters = Counter()
    documents = []
    with Iso(iso_path) as iso:
        if seeds:
            prepare_changes(iso, seeds)  # Validate provenance, slots and seed text.
        for seed in seeds:
            for row in seed['records']:
                key = (seed['path'], row['offset'])
                if key in seed_rows:
                    raise ValueError('Duplicate seed message')
                seed_rows[key] = row
        directory = iso.find(SCRIPT_DIR)
        for entry in sorted(iso.children(directory), key=lambda row: row['name']):
            filename = entry['name']
            if entry['directory'] or not filename.endswith('.psb'):
                continue
            if not SCRIPT_NAME.fullmatch(filename):
                raise ValueError('Unsupported script filename')
            data = iso.read(entry['offset'], entry['size'])
            manifest = source_manifest(filename, data)
            messages = []
            for row in manifest['records']:
                seed = seed_rows.get((manifest['path'], row['offset']), {})
                translated = seed.get('translation', '')
                messages.append({'id': row['id'], 'speaker_original': row['speaker'],
                                 'speaker_translation': seed.get('speaker_translation', ''),
                                 'original': row['source'], 'translation': translated,
                                 'status': 'draft' if translated else 'untranslated',
                                 'notes': 'Shortened font/layout trial; not final translation.' if translated else ''})
                if row['speaker']:
                    characters[row['speaker']] += 1
            documents.append((filename, manifest, {'format': FORMAT, 'script': filename, 'messages': messages}))
            scripts.append(filename)
    # No pre-existing files are changed. Seed values never overwrite translator work.
    destination.mkdir(parents=True, exist_ok=False)
    save_new_json(destination / 'project.json', {
        'format': FORMAT, 'language': 'en', 'text_mode': 'fullwidth',
        'layout': {'columns': 28, 'max_lines': 3, 'word_wrap': True},
        'scripts': scripts,
    })
    save_new_json(destination / 'characters.json', {
        'format': FORMAT,
        'characters': {name: {'translation': '', 'notes': ''} for name in sorted(characters)},
    })
    for filename, manifest, document in documents:
        save_new_json(destination / 'technical' / (filename + '.json'), manifest)
        save_new_json(destination / 'messages' / (filename + '.json'), document)
    stats = {'scripts': len(scripts), 'messages': sum(len(doc['messages']) for _, _, doc in documents),
             'seeded_translations': sum(bool(row['translation']) for _, _, doc in documents for row in doc['messages']),
             'speakers': len(characters)}
    print(json.dumps(stats, indent=2))


def read_settings(project):
    config = load_json(project / 'project.json')
    if config.get('format') != FORMAT or config.get('language') != 'en':
        raise ValueError('Unsupported project format or language')
    if config.get('text_mode') != 'fullwidth':
        raise ValueError('This project supports fullwidth only; ASCII overlaps on the tested PSP')
    layout = config.get('layout', {})
    for key, low, high in [('columns', 1, 80), ('max_lines', 1, 10)]:
        value = layout.get(key)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f'layout.{key} must be an integer from {low} to {high}')
    if layout.get('word_wrap') is not True:
        raise ValueError('layout.word_wrap must be true for this trial')
    names = config.get('scripts')
    if not isinstance(names, list) or any(not isinstance(name, str) or not SCRIPT_NAME.fullmatch(name) for name in names):
        raise ValueError('Invalid project script list')
    if len(names) != len(set(names)):
        raise ValueError('Duplicate scripts in project settings')
    return config


def wrap_text(text, columns, max_lines):
    """Use existing full-width space glyphs, not an unverified newline opcode.

    On the tested screenshot the engine wraps every 28 full-width cells.
    Padding to that boundary moves a complete word onto the next line.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Translation must contain text')
    if any((ord(char) < 32 or ord(char) > 126) and char != '\n' for char in text):
        raise ValueError('Use ordinary printable ASCII English; only LF newlines are allowed')
    lines = []
    for paragraph in text.split('\n'):
        words = paragraph.split()
        current = ''
        for word in words:
            if len(word) > columns:
                raise ValueError(f'Word exceeds {columns} columns: {word}')
            candidate = current + (' ' if current else '') + word
            if len(candidate) > columns:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    if len(lines) > max_lines:
        raise ValueError(f'Text needs {len(lines)} lines; layout allows {max_lines}')
    compiled = ''.join(line.ljust(columns) for line in lines[:-1]) + lines[-1]
    return compiled, lines


def read_characters(project):
    doc = load_json(project / 'characters.json')
    if doc.get('format') != FORMAT or not isinstance(doc.get('characters'), dict):
        raise ValueError('Invalid characters.json')
    for name, row in doc['characters'].items():
        if not name or not isinstance(row, dict) or not isinstance(row.get('translation'), str) or not isinstance(row.get('notes'), str):
            raise ValueError('Each glossary entry requires translation and notes strings')
        if row['translation']:
            encode_trial_text(row['translation'], 'fullwidth')
    return doc['characters']


def index_messages(document, filename, manifest):
    if document.get('format') != FORMAT or document.get('script') != filename:
        raise ValueError('Message document format/script mismatch')
    if not isinstance(document.get('messages'), list):
        raise ValueError('messages must be an array')
    indexed = {}
    for row in document['messages']:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('Each message requires an ID')
        if row['id'] in indexed:
            raise ValueError('Duplicate message ID: ' + row['id'])
        for field in ('speaker_original', 'speaker_translation', 'original', 'translation', 'notes'):
            if not isinstance(row.get(field), str):
                raise ValueError(f'{row["id"]}: {field} must be a string')
        if row.get('status') not in STATUSES:
            raise ValueError(f'{row["id"]}: invalid status')
        indexed[row['id']] = row
    expected_ids = {row['id'] for row in manifest['records']}
    if set(indexed) != expected_ids:
        missing = sorted(expected_ids - set(indexed))[:3]
        extra = sorted(set(indexed) - expected_ids)[:3]
        raise ValueError(f'Message ID list changed; missing={missing}, extra={extra}')
    return indexed


def compile_project(iso_path, project):
    project = Path(project)
    config = read_settings(project)
    characters = read_characters(project)
    layout = config['layout']
    errors = []
    warnings = []
    previews = []
    compiled_docs = []
    stats = Counter({'messages': 0, 'translated': 0, 'reviewed': 0, 'name_edits': 0})
    used_characters = set()
    expected_files = {name + '.json' for name in config['scripts']}
    for directory in ('messages', 'technical'):
        extras = {path.name for path in (project / directory).glob('*.json')} - expected_files
        if extras:
            errors.append({'id': directory, 'error': 'Unlisted files: ' + ', '.join(sorted(extras))})
    with Iso(iso_path) as iso:
        for filename in config['scripts']:
            try:
                path = SCRIPT_DIR + '/' + filename
                entry = iso.find(path)
                source = iso.read(entry['offset'], entry['size'])
                actual_manifest = source_manifest(filename, source)
                saved_manifest = load_json(project / 'technical' / (filename + '.json'))
                if saved_manifest != actual_manifest:
                    raise ValueError('Technical manifest or source ISO changed; use the original matching ISO')
                document = load_json(project / 'messages' / (filename + '.json'))
                indexed = index_messages(document, filename, saved_manifest)
            except (ValueError, KeyError, TypeError) as exc:
                errors.append({'id': filename, 'error': str(exc)})
                continue
            compiled_rows = []
            for original in actual_manifest['records']:
                row = indexed[original['id']]
                stats['messages'] += 1
                if original['speaker']:
                    used_characters.add(original['speaker'])
                try:
                    if row['original'] != original['source'] or row['speaker_original'] != original['speaker']:
                        raise ValueError('Do not edit original or speaker_original')
                    target = {key: value for key, value in original.items() if key != 'id'}
                    target['translation'] = ''
                    target['speaker_translation'] = ''
                    if row['translation']:
                        text, lines = wrap_text(row['translation'], layout['columns'], layout['max_lines'])
                        payload = replacement_bytes(source, original['offset'], original['source'], text, 'fullwidth')
                        if original['byte_budget'] > 2 * layout['columns'] * layout['max_lines']:
                            raise ValueError('Original fixed-slot padding exceeds configured screen capacity')
                        target['translation'] = text
                        stats['translated'] += 1
                        stats['reviewed'] += row['status'] == 'reviewed'
                        previews.append({'id': row['id'], 'lines': lines,
                                         'bytes_used': len(encode_trial_text(text, 'fullwidth')),
                                         'byte_budget': original['byte_budget'],
                                         'padding_bytes': len(payload) - len(encode_trial_text(text, 'fullwidth'))})
                        if row['status'] == 'untranslated':
                            warnings.append({'id': row['id'], 'warning': 'Nonempty translation will be applied despite untranslated status'})
                    elif row['status'] != 'untranslated':
                        warnings.append({'id': row['id'], 'warning': 'Empty translation: Japanese text will be preserved'})
                    name = row['speaker_translation'] or characters.get(original['speaker'], {}).get('translation', '')
                    if name:
                        replacement_bytes(source, original['speaker_offset'], original['speaker'], name, 'fullwidth')
                        target['speaker_translation'] = name
                        stats['name_edits'] += 1
                    if target['translation'] or target['speaker_translation']:
                        compiled_rows.append(target)
                except (ValueError, UnicodeError) as exc:
                    errors.append({'id': row['id'], 'error': str(exc)})
            if compiled_rows:
                compiled_docs.append({'format': FORMAT, 'path': path,
                                      'source_sha256': actual_manifest['source_sha256'],
                                      'text_mode': 'fullwidth', 'records': compiled_rows})
        unused = set(characters) - used_characters
        for name in sorted(unused):
            if characters[name]['translation']:
                warnings.append({'id': 'characters.json', 'warning': 'Unused speaker: ' + name})
        if not errors and compiled_docs:
            prepare_changes(iso, compiled_docs)
    return compiled_docs, {'ok': not errors, 'stats': dict(stats), 'errors': errors,
                           'warnings': warnings, 'previews': previews}


def print_report(report):
    print(json.dumps({key: value for key, value in report.items() if key not in ('previews', 'errors', 'warnings')}, indent=2))
    for category, field in [('errors', 'error'), ('warnings', 'warning')]:
        for item in report[category][:20]:
            print(f'{field.upper()} {item["id"]}: {item[field]}')
        if len(report[category]) > 20:
            print(f'{len(report[category]) - 20} more {category}; use --report with a new filename.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init', help='Export a new translator project from original ISO')
    init.add_argument('iso')
    init.add_argument('project')
    init.add_argument('--seed', action='append', default=[], help='Import a validated legacy trial JSON')
    for name in ('check', 'build', 'preview'):
        cmd = commands.add_parser(name)
        cmd.add_argument('iso')
        cmd.add_argument('project')
        cmd.add_argument('--report', help='Save detailed JSON report to a new file')
        if name == 'build':
            cmd.add_argument('--output', required=True)
        if name == 'preview':
            cmd.add_argument('message_id')
    args = parser.parse_args(argv)
    try:
        if args.command == 'init':
            create_project(args.iso, args.project, args.seed)
            return
        documents, report = compile_project(args.iso, args.project)
        print_report(report)
        if args.report:
            save_new_json(args.report, report)
        if not report['ok']:
            parser.exit(1, 'Validation failed; no ISO was written.\n')
        if args.command == 'preview':
            preview = next((row for row in report['previews'] if row['id'] == args.message_id), None)
            if preview is None:
                raise ValueError('Message not translated or ID not found')
            for line in preview['lines']:
                print('|' + line + '|')
            print(f'{preview["bytes_used"]}/{preview["byte_budget"]} bytes before trailing slot padding')
        elif args.command == 'build':
            if not documents:
                raise ValueError('No translations: nothing to patch')
            with Iso(args.iso) as iso:
                changes = prepare_changes(iso, documents)
            write_patched_iso(args.iso, changes, args.output)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
