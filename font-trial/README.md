# Font Notes and Typography Probe

Font work is on hold while translation continues. The current build uses
full-width Latin, ASCII spaces, and 85% scale, chosen from probe case 4.
"Font 4" in older filenames means that test profile, not a fourth font file.
Proportional spacing is not implemented.

## Run the Probe

The probe compares Latin glyphs, spacing, and baselines on a physical PSP.

```sh
python3 tools/typography_probe.py
python3 tools/typography_probe.py --output 'Kud Wafter - Typography Probe 1.iso'
```

Start a New Game. The first six messages show the same three lines:

```text
HAMBURGEFONTS
iiii WWWW mmmm
Agjpqy 0123 '!?
```

| Message | Encoding | Scale |
| --- | --- | --- |
| 0 | Full-width Latin and spaces | 85% |
| 1 | ASCII | 85% |
| 2 | Full-width Latin and spaces | 100% |
| 3 | ASCII | 100% |
| 4 | Full-width Latin with ASCII spaces | 85% |
| 5 | Repeat message 0 | 85% |

Compare `iiii`, `WWWW`, and `mmmm`, word gaps, clipping, and the baselines of
`A`, `g`, `j`, `p`, `q`, and `y`. Descenders below the baseline are normal.
Case 5 repeats case 0 to check for changes after the mixed-encoding sample.
Advance once more to check the Japanese text.

Only the first six messages change, in a separate ISO. Speaker labels stay the
same, and no page cuts are added. Later dialogue stays Japanese. The tool checks
the source script against the recorded hash before building.

## Asset Inspection

The 49 source scripts contain `center`, `enter`, `cut`, and one `scale=85,85`
tag pair. No letter-spacing or font-selection tag was found. The ISO directory
listing contains no standalone PGF, TTF, or FNT file. This initial search did not
locate the dialogue font. Later runtime findings are recorded below.

## Physical PSP Observations

Photos of cases 1, 2, 4, and 5 show wide gaps between narrow `i` glyphs and
tightly packed `W`/`m` groups. Case 4 was the preferred reading profile, apart
from the wide-letter groups. Glare, blur, and camera angles make the photos
unsuitable for pixel measurements or confirming overlap.

Case 2 has no scale tags, so the spacing issue is not limited to 85% scale.
Case 4 changes space encoding, not letter advances. It is a reading preference,
not a spacing fix.

## Renderer Investigation

The source ISO's `BOOT.BIN` is entirely zero-filled. `EBOOT.BIN` starts with
`~PSP`, and `module/libfont.prx` starts with `~SCE`; neither is a directly
readable ELF at its file start. These tools do not unwrap protected containers.
Finding `libfont.prx` alone did not tell us which font the game used.

The public [PSPSDK font API](https://pspdev.github.io/pspsdk/group__LibFont.html)
documents glyph dimensions and advances. Those API values need to be checked
against the game's own layout. There is no confirmed PCF-loading path, so a
PCF replacement is not ready to try.

## Archive Index

The field layout documented by [RikuKH3/prot_tblpak](https://github.com/RikuKH3/prot_tblpak)
matches `image.tbl`: a 32-byte header followed by 77-bit records containing
a 28-bit asset ID, 4-bit package number, 20-bit block offset, and 25-bit size.
Offsets use 2048-byte blocks. IDs are numeric, not filenames.

```sh
python3 tools/inspect_tblpak.py
python3 tools/inspect_tblpak.py --details
```

The inspector reads the table without extracting or changing game files. It
checks lengths, package IDs, bounds, and overlapping extents. All 15,087 entries
in `image00.pak` pass: 13,773 RIFF, seven VAG audio, four empty, and 1,303 other
binary entries. The initial header scan found no PGF or SFNT candidates. The
table describes asset locations, not glyph metrics or text layout.

### Non-audio Asset Triage

- 1,208 entries start with `02012804`, matching both standalone game files
  `ETCDAT/autosave.pt2` and `ETCDAT/dlginsrt.pt2`.
- 83 entries have related headers: `02016800` (40), `00011804` (42), and
  `01011804` (one). Two little-endian words at offsets 4 and 6 give plausible
  image dimensions, still unverified at this stage.
- Ten 1,280-byte entries each contain five nondecreasing 256-byte sequences.
  These look like lookup curves, not per-glyph advances. Their use is unknown.
- Two remaining entries are 320 and 512 bytes, with repeated 16-byte records.
  Their purpose is unknown.

`--details` includes these header hints. The decoder below was used to view the
image candidates and look for a font atlas.

### PSP Image Preview

`tools/pt2_image.py` decodes supported indexed PT2 images directly from the ISO
to PNG with Python's standard library. It supports observed versions `0100`,
`0101`, and `0102`. Modes `01` and `0B` use linear 8-bit and 4-bit palette
indices; modes `02` and `0C` use PSP 16-byte by 8-row tiles. Mode `02` produces
readable calendar and music-menu images; mode `0C` produces prerendered Japanese
paragraphs. Pixel layout is selected automatically; `--tiled` is a diagnostic
override.

Decompression checks output length, back-reference bounds, and descriptor
offsets. An optional unused `0000` or `FFFF` flag word is accepted only after a
complete 16-token group. The observed 480x360 images with 512x384 padded grids
are cropped to their declared canvas size. Other padding layouts are rejected.

```sh
mkdir -p font-trial/previews
python3 tools/pt2_image.py --path PSP_GAME/USRDIR/ETCDAT/dlginsrt.pt2 --output font-trial/previews/dialog.png
python3 tools/pt2_image.py --asset 603ed0c --output font-trial/previews/credits.png
python3 tools/audit_pt2.py --output font-trial/previews/full-audit
```

Use new output filenames. Previews are ignored by Git. The decoder does not
repack images or change the ISO.

The storage-media dialog decodes to readable Japanese UI. The audit tries all
1,291 image candidates and writes contact sheets and `report.json`, with asset
IDs, hashes, dimensions, sheet positions, and errors. Use a new output directory.
Decoded images still need a visual check.

### Archive Coverage and Limits

All 15,083 nonempty indexed extents in `image00.pak` were checked. The
15,821,022 bytes between and after those extents are all zero padding. No
additional unindexed asset was found in those gaps. No entry begins with the
checked common PGF, SFNT, PCF, or BDF header forms. This does not exclude a
custom or nested font format.

The remaining 12 entries are the ten possible lookup curves and two small
record arrays described above. None was identified as a font map. The archive
search alone could not tell us whether the game used a system font.

### Full Image Review Result

The full audit attempted all 1,291 recognized image candidates: 1,278 passed
the strict decoder and 13 failed with trailing compressed data. All 14 contact
sheets of successful images were reviewed. They show character sprites,
backgrounds, illustrations, UI, credits, effects, and prerendered text. No clear
dialogue glyph atlas was found, though thumbnails can miss small or unused regions.

The 13 failures each have a two-byte residual after a complete token group in
their second image part. Diagnostic previews that disregard those residuals
show backgrounds and illustrations, not an obvious glyph atlas. Those previews
do not count as successful strict decodes. The residual words are still rejected
because their meaning is unknown.

The archive search ended without a confirmed font asset. Runtime inspection
then provided the evidence below. The archive findings are not a reason to
replace system fonts or modify protected executables.

### Runtime Font Evidence

Later PPSSPP logs show internal font index zero opened
and used by `sceFontGetCharInfo` and `sceFontGetCharGlyphImage_Clip` for the
opening dialogue. The requested Japanese codepoints match the original opening;
probe case 4 requests full-width Latin codepoints on the same selected font index.
In this emulator setup, index zero matches `jpn0.pgf`. Other fonts are loaded
during library initialization, but these calls use index zero. This has not
been traced on a physical PSP.

API results captured on return to the game:

| Codepoint | Glyph | Bitmap width | Bitmap height | Horizontal advance |
| --- | --- | --- | --- | --- |
| U+FF49 | Full-width i | 4 | 15 | 18 |
| U+FF4D | Full-width m | 16 | 12 | 18 |
| U+FF37 | Full-width W | 18 | 15 | 18 |
| U+FF33 | Full-width S | 14 | 16 | 18 |

Advance is the signed 26.6 API value divided by 64, before the game's layout
and scaling. Narrow and wide full-width glyphs receive the same advance here;
their final screen positions have not been measured. The 24x24 clipping region
is not a horizontal advance measurement. These captures also do not give true
ASCII metrics, because of the conversion below.

### ASCII Conversion in the Runtime Renderer

Read-only PPSSPP disassembly shows ASCII conversion in the glyph builder at
`08897FDC`:

- `0889803C` through `08898064`: ASCII `A` through `Z` gain `821F` hex,
  producing CP932 `8260` through `8279` (full-width Latin capitals).
- `08898068` through `0889808C`: ASCII `a` through `z` gain `8220` hex,
  producing CP932 `8281` through `829A` (full-width Latin lowercase).
- `08898090` through `088980B4`: ASCII `0` through `9` gain `821F` hex,
  producing CP932 `824F` through `8258` (full-width digits).
- At `088981B0` the mapped code is passed to a character-code conversion
  function. Its result is then passed to `sceFontGetCharInfo` at `088981D8`.

The engine converts ASCII letters and digits to full-width before querying
the font. This explains the 28 unique API captures from the combined probe
without relying on the earlier cache hypothesis. Cache behavior still needs
separate checking.

The inspected output paths render into a 24x24 clipping region and copy 18x18
pixel regions to the destination. A font change or an ASCII-conversion bypass
has not been tested as a proportional-text fix. Layout advances, bearings,
baselines, and cache keys still need checking.

All addresses here are from the running v1.03 image in PPSSPP, not ISO offsets.
No instructions, registers, font files, or ISO data were changed during inspection.

### Layout and Cache Callers

A pointer to the glyph builder sits in a virtual dispatch table at `088F6BC4`
(table base `088F6BB8`). That is why a search for direct `jal` calls missed its
callers. The table holds data pointers, not instructions.

One text-layout path dispatches a glyph build indirectly at `08892C48`, with
the source character in `a1`. Its cache lookup calls `08878330`, which calls
`0887858C` to search/store a 16-bit character key. This inspected key lookup
compares the supplied key directly, without normalizing ASCII to full-width.
This caller has not yet been confirmed as the active dialogue path, and other
caches may behave differently.

In the same layout path, horizontal positioning advances using the word at
layout-object offset `24` hex (`08892EB8` through `08892EC4`), not a direct
per-glyph API advance. ASCII space (`20` hex) and ideographic space (`8140`
hex) take separate branches that both add that same word (`08892B90` through
`08892BB4`). Choosing ASCII spaces in case 4 therefore does not prove they are
narrower on screen. The photo-based preference was not an advance measurement.

Next steps, when font work resumes: confirm the active caller, inspect the
layout-object values, and measure final scaled positions. There is no executable
patch or working proportional renderer yet.

Format reference: [PrototypeToolset](https://github.com/xmoezzz/PrototypeToolset),
`ProtypePt2ToBMP.cpp`, blob `65409fae65f0cbc3d46185b10cedbebdc0f1d29e`.
The indexed variants were checked against this game's own assets. Some header
fields differ from the public converter's labels; in these assets the second
descriptor word is a payload offset, not a bit depth.

### LucaSystemTools Compatibility

Reviewed [wetor/LucaSystemTools](https://github.com/wetor/LucaSystemTools) at
commit `d84738a787619b77d5b8e49007b16ddbc0c6a74b`:

- `DatParser.cs` recognizes `0x04280102`, matching the 1,208 PT2-header assets.
  However, its color-type byte at offset 10 accepts `80`, `A8`, or `81` hex.
  This game uses `01` in 1,151 entries and `02` in 57 entries; all have `00`
  at offset 11. Both standalone PT2 files also use `01`. The unmodified parser
  would reject these color types despite the matching signature.
- `CZ2Parser.cs` requires the ASCII signature `CZ2` followed by NUL, which is
  different from this game's PT2 headers. Its source also labels it unfinished.
- `FontInfoParser.cs` describes ISLAND font metadata with a 6- or 8-byte header,
  three bytes per glyph, and two 131,072-byte Unicode tables. No archive entry
  matches that size formula using its own header fields. Compressed metadata or
  a different layout could still exist.
- The README targets Vita/Switch games and points to the successor
  [LuckSystem](https://github.com/wetor/LuckSystem). It does not confirm PSP support.

This review found no confirmed font metadata or successful image decode with
LucaSystemTools. It was used as a reference, not to rewrite game assets.
