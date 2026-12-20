# Expanded Script Builder

The `expanded-*` commands build the opening translation with variable-length script strings, English speaker names, and 85% font scale.

## Current Coverage

- 125 opening entries, from `seen2718:0` through `seen2718:124`.
- Kud and Riki speaker names on translated messages.
- Six explicit display captions, with complete drafts preserved in JSON.
- No automatically added pages.

The rest of the game remains Japanese. Menus, image text, and audio are not translated. Fix 1 has been tested on a physical PSP, but this does not establish compatibility with every route or save.

## Commands

Run from the project root:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-preview seen2718:12
python3 patch.py expanded-build
python3 patch.py expanded-bundle
```

The default ISO output is `Kud Wafter - Opening 125 EN Font 4.iso`. The bundle command creates a ZIP containing rebuilt scripts and a manifest, not a complete ISO.

Outputs are never overwritten. Use `--output 'New build.iso'` to choose another filename, or `--iso 'path/to/game.iso'` to locate your source ISO.

The opening batch is included by default. Explicit `--draft` arguments replace that default list, so include every batch you want to apply:

```sh
python3 patch.py expanded-check --draft localization/drafts/seen2718-0000-0124.json --draft localization/drafts/next-batch.json
```

## Translation Input

Drafts supplied with `--draft` override matching base translations for that build without modifying the base JSON files. Source text, speaker labels, IDs, and hashes must match. Duplicate IDs are rejected.

`translation` stores the complete draft. When `display_translation` is present, its text is compiled instead. Captions must be written and reviewed explicitly; the compiler does not truncate translations.

`names-english.json` maps Japanese speaker labels to English names for translated messages. Preserve the Japanese keys.

## Rendering and Limits

- English dialogue input uses printable ASCII, converted to full-width Latin characters from the original Japanese font with ASCII spaces (probe 4 profile).
- The selected profile was reviewed on a physical PSP in the typography probe. The full opening build still needs a playback check.
- The font has not been fully adapted for English. Proportional Latin font support is not implemented.
- Each translated page uses `[scale=85,85]` and `[/scale]`.
- The default layout is 32 columns and up to three lines per source segment. Preview estimates layout; it is not a PSP renderer.
- Apostrophes and quotation marks use standard JIS punctuation cells rather than CP932 vendor extensions.
- Existing `[cut]` and `[enter]` tags must remain in the same order. The compiler may add line breaks, but it does not add `[cut]` tags.
- Automatic pagination is disabled. `--paginate` is rejected.
- Encoded replacement strings have a temporary 251-byte compatibility guard, including formatting tags. This is not a proven engine buffer limit.
- Existing center/scale tags and other source control characters are not supported by the general translation compiler and are rejected.

## Script and ISO Handling

The builder updates inline string lengths, recognized jump operands, and script entry-point offsets. Other instructions, message IDs, unknown header fields, and timestamps are preserved. Unsupported opcodes or record structures are rejected.

Rebuilt scripts are appended to a separate ISO copy. File extents, file sizes, and volume size are updated in both byte orders. An audit checks the appended data and rejects unrelated changes to the original ISO content. Executables are not modified.

The fixed-slot commands `check`, `preview`, and `build` remain available, but do not produce the same result as the `expanded-*` workflow.

## Testing

```sh
python3 -m unittest discover -s tests -v
```

Back up important saves and start a New Game when testing a build. Check punctuation, long dialogue, speaker names, backlog, auto/skip, and save/load using a new slot. Save compatibility between different builds is not guaranteed.

The first message should be `My heart was pounding.`. Returning to Japanese after message 124 is the current translation boundary, not a patch failure.

Only tools and JSON translation data belong in the repository. ISO files, script bundles, and generated reports are excluded from Git.
