# Font Scale Probe

This probe checks the game's `[scale=85,85]` tag with full-width Latin text.

Only opening message `seen2718:6` is changed:

```text
The silence grows awkward.
```

Everything else stays in Japanese. For the full English story, see the [ISO build instructions](../README.md#build-the-iso).

## Build

Run from the project root with your own source ISO:

```sh
python3 tools/create_scale_probe.py
python3 tools/kud_text.py build '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso' scale-probe/seen2718.psb.json --output 'Font Probe.iso'
```

Both commands refuse to overwrite existing files. Generated probe JSON and ISOs are ignored by Git.

## Test

Start a New Game. Check the English line for size, spacing, and punctuation. Formatting tags should not appear on screen, and the next Japanese message should look normal.
