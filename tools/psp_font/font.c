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

/* Use the same layout routine as the preview, with module-local storage. */
static unsigned int layout[] __attribute__((aligned(64))) = {LAYOUT_WORDS};
static const unsigned sites[] = {0x08897cf4, 0x08898284, 0x08898368, 0x08898408,
                                 0x0887f6d0, 0x0887f6d4, 0x0887f6b0, 0x0887f6b4};
static const unsigned stock[] = {0x0e238ed7, 0x0e238edb, 0x0e238edb, 0x0e238edb,
                                 0x850b0026, 0xad090004, 0x850b0026, 0xad090004};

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
                        0x08000000 | ((unsigned)&layout[PUNCT_INDEX] >> 2), 0};
    apply(words);
    return 0;
}

int module_stop(SceSize size, void *args) {
    apply(stock);
    return 0;
}
