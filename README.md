# Kud Wafter PSP English Translation

An English translation project for Kud Wafter Converted Edition on PSP, with editable JSON translation files.

## Status

- tested in physical psp
- 125 opening dialogue entries translated, including the names Kud and Riki.
- Full-width Latin characters at 85% font scale.
- Not a complete translation. The rest of the game remains in Japanese.

## Patching

Requires Python 3.9+ and your own Japanese game ISO. No additional dependencies are needed.

Place the ISO in the project directory with this filename:

```text
3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso
```

Run:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-build
```

Output: `Kud Wafter - Opening 125 EN Fix 1.iso`. The original ISO is not overwritten.

Use `--iso 'path/to/game.iso'` for a different source location or `--output 'New build.iso'` for a different output filename. Back up your saves and start a New Game when testing a new build.

## Editing Translations

- `localization/drafts/seen2718-0000-0124.json`: opening translations.
- `localization/names-english.json`: character names.
- `localization/messages/`: scene text.
- `localization/technical/`: source metadata. Do not edit.

Edit `translation` for the full draft. If `display_translation` is present, it supplies the text shown in-game. Keep IDs, original text, and source tags unchanged.

Preview an entry before building:

```sh
python3 patch.py expanded-preview seen2718:12
```

For multiple batches, pass each file using a separate `--draft` option.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Game ISOs and binaries are not included in this repository and are excluded by `.gitignore`.
