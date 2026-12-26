/* ULJM06264 v1.03 only. User-mode dialogue font for the disc build. */
#include <pspkernel.h>

PSP_MODULE_INFO("KudNunito", PSP_MODULE_USER, 1, 0);

#include "letters.h"

typedef struct {
    int format, x, y;
    unsigned short width, height, stride, reserved;
    unsigned char *pixels;
} Glyph;

typedef int (*Clip)(int, unsigned, Glyph *, int, int, int, int);
typedef int (*NewLib)(void *, int *);
static int original = -1;

/* The game's next call runs outside module_start, on its own thread. */
static int new_library(void *params, int *error) {
    if (original < 0) {
        int status;
        original = sceKernelLoadModule("disc0:/PSP_GAME/USRDIR/module/kudfont.prx", 0, NULL);
        if (original < 0 || sceKernelStartModule(original, 0, NULL, &status, NULL) < 0) {
            *error = -1;
            return 0;
        }
    }
    return ((NewLib)0x088e3b5c)(params, error);
}

static int draw(int font, unsigned c, Glyph *g, int x, int y, int w, int h) {
    unsigned i = 62;
    if (c >= 0xff10 && c <= 0xff19) i = c - 0xff10;
    if (c >= 0xff21 && c <= 0xff3a) i = c - 0xff21 + 10;
    if (c >= 0xff41 && c <= 0xff5a) i = c - 0xff41 + 36;
    if (i >= 62 || g->width != 24 || g->height != 24 ||
        !((g->format == 0 && g->stride == 12) || (g->format == 2 && g->stride == 24)))
        return ((Clip)0x088e3b6c)(font, c, g, x, y, w, h);
    /* The game clears this scratch image before every glyph. */
    unsigned char *row = g->pixels + (3 + skips[i]) * g->stride;
    for (int j = 0; j < 18; j++, row += g->stride) {
        for (int k = 0; k < 9; k++) {
            unsigned p = letters[i][j * 9 + k];
            if (!g->format) row[k] = p;
            else {
                row[k * 2] = (p & 15) * 17;
                row[k * 2 + 1] = (p >> 4) * 17;
            }
        }
    }
    return 0;
}

typedef struct {
    int flags, x, y, width, height, extra[4];
    unsigned short key;
    short advance;
    int tail[2];
} Record;
_Static_assert(sizeof(Record) == 48, "Unexpected text record layout");

extern void nunito_cursor(void);
extern void nunito_uv(void);

/* Adjust the cursor before the engine decides whether the next glyph fits.
 * The parser folds an ASCII space into the preceding advance after this call. */
int nunito_advance(int next, unsigned char *state) {
    Record *r = (Record *)(state + 0xc4);
    const signed char *widths = nunito_layout + HEADER_SIZE;
    int old = r->advance;
    if (r->height != 15) return next;
    if (r->key == 32 && old == 7) {
        r->advance = 9;
        return next + 2;
    }
    if (r->width != 15 || (old != 15 && old != 7)) return next;
    unsigned c = r->key;
    if (c >= 0x8140 && c < 0x8180) {
        if (old == 7 && c != 0x8143 && c != 0x8144) return next;
        r->advance = widths[c - 0x8140];
    } else if (c >= 0x824f && c <= 0x829a && old == 15) {
        r->advance = widths[c - 0x8200];
        Record *first = *(Record **)(state + 0x18);
        Record *end = *(Record **)(state + 0x1c);
        if (next > old && end > first) {
            Record *prev = end - 1;
            unsigned p = prev->key;
            /* A folded space or a new line breaks the kerning pair. */
            if (prev->height == 15 && p >= 0x824f && p <= 0x829a &&
                prev->advance == widths[p - 0x8200]) {
                int adjust = widths[WIDTH_COUNT + (p - 0x824f) * STRIDE + c - 0x824f];
                prev->advance += adjust;
                next += adjust;
            }
        }
    }
    return next + r->advance - old;
}

/* The final layout pass applies bearings and the separate name metrics. */
static unsigned int layout[] __attribute__((aligned(64))) = {LAYOUT_WORDS};
static const unsigned sites[] = {0x08897cf4, 0x08898284, 0x08898368, 0x08898408,
                                 0x0887f6d0, 0x0887f6d4, 0x0887dc04, 0x0887dc08,
                                 0x088936f0, 0x088936f4};
static const unsigned stock[] = {0x0e238ed7, 0x0e238edb, 0x0e238edb, 0x0e238edb,
                                 0x850b0026, 0xad090004, 0xafc40094, 0x12800005,
                                 0xe48c0004, 0x96040024};

static void apply(const unsigned *words) {
    for (unsigned i = 0; i < sizeof(sites) / sizeof(*sites); i++)
        *(volatile unsigned *)sites[i] = words[i];
    sceKernelDcacheWritebackAll();
    sceKernelIcacheInvalidateAll();
}

static void bind_metrics(unsigned *code, const unsigned char *table) {
    unsigned addr = (unsigned)table;
    code[16] = 0x3c020000 | ((addr + 0x8000) >> 16);
    code[18] = 0x81620000 | ((addr + 1) & 65535);
    code[19] = 0x816b0000 | (addr & 65535);
}

int module_start(SceSize size, void *args) {
    for (unsigned i = 0; i < sizeof(sites) / sizeof(*sites); i++)
        if (*(volatile unsigned *)sites[i] != stock[i]) return 1;
    bind_metrics(layout, metrics);
    bind_metrics(layout + NAME_INDEX, name_metrics);
    unsigned clip = 0x0c000000 | ((unsigned)draw >> 2);
    unsigned words[] = {0x0c000000 | ((unsigned)new_library >> 2), clip, clip, clip,
                        0x08000000 | ((unsigned)layout >> 2), 0x8d0b000c,
                        0x08000000 | ((unsigned)nunito_cursor >> 2), 0,
                        0x08000000 | ((unsigned)nunito_uv >> 2), 0xe48c0004};
    apply(words);
    return 0;
}

int module_stop(SceSize size, void *args) {
    apply(stock);
    return 0;
}
