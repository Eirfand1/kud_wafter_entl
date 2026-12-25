"""Launch only this game with a temporary PPSSPP NAND font directory."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from build_spacing import cheat
from nunito_pgf import ROOT, SOURCE, spacing


def prepare_profile(root, psp, font):
    """Share saves, but keep the Nunito spacing table and settings local."""
    profile = root / 'PSP'
    cheats = profile / 'Cheats'
    cheats.mkdir(parents=True)
    (cheats / 'ULJM06264.ini').write_text(cheat(spacing(font)), encoding='ascii')
    system = profile / 'SYSTEM'
    system.mkdir()
    for path in (psp / 'SYSTEM').glob('*.ini'):
        shutil.copyfile(path, system / path.name)
    # Automatic firmware installation can restore stock fonts on first boot.
    general = system / 'ppsspp.ini'
    if general.exists():
        general.write_text(re.sub(r'(?m)^AutoUpgradeFirmware\s*=.*$', 'AutoUpgradeFirmware = False',
                                  general.read_text()))
    settings = system / 'ULJM06264_ppsspp.ini'
    config = settings.read_text() if settings.exists() else ''
    if '[General]' not in config:
        config += '\n[General]\n'
    config = re.sub(r'(?m)^EnableCheats\s*=.*\n?', '', config)
    settings.write_text(config.replace('[General]', '[General]\nEnableCheats = True', 1))
    for name in ('SAVEDATA', 'PPSSPP_STATE', 'TEXTURES'):
        directory = psp / name
        directory.mkdir(exist_ok=True)
        (profile / name).symlink_to(directory.resolve(), target_is_directory=True)
    shutil.copytree(psp / 'NAND', profile / 'NAND', ignore=shutil.ignore_patterns('jpn0.pgf'))
    fonts = profile / 'NAND/flash0/font'
    (fonts / 'jpn0.pgf').write_bytes(font)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emulator', type=Path,
                        default=Path.home() / 'PPSSPP-v2.0.1-anylinux-x86_64.AppImage')
    games = parser.add_mutually_exclusive_group()
    games.add_argument('--iso', type=Path, help='Launch a specific prebuilt ISO')
    games.add_argument('--story', action='store_true', help='Compile the complete story in temporary storage')
    parser.add_argument('--pgf', type=Path, default=ROOT / 'font-trial/Nunito-Compact.pgf')
    args = parser.parse_args()
    if not args.story and args.iso is None:
        args.iso = ROOT / 'Kud Wafter - English Draft.iso'
    for path in (args.emulator, args.pgf, SOURCE):
        if not path.is_file():
            parser.error(f'Missing file: {path}')
    font = args.pgf.read_bytes()
    with tempfile.TemporaryDirectory(prefix='kud-nunito-') as temp:
        prepare_profile(Path(temp), SOURCE.parents[3], font)
        if args.story:
            import story
            scripts, report = story.story_scripts()
            print('Building temporary English ISO:', report['stats'], flush=True)
            args.iso = Path(temp) / 'Kud Wafter - English Draft.iso'
            story.build_iso(story.SOURCE, args.iso, scripts)
        if not args.iso.is_file():
            parser.error(f'Missing file: {args.iso}')
        command = [str(args.emulator.resolve()), f'--memstick={temp}',
                   f'--nand={temp}/PSP/NAND', str(args.iso.resolve())]
        return subprocess.run(command).returncode


if __name__ == '__main__':
    raise SystemExit(main())
