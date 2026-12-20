# Kud Wafter PSP English Translation

An English patch for Kud Wafter Converted Edition on PSP. Translations are stored in editable JSON files.

## Status

- 218 opening entries translated, through `seen2718:217`.
- Full-width Latin, ASCII spaces, and 85% text scale. This was case 4 in the typography probe, not a separate font.
- Earlier opening builds were tested on a physical PSP. The 218-entry build still needs playback testing.
- The rest of the game is still in Japanese.

## Patching

You need Python 3.9+ and your own Japanese game ISO. No extra packages are required.

Place the ISO in the project directory with this filename:

```text
3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso
```

Run:

```sh
python3 patch.py expanded-check \
  --draft localization/drafts/seen2718-0000-0124.json \
  --draft localization/drafts/seen2718-0125-0166.json \
  --draft localization/drafts/seen2718-0167-0217.json
python3 patch.py expanded-build \
  --draft localization/drafts/seen2718-0000-0124.json \
  --draft localization/drafts/seen2718-0125-0166.json \
  --draft localization/drafts/seen2718-0167-0217.json \
  --output 'Kud Wafter - Opening 218 EN Font 4.iso'
```

Output: `Kud Wafter - Opening 218 EN Font 4.iso`. The builder leaves the Japanese ISO untouched and refuses to overwrite an existing output. Choose another output name if this file already exists.

Use `--iso 'path/to/game.iso'` if your source ISO is elsewhere. Back up your saves and start a New Game for a new build.

## Editing Translations

- `localization/drafts/`: translation batches. See the [batch list](localization/drafts/README.md).
- `localization/names-english.json`: character names.
- `localization/messages/`: scene text.
- `localization/technical/`: source metadata. Do not edit.

Keep the full draft in `translation`. Use `display_translation` for a shorter in-game caption when needed. Leave IDs, source text, and control tags unchanged.

Preview an entry before building:

```sh
python3 patch.py expanded-preview seen2718:12
```

Without `--draft`, commands use only the first 125 entries. To include later batches, pass every file you want with its own `--draft` option, as above.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## To Do

- [ ] Continue English translation from `seen2718:218`.
- [ ] Translate remaining menus and image text.
- [ ] Continue font localization. Proportional spacing is still unresolved; investigation is on hold. See the [font notes](font-trial/README.md).
