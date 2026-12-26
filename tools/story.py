"""Check, bundle or build all English story drafts, including the opening."""
import argparse
import json
from pathlib import Path

from expanded import compile_project, write_bundle, TAG
from iso_rebuild import build_iso

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / 'localization'
SOURCE = ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso'
OPENING = ('seen2718-0000-0124.json', 'seen2718-0125-0166.json', 'seen2718-0167-0217.json')


def story_scripts(iso=SOURCE, project=PROJECT, *, layout=None):
    batches = [project / 'drafts' / name for name in OPENING]
    batches.extend(sorted((project / 'story').glob('*.psb.json')))
    names = json.loads((project / 'names-full.json').read_text())
    for path in batches:
        for row in json.loads(path.read_text())['messages']:
            if row['speaker_original'] and row['speaker_original'] not in names:
                raise ValueError(f"Missing English name at {row['id']}")
            if TAG.findall(row['translation']) != TAG.findall(row['original']):
                raise ValueError(f"Full draft lost formatting at {row['id']}")
    scripts, report = compile_project(iso, project, batches, names, story=True, layout=layout)
    if not report['ok']:
        raise ValueError(json.dumps(report['errors'][:10], ensure_ascii=False))
    stats = report['stats']
    if stats['translated'] != stats['messages'] or stats['added_pages']:
        raise ValueError(f'Incomplete story or unexpected extra pages: {stats}')
    return scripts, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'build', 'bundle'])
    parser.add_argument('--iso', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--nunito', action='store_true', help='Include the experimental PSP font module')
    args = parser.parse_args()
    if args.nunito and args.action == 'bundle':
        parser.error('Nunito scripts require the matching module; use build or check')
    if args.action != 'check' and not args.output:
        parser.error('Specify a new --output path')
    module = layout = None
    if args.nunito:
        from nunito_layout import Layout
        module = (ROOT / 'tools/psp_font/nunito.prx').read_bytes()
        layout = Layout(module)
    scripts, report = story_scripts(args.iso, layout=layout)
    print(json.dumps(report['stats'], indent=2))
    if args.action == 'build':
        print(build_iso(args.iso, args.output, scripts, font_module=module))
    if args.action == 'bundle':
        write_bundle(args.output, scripts, report)


if __name__ == '__main__':
    main()
