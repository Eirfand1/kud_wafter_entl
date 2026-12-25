# English story drafts

These batches extend the three opening files in `../drafts/`. The story
builder checks each ID, Japanese line, speaker and source hash against the
original project. Keep those fields intact. Edit `translation` for the
full text and, where present, `display_translation` for the on-screen line.
Short captions need separate review. The compiler never inserts page cuts.

- `draft`: English draft written for this scene.
- `glossary-draft`: repeated phrases, names, sound effects or existing English.
  Check the surrounding scene for tone.
- `machine-draft`: local Japanese-to-English machine translation, using
  [Sugoi v4 int8](https://huggingface.co/JustFrederik/sugoi-v4-ja-en-ct2-int8).
  The model sees one fragment at a time. Verify who is speaking, pronouns,
  names, tense, jokes, technical terms and any text marked for review.

`../names-full.json` contains compact speaker labels. `../story-extras.json`
maps script strings outside the regular message table, including choices,
calendar dates and alternate lines. Neither file changes the opening-only
commands. Menu graphics, voice tracks and embedded image text are separate.

## Building

From the project root, these commands require complete message coverage:

```sh
python3 tools/story.py check
python3 tools/story.py bundle --output 'English Story Scripts.zip'
python3 tools/story.py build --output 'Kud Wafter - English Draft.iso'
python3 tools/play_nunito.py --story
```

The launcher creates an audited temporary ISO for each run and removes it
when the emulator exits. Reserve at least 1.5 GiB in the temporary directory.
Start a new game and use separate save slots. Old save states contain old
script offsets, font data and spacing tables.

## Resume automatic draft generation

With `ctranslate2` and `sentencepiece` installed, run
`python3 tools/fill_story.py /path/to/sugoi-v4-ja-en-ct2-int8`. Use the same
model on each run. Existing drafts are preserved and each completed batch
is saved in `localization/.story-cache/sugoi-v4.sqlite3`. Keep this local
cache until the drafts have been exported and the build has passed validation.
