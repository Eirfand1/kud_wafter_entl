"""Inspect or preview case 4 in a paused local PPSSPP typography probe."""
import argparse
import base64
import json
import struct

from typography_probe import SAMPLE, encode_trial_text

PC = 0x088933CC
STRIDE = 0x30
COUNT = sum(len(line.replace(' ', '')) for line in SAMPLE)
SIZE = (COUNT + 1) * STRIDE
# Experimental advances in PSP pixels. Keep the original 15x15 texture quads.
ADVANCE = {'i': 6, 'j': 9, 'W': 17, 'm': 16, "'": 8, '!': 8, '1': 11,
           'g': 13, 'p': 13, 'q': 13, 'y': 13}


def preview(data):
    if len(data) != SIZE or struct.unpack_from('<H', data, COUNT * STRIDE + 36)[0]:
        raise ValueError('Unexpected probe length')
    result = bytearray(data)
    offset = 0
    positions = []
    for line, text in enumerate(SAMPLE):
        old = new = 0
        for index, char in enumerate(text):
            if char == ' ':
                old += 7
                new += 7
                continue
            code = int.from_bytes(encode_trial_text(char, 'fullwidth'), 'big')
            step = 22 if text[index + 1:index + 2] == ' ' else 15
            if (struct.unpack_from('<5i', data, offset + 4) != (old, line * 23, 15, 15, 3)
                    or struct.unpack_from('<HH', data, offset + 36) != (code, step)):
                raise ValueError(f'Expected unchanged case 4 at glyph {offset // STRIDE}')
            width = ADVANCE.get(char, 15)
            x = new + (width - 15) // 2
            struct.pack_into('<i', result, offset + 4, x)
            positions.append((line, char, old, x))
            old += 15
            new += width
            offset += STRIDE
    return bytes(result), positions


def inspect_layout(call, apply=False):
    def read(address, size):
        return base64.b64decode(call('memory.read', address=address, size=size)['base64'])

    def register(name):
        return call('cpu.getReg', name=name)['uintValue']

    game = call('game.status')['game'] or {}
    status = call('cpu.status')
    if (game.get('id'), game.get('version')) != ('ULJM06264', '1.03'):
        raise ValueError('Expected Kud Wafter v1.03')
    if not status['stepping'] or status['pc'] != PC or register('s2') != 0:
        raise ValueError('Pause at 088933CC with s2 == 0 on message 4')
    address = register('s0')
    if not (0x08800000 <= address <= 0x0A000000 - SIZE and address % 4 == 0
            and read(PC, 8) == bytes.fromhex('cce0210e2528c002')):
        raise ValueError('Unexpected renderer or record pointer')
    original = read(address, SIZE)
    modified, positions = preview(original)
    if apply:
        current = call('cpu.status')
        if (not current['stepping'] or current['pc'] != PC or register('s0') != address
                or read(address, SIZE) != original):
            raise ValueError('Layout changed during inspection')
        call('memory.write', address=address, base64=base64.b64encode(modified).decode())
        if read(address, SIZE) != modified:
            raise RuntimeError('Preview readback mismatch; restart the probe')
    return positions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=45317)
    parser.add_argument('--apply', action='store_true', help='Change temporary glyph X positions in RAM')
    args = parser.parse_args()
    from websockets.sync.client import connect
    with connect(f'ws://127.0.0.1:{args.port}/debugger',
                 subprotocols=['debugger.ppsspp.org']) as socket:
        def call(event, **kwargs):
            socket.send(json.dumps(dict(event=event, **kwargs)))
            while True:
                reply = json.loads(socket.recv(timeout=5))
                if reply['event'] == 'error':
                    raise RuntimeError(reply['message'])
                if reply['event'] == event:
                    return reply
        rows = inspect_layout(call, args.apply)
    print('line glyph original_x preview_x')
    for row in rows:
        print(*row)
    print('Preview applied in RAM' if args.apply else 'Read only')


if __name__ == '__main__':
    main()
