# Font Scale Probe

An isolated test of the game's native `[scale=85,85]` tag with full-width Latin text.

Only opening message `seen2718:6` is changed:

```text
The silence grows awkward.
```

All other dialogue remains Japanese. This probe is not the translated opening build.

## Build

Run from the project root with your own source ISO:

```sh
python3 tools/create_scale_probe.py
python3 tools/kud_text.py build '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso' scale-probe/seen2718.psb.json --output 'Font Probe.iso'
```

The generator and builder require new output filenames. Generated probe JSON and ISO files are excluded from Git.

## Test

Start a New Game and check the English message for font size, spacing, punctuation, and visible formatting tags. Confirm that the next Japanese message returns to its normal appearance.

For the translated opening, use the commands in the [project README](../README.md).
