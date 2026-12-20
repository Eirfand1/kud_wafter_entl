# Translation Drafts

- `seen2718-0000-0124.json`: the first 125 entries, `seen2718:0` through `seen2718:124`.
- `seen2718-0125-0166.json`: 42 continuation entries, ending before the TV news dialogue.
- `seen2718-0167-0217.json`: 51 entries covering the TV news and Kud's account of her homeland.

Each file keeps the Japanese source alongside the full English draft. Commands use only the first batch unless you pass `--draft`.

## Fields

- `translation`: the complete English draft.
- `display_translation`: an optional caption used in-game when the complete draft does not fit the supported layout.
- `status`: translation progress. It does not control build inclusion.
- `notes`: comments for translators and reviewers.

There are 15 shorter captions: six in the first batch, one in the second, and eight in the third. Full drafts stay in `translation`; the builder does not shorten them.

Leave source text, speaker labels, IDs, hashes, and control tags unchanged. Write English in printable ASCII and use the names in `../names-english.json`.

## Validate and Preview

Run from the project root:

```sh
python3 patch.py expanded-check
python3 patch.py expanded-preview seen2718:12
```

Check all three batches with the current text profile (full-width Latin, ASCII spaces, 85% scale):

```sh
python3 patch.py expanded-check --draft localization/drafts/seen2718-0000-0124.json --draft localization/drafts/seen2718-0125-0166.json --draft localization/drafts/seen2718-0167-0217.json
python3 patch.py expanded-preview seen2718:168 --draft localization/drafts/seen2718-0000-0124.json --draft localization/drafts/seen2718-0125-0166.json --draft localization/drafts/seen2718-0167-0217.json
```

All 218 entries pass validation without added pages. The two continuation batches use at most three estimated lines and 192 encoded bytes per message, under the temporary 251-byte guard. The ISO has been built as `Kud Wafter - Opening 218 EN Font 4.iso`; playback on a physical PSP is still pending.

The third batch adds `TV News` as a speaker and keeps the source's English expansion of RPEO. `Vichirok Beta` is a provisional island spelling, marked in the draft notes.

## Add a Batch

To start a batch, put translations in an input file:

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

This fills in the source text and hash. Use a new output filename.

Include the earlier batches when checking or building a new one:

```sh
python3 patch.py expanded-check \
  --draft localization/drafts/seen2718-0000-0124.json \
  --draft localization/drafts/seen2718-0125-0166.json \
  --draft localization/drafts/seen2718-0167-0217.json \
  --draft localization/drafts/new-batch.json
```

Do not repeat message IDs across batches. Translation continues at `seen2718:218`.

See the [builder notes](../EXPANDED.md) for formatting and limits. Font work is on hold; findings are in the [font notes](../../font-trial/README.md).
