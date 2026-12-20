#!/usr/bin/env python3
"""Convenience commands for the editable English localization project."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
from localize import main as localize_main
from expanded import main as expanded_main


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check', 'preview', 'build', 'expanded-check',
                                          'expanded-preview', 'expanded-build', 'expanded-bundle'))
    parser.add_argument('message_id', nargs='?', help='Required for preview, e.g. seen2718:6')
    parser.add_argument('--iso', default=str(ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso'))
    parser.add_argument('--project', default=str(ROOT / 'localization'))
    parser.add_argument('--output')
    parser.add_argument('--report', help='Optional detailed validation report; filename must be new')
    parser.add_argument('--draft', action='append', default=[], help='Expanded mode: draft JSON; repeat for multiple batches')
    parser.add_argument('--names', help='Expanded mode: original-to-English name map')
    parser.add_argument('--paginate', action='store_true', help='Disabled: automatic pagination is blocked after a PSP crash report')
    args = parser.parse_args(argv)
    is_expanded = args.command.startswith('expanded-')
    action = args.command.removeprefix('expanded-')
    if action == 'preview' and not args.message_id:
        parser.error('preview requires a message ID')
    if action != 'preview' and args.message_id:
        parser.error('message_id is only used by preview')
    if is_expanded:
        forwarded = [action, args.iso, args.project]
        drafts = args.draft or [str(Path(args.project) / 'drafts/seen2718-0000-0124.json')]
        for draft in drafts:
            forwarded.extend(['--draft', draft])
        forwarded.extend(['--names', args.names or str(Path(args.project) / 'names-english.json')])
        if args.paginate:
            forwarded.append('--paginate')
        if action == 'preview':
            forwarded.extend(['--message', args.message_id])
        if action in ('build', 'bundle'):
            default_name = ('Kud Wafter - Opening 125 EN Font 4.iso' if action == 'build'
                            else 'Kud Wafter - Opening 125 EN Font 4 Scripts.zip')
            forwarded.extend(['--output', args.output or str(ROOT / default_name)])
        if args.report:
            forwarded.extend(['--report', args.report])
        expanded_main(forwarded)
        return
    if args.draft or args.names or args.paginate:
        parser.error('--draft/--names/--paginate require an expanded-* command')
    forwarded = [args.command, args.iso, args.project]
    if args.command == 'preview':
        forwarded.append(args.message_id)
    if args.command == 'build':
        forwarded.extend(['--output', args.output or str(ROOT / 'Kud Wafter - English JSON Trial.iso')])
    if args.report:
        forwarded.extend(['--report', args.report])
    localize_main(forwarded)


if __name__ == '__main__':
    main()
