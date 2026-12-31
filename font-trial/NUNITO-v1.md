# Nunito v1 preview

Apply `Kud-Wafter-English-Nunito-v1.xdelta` to an **unmodified Japanese v1.03 ISO**.
The source SHA-256 is `ad54dd33ee20d7d73979039c58d20cb1dc1c7923628db5318d36a82699fa4a0f`.

```sh
xdelta3 -d -s "Japanese.iso" Kud-Wafter-English-Nunito-v1.xdelta "English-v1.iso"
```

Use the actual source filename and a new output path. Restart the game and
use New Game or an in-game save. Emulator save states can retain older font data.

The Latin letters and digits use Nunito SemiBold at 18px with one baseline.
The dialogue renderer targets a 1px reduction in line spacing by moving
the second line up 1px and the third up 2px. The offsets depend on the
game's relative line positions and still need visual checks on PSP and PPSSPP.
Check three-line dialogue with `b`, `p`, `g`, `j`, `q`, `y` and punctuation,
including the backlog. The English draft includes shortened captions.
