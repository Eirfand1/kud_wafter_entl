# Kud Wafter: Converted Edition (PSP English Patch)

English drafts cover all 34,049 story entries in the Japanese v1.03 release. Most were translated locally with Sugoi v4 and still need review. Text in images remains Japanese.

## Build the ISO

Use Python 3.9+ and place your Japanese ISO in the project root as `3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso`.

Choose one build below. Run the commands from the project root and use a new output filename for each build.

### Nunito

This build uses proportional spacing and wraps dialogue by pixel width. It has been tested on a physical PSP and in PPSSPP.

Install [PSPDEV](https://github.com/pspdev/pspdev), Make and Pillow with RAQM support.

```sh
python3 tools/psp_letters.py
make -C tools/psp_font
python3 tools/story.py check --nunito
python3 tools/story.py build --nunito --output "Kud Wafter - English Nunito.iso"
```

### PSP system font

```sh
python3 tools/story.py check
python3 tools/story.py build --output "Kud Wafter - English Draft.iso"
```

## Play on PSP

1. Back up your saves and copy the English ISO to `/ISO/` on the Memory Stick.
2. Open **Game → Memory Stick**, launch Kud Wafter and start a New Game.

Your firmware must support ISO loading. If it cannot load the Nunito PRX module, use the system font build.

## Edit the translation

See the [translation guide](localization/README.md) for dialogue, speaker names, choices and shortened captions.
