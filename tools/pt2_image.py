#!/usr/bin/env python3
"""Read-only decoder for observed paletted PSP PT2 images.

Container/LZ reference: xmoezzz/PrototypeToolset, ProtypePt2ToBMP.cpp,
blob 65409fae65f0cbc3d46185b10cedbebdc0f1d29e. PSP indexed variants are
validated separately against the local game's assets. No repacking support.
"""
import argparse
from pathlib import Path
import struct
import zlib

from inspect_tblpak import ROOT, parse_table
from kud_text import Iso


def decompress(data, expected):
    if len(data) < 4 or int.from_bytes(data[:3], 'little') != expected:
        raise ValueError('Compressed size header mismatch')
    if not 0 < expected <= 16 * 1024 * 1024:
        raise ValueError('Unsupported decompressed size')
    control = data[3]
    if control & 0xb0:
        raise ValueError('Unknown compression control flags')
    shift = control & 15
    mask = (1 << shift) - 1
    position = 4
    output = bytearray()

    def take(n):
        nonlocal position
        if position + n > len(data):
            raise ValueError('Truncated compressed stream')
        value = int.from_bytes(data[position:position + n], 'little')
        position += n
        return value

    while len(output) < expected:
        flags = take(2)
        used_slots = 0
        for bit in range(16):
            if len(output) == expected:
                break
            used_slots += 1
            if flags & (1 << bit):
                output.append(take(1))
                continue
            token = take(2)
            distance, length = token >> shift, token & mask
            if distance == 0:
                distance = take(2)
            if control & 0x40 and length == mask:
                length += take(1)
            length += 3
            if not 0 < distance <= len(output) or len(output) + length > expected:
                raise ValueError('Invalid compressed back-reference')
            start = len(output) - distance
            source = bytes(output[start:start + min(distance, length)])
            output.extend((source * ((length + len(source) - 1) // len(source)))[:length])
    if position != len(data):
        # Some observed encoders append an unused flag word after 16 tokens.
        if used_slots != 16 or data[position:] not in (b'\0\0', b'\xff\xff'):
            raise ValueError('Trailing compressed data')
    return bytes(output)


def unswizzle(data, stride, height):
    if stride % 16 or height % 8 or len(data) != stride * height:
        raise ValueError('Unsupported PSP tile dimensions')
    output = bytearray(len(data))
    src = 0
    for y in range(0, height, 8):
        for x in range(0, stride, 16):
            for row in range(8):
                dst = (y + row) * stride + x
                output[dst:dst + 16] = data[src:src + 16]
                src += 16
    return bytes(output)


def decode(data, tiled=None):
    if len(data) < 24:
        raise ValueError('Truncated PT2 header')
    version, offset, width, height = struct.unpack_from('<HHHH', data)
    if version not in (0x100, 0x101, 0x102) or not 0 < width * height <= 4 * 1024 * 1024:
        raise ValueError('Unsupported PT2 version or dimensions')
    palette_start = 40 if version == 0x102 else 24
    colors = (offset - palette_start) // 4
    if offset - palette_start not in (64, 1024) or len(data) < offset:
        raise ValueError('Unsupported palette size')
    modes = (1, 2) if colors == 256 else (11, 12)
    if data[10] not in modes or data[11] != 0:
        raise ValueError('Unsupported PT2 pixel mode')
    if tiled is None:
        tiled = data[10] in (2, 12)
    palette = data[palette_start:offset]
    nx, ny = data[8:10]
    if not nx or not ny:
        raise ValueError('Empty PT2 grid')
    parts = []
    pos = offset
    for _ in range(nx * ny):
        if pos + 16 > len(data):
            raise ValueError('Truncated PT2 descriptor')
        size, value, packed, w, h = struct.unpack_from('<IIIHH', data, pos)
        if size != 16 or not w or not h:
            raise ValueError('Unsupported PT2 descriptor')
        parts.append((value, packed, w, h))
        pos += size
    grid_width = sum(part[2] for part in parts[:nx])
    grid_height = sum(parts[row * nx][3] for row in range(ny))
    if (grid_width, grid_height) != (width, height):
        if (width, height, grid_width, grid_height) != (480, 360, 512, 384):
            raise ValueError('Unsupported padded PT2 dimensions')
    pixels = bytearray(width * height * 4)
    tables = [bytes(palette[i * 4 + channel] for i in range(colors))
              + b'\0' * (256 - colors) for channel in range(4)]
    y = 0
    for row in range(ny):
        x = 0
        row_height = parts[row * nx][3]
        for column in range(nx):
            value, packed, w, h = parts[row * nx + column]
            if h != row_height or x + w > grid_width or y + h > grid_height:
                raise ValueError('Invalid PT2 grid coverage')
            if value != pos:
                raise ValueError('Unexpected PT2 depth or data offset')
            if pos + packed > len(data):
                raise ValueError('Truncated PT2 payload')
            if colors == 16 and w % 2:
                raise ValueError('Unsupported odd 4-bit width')
            stride = w if colors == 256 else w // 2
            indices = decompress(data[pos:pos + packed], stride * h)
            if tiled:
                indices = unswizzle(indices, stride, h)
            if colors == 16:
                indices = bytes(n for b in indices for n in (b & 15, b >> 4))
            rgba = bytearray(w * h * 4)
            for channel in range(4):
                rgba[channel::4] = indices.translate(tables[channel])
            for dy in range(min(h, height - y)):
                line = rgba[dy * w * 4:(dy * w + max(0, min(w, width - x))) * 4]
                start = ((y + dy) * width + x) * 4
                pixels[start:start + len(line)] = line
            pos += packed
            x += w
        if x != grid_width:
            raise ValueError('Incomplete PT2 grid row')
        y += row_height
    if y != grid_height or pos != len(data):
        raise ValueError('Incomplete PT2 image or trailing bytes')
    return width, height, bytes(pixels)


def png_bytes(width, height, rgba):
    if len(rgba) != width * height * 4:
        raise ValueError('Pixel size mismatch')
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    scanlines = b''.join(b'\0' + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(scanlines)) + chunk(b'IEND', b''))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=ROOT / '3119 - Kud Wafter - Converted Edition (Japan) (v1.03).iso')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--asset', help='Hex asset ID in image.tbl')
    source.add_argument('--path', help='Standalone PT2 path inside ISO')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tiled', action='store_const', const=True, default=None,
                        help='Diagnostic: force PSP tile conversion; default follows pixel mode')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists')
    with Iso(args.iso) as iso:
        if args.path:
            entry = iso.find(args.path)
            data = iso.read(entry['offset'], entry['size'])
        else:
            entry = iso.find('PSP_GAME/USRDIR/image.tbl')
            package_id, entries = parse_table(iso.read(entry['offset'], entry['size']))
            matches = [e for e in entries if int(e['id'], 16) == int(args.asset, 16)]
            if len(matches) != 1 or matches[0]['package'] != 0:
                raise ValueError('Unknown, duplicate, or unsupported asset')
            entry = matches[0]
            pak = iso.find('PSP_GAME/USRDIR/image00.pak')
            if iso.read(pak['offset'], 8) != b'\x44\x01\x10\x00' + package_id:
                raise ValueError('Package header mismatch')
            if entry['offset'] < 2048 or entry['offset'] + entry['size'] > pak['size']:
                raise ValueError('Asset outside package')
            data = iso.read(pak['offset'] + entry['offset'], entry['size'])
    w, h, rgba = decode(data, args.tiled)
    with args.output.open('xb') as handle:
        handle.write(png_bytes(w, h, rgba))
    print(f'Wrote {w}x{h} PNG: {args.output}')


if __name__ == '__main__':
    main()
