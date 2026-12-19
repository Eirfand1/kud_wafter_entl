# Translation Drafts

`seen2718-0000-0124.json` contains the first 125 opening entries, from `seen2718:0` through `seen2718:124`, with Japanese source text and English drafts.

## Fields

- `translation`: the complete English draft.
- `display_translation`: an optional caption used in-game when the complete draft does not fit the supported layout.
- `status`: editorial progress, not a build filter.
- `notes`: comments for translators and reviewers.

Six entries have explicit display captions. Their complete drafts remain in `translation`. The builder never shortens text automatically.

Preserve the source text, speaker labels, IDs, source hash, and existing control tags. Use ordinary printable ASCII for English input. Keep character names consistent with `../names-english.json`.

## Validate and Preview

Run from the project root:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-preview seen2718:12
```

## Add a Batch

You can create an annotated draft from a simple input file:

```json
{
  "format": 1,
  "script": "seen2718.psb",
  "translations": {
    "seen2718:0": "My heart was pounding."
  }
}
```

```sh
python3 tools/drafts.py create localization input.json localization/drafts/new-batch.json
```

The command adds source text and the matching source hash. The output filename must not already exist.

Include all desired batches explicitly when validating or building:

```sh
python3 patch.py expanded-check --draft localization/drafts/seen2718-0000-0124.json --draft localization/drafts/new-batch.json
```

Message IDs must not overlap between batches. The next untranslated opening entry is `seen2718:125`. See [builder details](../EXPANDED.md) for supported formatting and limits.
