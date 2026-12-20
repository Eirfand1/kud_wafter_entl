# Translation Guide

Translation files and source metadata for the patch builder.

## Files

- `drafts/`: English batches covering the first 218 entries. See the [batch list](drafts/README.md).
- `names-english.json`: Japanese speaker labels mapped to English names.
- `messages/*.psb.json`: scene text and base translations.
- `technical/*.psb.json`: source hashes and record metadata. Do not edit.
- `project.json`: project configuration and script list.

## Editing Text

Edit the matching batch in `drafts/`. Each entry looks like this:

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
- `display_translation`: a shorter in-game caption, if the full draft does not fit.
- `status`: `untranslated`, `draft`, or `reviewed`. The builder does not filter entries by status.
- `notes`: translator comments. These do not appear in the game.

Leave IDs, Japanese source text, speaker labels, hashes, and control tags unchanged. Keep untranslated entries too. Save as UTF-8 JSON, without comments or trailing commas.

Write English in printable ASCII, using straight quotes and `...`. The builder converts letters to full-width Latin, keeps ASCII spaces, and uses standard JIS punctuation at 85% text scale. It does not shorten text or add pages automatically.

## Character Names

Edit `names-english.json`, preserving the Japanese keys:

```json
{
  "クド": "Kud",
  "理樹": "Riki",
  "テレビニュース": "TV News"
}
```

These names are used for speaker labels on translated messages. Translate names inside dialogue separately.

## Validate and Build

Run from the project root:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-preview seen2718:12
python3 patch.py expanded-build
```

These commands use the first 125 entries only. For the current 218-entry build, use the commands in the [project README](../README.md). Each `--draft` replaces the default batch list, so include all the batches you need.

Back up your saves and start a New Game for each build. Layout and byte limits are covered in the [builder notes](EXPANDED.md).
