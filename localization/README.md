# Translation guide

| File | What to edit |
| --- | --- |
| [drafts/](drafts/README.md) | First 218 opening entries |
| [story/](story/README.md) | Remaining dialogue and narration |
| [names-full.json](names-full.json) | English speaker labels |
| [story-extras.json](story-extras.json) | Choices, dates and other script text |

Write the full English text in `translation` using printable ASCII, straight quotes and `...`. Keep IDs, Japanese text, original speaker labels, hashes and tags such as `[enter]` and `[cut]` intact.

Each page can hold three lines. Each message must fit within 251 encoded bytes. The system font build wraps at 32 characters per line. Nunito wraps at 436 pixels.

If a message is too long, put a shorter caption in `display_translation`. Review both fields when editing. Nunito uses the full text when it fits and the shorter caption is still the original automatic suggestion. Manual captions take priority.

After editing, run the [check and build commands](../README.md#build-the-iso) for your chosen font.
