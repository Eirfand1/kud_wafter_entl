# Translation Guide

This directory contains the source text, English translations, character names, and metadata used by the patch builder.

## Files

- `drafts/seen2718-0000-0124.json`: the 125 translated opening entries.
- `names-english.json`: Japanese speaker labels mapped to English names.
- `messages/*.psb.json`: scene text and base translations.
- `technical/*.psb.json`: source hashes and record metadata. Do not edit.
- `project.json`: project configuration and script list.

## Editing Text

Edit the opening batch in `drafts/seen2718-0000-0124.json`:

```json
{
  "id": "seen2718:0",
  "speaker_original": "",
  "original": "心臓がドキドキいっていた。",
  "translation": "My heart was pounding.",
  "status": "draft",
  "notes": ""
}
```

- `translation`: the complete English draft.
- `display_translation`: an optional shorter caption used in-game instead of `translation`.
- `status`: `untranslated`, `draft`, or `reviewed`. This tracks progress, not whether text is included in a build.
- `notes`: editorial comments, not included in the game.

Keep IDs, Japanese source text, speaker labels, hashes, and source tags unchanged. Do not delete untranslated entries. Save files as UTF-8 JSON without comments or trailing commas.

Write translations using ordinary printable ASCII characters. The builder converts them to full-width Latin characters and maps quotation marks to standard JIS punctuation. Use straight quotes and `...` in the JSON input.

## Character Names

Edit `names-english.json`, preserving the Japanese keys:

```json
{
  "クド": "Kud",
  "理樹": "Riki"
}
```

These mappings apply to speaker labels on translated messages. Names appearing inside dialogue must also be translated in the text itself.

## Validate and Build

Run from the project root:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-preview seen2718:12
python3 patch.py expanded-build
```

The opening draft is included by default. For other batches, pass each file with a separate `--draft` option, including every batch you want to apply.

Back up your saves and start a New Game when testing a build. See [builder details](EXPANDED.md) and the [draft guide](drafts/README.md).
