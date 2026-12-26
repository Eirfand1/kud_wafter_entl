TARGET = nunito
OBJS = font.o cursor.o
BUILD_PRX = 1
LDFLAGS = -nostartfiles -Wl,-e,module_start
CFLAGS = -Os -G0 -Wall -fno-builtin
PRX_EXPORTS = exports.exp
PSPSDK := $(shell psp-config --pspsdk-path)
include $(PSPSDK)/lib/build.mak
font.o: letters.h
