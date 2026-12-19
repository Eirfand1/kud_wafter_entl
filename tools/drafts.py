#!/usr/bin/env python3
"""Stage full-meaning translations separately from constrained in-game text.

No translation service is called. Existing nonempty translations are never
overwritten. Only validated, fitting new entries can be merged explicitly.
"""
import argparse
import json
import os
from pathlib import Path

from kud_text import Iso, replacement_bytes, save_new_json
from localize import (FORMAT, SCRIPT_NAME, index_messages, load_json, read_settings,
                      source_manifest, wrap_text)


def read_project_script(project, script):
    project = Path(project)
    config = read_settings(project)
    if not SCRIPT_NAME.fullmatch(script) or script not in config['scripts']:
        raise ValueError('Unknown project script')
    manifest = load_json(project / 'technical' / (script + '.json'))
    document = load_json(project / 'messages' / (script + '.json'))
    indexed = index_messages(document, script, manifest)
    return config, manifest, document, indexed


def create_draft(project, input_path, output):
    incoming = load_json(input_path)
    if incoming.get('format') != FORMAT or not isinstance(incoming.get('translations'), dict):
        raise ValueError('Expected a script and an ID-to-translation object')
    script = incoming['script']
    _, manifest, _, indexed = read_project_script(project, script)
    messages = []
    for id_, translation in incoming['translations'].items():
        if id_ not in indexed or not isinstance(translation, str) or not translation.strip():
            raise ValueError('Unknown ID or empty/invalid translation: ' + str(id_))
        original = indexed[id_]
        messages.append({'id': id_, 'speaker_original': original['speaker_original'],
                         'original': original['original'], 'translation': translation,
                         'status': 'draft',
                         'notes': 'Full-meaning draft. Not automatically shortened to fit the original slot.'})
    save_new_json(output, {'format': FORMAT, 'script': script,
                          'source_sha256': manifest['source_sha256'], 'messages': messages})
    print(f'Created draft with {len(messages)} translated entries: {output}')


def assess_draft(iso_path, project, draft_path):
    draft = load_json(draft_path)
    if draft.get('format') != FORMAT or not isinstance(draft.get('messages'), list):
        raise ValueError('Invalid draft format')
    config, manifest, document, indexed = read_project_script(project, draft['script'])
    if draft.get('source_sha256') != manifest['source_sha256']:
        raise ValueError('Draft source hash does not match project')
    with Iso(iso_path) as iso:
        entry = iso.find(manifest['path'])
        source = iso.read(entry['offset'], entry['size'])
    if source_manifest(draft['script'], source) != manifest:
        raise ValueError('Source ISO/manifest mismatch')
    originals = {row['id']: row for row in manifest['records']}
    seen = set()
    report = []
    for row in draft['messages']:
        id_ = row['id']
        if id_ not in indexed or id_ in seen:
            raise ValueError('Unknown or repeated draft ID: ' + str(id_))
        seen.add(id_)
        original = originals[id_]
        if row.get('original') != original['source'] or row.get('speaker_original') != original['speaker']:
            raise ValueError('Draft original changed: ' + id_)
        if not isinstance(row.get('translation'), str) or not row['translation'].strip():
            raise ValueError('Draft translation missing: ' + id_)
        existing = bool(indexed[id_]['translation'])
        result = {'id': id_, 'existing_translation_kept': existing, 'can_merge': False,
                  'fits_current_builder': False, 'byte_budget': original['byte_budget']}
        try:
            text, lines = wrap_text(row['translation'], config['layout']['columns'], config['layout']['max_lines'])
            replacement_bytes(source, original['offset'], original['source'], text, 'fullwidth')
            if original['byte_budget'] > 2 * config['layout']['columns'] * config['layout']['max_lines']:
                raise ValueError('Fixed-slot padding exceeds configured screen capacity')
            result.update(fits_current_builder=True, can_merge=not existing, lines=lines)
        except (ValueError, UnicodeError) as exc:
            result['reason'] = str(exc)
        report.append(result)
    counts = {'drafted': len(report),
              'fits_current_builder': sum(row['fits_current_builder'] for row in report),
              'blocked_by_builder': sum(not row['fits_current_builder'] for row in report),
              'existing_translations_preserved': sum(row['existing_translation_kept'] for row in report),
              'new_entries_ready_to_merge': sum(row['can_merge'] for row in report)}
    return draft, document, {'stats': counts, 'entries': report}


def merge_draft(iso_path, project, draft_path, apply=False):
    draft, document, report = assess_draft(iso_path, project, draft_path)
    selected = {row['id'] for row in report['entries'] if row['can_merge']}
    incoming = {row['id']: row for row in draft['messages']}
    print(json.dumps(report['stats'], indent=2))
    if not apply:
        print('Dry run only. --apply merges fitting entries into empty translations.')
        return report
    if not selected:
        print('No fitting new entries to merge; project unchanged.')
        return report
    target = Path(project) / 'messages' / (draft['script'] + '.json')
    # Re-read before committing so a concurrently edited file is not overwritten.
    before = target.read_bytes()
    if load_json(target) != document:
        raise ValueError('Project changed during assessment; retry')
    for row in document['messages']:
        if row['id'] in selected:
            if row['translation']:
                raise ValueError('Refusing to overwrite an existing translation')
            row['translation'] = incoming[row['id']]['translation']
            row['status'] = 'draft'
            note = f'Merged fitting draft from {Path(draft_path).name}; needs editorial review.'
            row['notes'] = (row['notes'] + '\n' + note).strip()
    temporary = target.with_name('.' + target.name + '.draft-merge.tmp')
    with temporary.open('x', encoding='utf-8') as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    if target.read_bytes() != before:
        # Keep the prepared temporary file for inspection, never discard user edits.
        raise ValueError('Project changed before commit; temporary file retained, no replacement made')
    os.replace(temporary, target)
    print(f'Merged {len(selected)} fitting entries. All existing translations preserved.')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create')
    create.add_argument('project')
    create.add_argument('input')
    create.add_argument('output')
    for name in ('assess', 'merge'):
        cmd = commands.add_parser(name)
        cmd.add_argument('iso')
        cmd.add_argument('project')
        cmd.add_argument('draft')
        cmd.add_argument('--report', help='Detailed report; target filename must be new')
        if name == 'merge':
            cmd.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'create':
            create_draft(args.project, args.input, args.output)
        else:
            if args.command == 'merge':
                report = merge_draft(args.iso, args.project, args.draft, args.apply)
            else:
                _, _, report = assess_draft(args.iso, args.project, args.draft)
                print(json.dumps(report['stats'], indent=2))
            if args.report:
                save_new_json(args.report, report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
