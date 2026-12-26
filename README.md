# Kud Wafter: Converted Edition (PSP English Patch)

English drafts cover all 34,049 story entries in the Japanese v1.03 release. Most were translated locally with Sugoi v4 and still need review. Text in images remains Japanese.

## Edit the translation

- `localization/drafts/`: opening entries `seen2718:0` through `seen2718:217`.
- `localization/story/`: remaining dialogue and narration.
- `localization/names-full.json`: speaker labels.
- `localization/story-extras.json`: choices, dates and other script text.

Edit `translation` in printable ASCII. Update `display_translation` too if present. Nunito uses the full draft when it fits and the shorter caption is still the unedited automatic version. Keep IDs, Japanese text and tags such as `[enter]` and `[cut]` intact.

## Build the ISO

Use Python 3.9+ and your own Japanese ISO. Place it in the project folder as `3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso`, then run:

```sh
python3 tools/story.py check
python3 tools/story.py build --output "Kud Wafter - English Draft.iso"
```

This builds the system-font version. Use a new output filename for each build.

### Nunito Compact v7 (experimental)

Install [PSPDEV](https://github.com/pspdev/pspdev), Make and Pillow with RAQM support. Run from the project root:

```sh
python3 tools/psp_letters.py
make -C tools/psp_font
python3 tools/story.py check --nunito
python3 tools/story.py build --nunito --output "Kud Wafter - English Nunito v7.iso"
```

The ISO includes Nunito letters, digits and a user-mode module. Dialogue wraps at 436 pixels using the module's character widths and kerning. No external plugin, cheat or system font change is needed.

## Play on PSP

1. Back up your saves. On a PSP that supports ISO loading, copy the English ISO to `/ISO/` on the Memory Stick.
2. Open **Game → Memory Stick**, launch Kud Wafter and start a New Game.

The Nunito build needs firmware that supports user-built PRX modules inside games. The original Nunito build ran on a physical PSP. The latest spacing adjustments still need hardware testing. If the PSP fails to boot it, use the system-font build.

## TODO

- [ ] Verify v7 on a physical PSP, especially `g`, `p`, `q`, `y`, commas, long lines and the backlog.
- [ ] Review the remaining shortened captions.
