"""Append enlarged script extents to a separate ISO9660 image and audit it."""
import hashlib
import os
from pathlib import Path
import shutil

from kud_text import Iso, SCRIPT_DIR, SECTOR


def both_endian(value):
    return value.to_bytes(4, 'little') + value.to_bytes(4, 'big')


def font_directory_edit(iso, position, module):
    """Keep the original library as kudfont.prx alongside the Nunito module."""
    for path, digest in (
        ('PSP_GAME/SYSDIR/EBOOT.BIN', 'b481f016bf55edfb56652540ce82c7fcb88ae6a6d1729bc176ae79c24d590b4a'),
        ('PSP_GAME/USRDIR/module', '67bbd571e6b4683b52d5823d1c09bf135d3eee243fb638fed51bbcb1447ec38b'),
    ):
        entry = iso.find(path)
        data = iso.read(entry['offset'], entry['size'])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'Unsupported Nunito build: {path}')
    if not module.startswith(b'\x7fELF') or b'KudNunito\0' not in module:
        raise ValueError('Expected the KudNunito user module')
    start = 96
    old = data[start:start + 58]
    assert old[33:44] == b'libfont.prx'
    new = old[:2] + both_endian(position // SECTOR) + both_endian(len(module)) + old[18:]
    directory = data[:start] + old.replace(b'libfont.prx', b'kudfont.prx') + new + data[start + 58:-58]
    return entry['offset'], directory


def plan_extents(iso_path, replacements, *, font_module=None):
    size = Path(iso_path).stat().st_size
    if size % SECTOR:
        raise ValueError('Source ISO is not sector-aligned')
    if not replacements:
        raise ValueError('No rebuilt scripts')
    edits = []
    appended = []
    position = size
    with Iso(iso_path) as iso:
        pvd = iso.read(16 * SECTOR, SECTOR)
        sectors = size // SECTOR
        if pvd[80:88] != both_endian(sectors):
            raise ValueError('Volume size does not match physical ISO size')
        # This writer deliberately supports only a single primary namespace.
        terminated = False
        for sector in range(17, 32):
            descriptor = iso.read(sector * SECTOR, SECTOR)
            if descriptor[1:7] != b'CD001\x01':
                raise ValueError('Unexpected volume descriptor')
            if descriptor[0] == 255:
                terminated = True
                break
            raise ValueError('Additional volume namespaces/descriptors are unsupported')
        if not terminated:
            raise ValueError('Volume descriptor terminator missing')
        for path, data in sorted(replacements.items()):
            if (not path.startswith(SCRIPT_DIR + '/') or '/' in path[len(SCRIPT_DIR) + 1:]
                    or not path.endswith('.psb') or not isinstance(data, bytes) or not data):
                raise ValueError('Only nonempty SCR script files may be relocated')
            entry = iso.find(path)
            if entry['directory']:
                raise ValueError('Cannot replace a directory')
            edits.append((entry['record_offset'] + 2,
                          both_endian(position // SECTOR) + both_endian(len(data))))
            padded_size = ((len(data) + SECTOR - 1) // SECTOR) * SECTOR
            appended.append({'path': path, 'offset': position, 'data': data,
                             'padded_size': padded_size})
            position += padded_size
        if font_module is not None:
            edits.append(font_directory_edit(iso, position, font_module))
            padded_size = (len(font_module) + SECTOR - 1) // SECTOR * SECTOR
            appended.append({'path': 'PSP_GAME/USRDIR/module/libfont.prx',
                             'offset': position, 'data': font_module, 'padded_size': padded_size})
            position += padded_size
    if position // SECTOR > 0xffffffff:
        raise ValueError('ISO extent limit exceeded')
    edits.append((16 * SECTOR + 80, both_endian(position // SECTOR)))
    return sorted(edits), appended, position


def audit_rebuilt_iso(source_path, output_path, edits, appended, final_size):
    if Path(output_path).stat().st_size != final_size:
        raise ValueError('Rebuilt ISO size mismatch')
    original_size = Path(source_path).stat().st_size
    with Path(source_path).open('rb') as source, Path(output_path).open('rb') as output:
        position = 0
        for offset, payload in [*edits, (original_size, b'')]:
            remaining = offset - position
            if remaining < 0:
                raise ValueError('Overlapping ISO metadata edits')
            while remaining:
                length = min(8 * 1024 * 1024, remaining)
                if source.read(length) != output.read(length):
                    raise ValueError('Unapproved change to original ISO data')
                remaining -= length
            if output.read(len(payload)) != payload:
                raise ValueError('ISO metadata edit differs from expected bytes')
            source.seek(len(payload), 1)
            position = offset + len(payload)
        for item in appended:
            output.seek(item['offset'])
            if output.read(len(item['data'])) != item['data']:
                raise ValueError('Appended script content mismatch')
            padding = item['padded_size'] - len(item['data'])
            if output.read(padding) != b'\0' * padding:
                raise ValueError('Unexpected appended-sector padding')
    with Iso(output_path) as iso:
        for item in appended:
            entry = iso.find(item['path'])
            if entry['offset'] != item['offset'] or entry['size'] != len(item['data']):
                raise ValueError('ISO file lookup did not find the rebuilt extent')
            if item['path'] == 'PSP_GAME/USRDIR/module/libfont.prx':
                backup = iso.find('PSP_GAME/USRDIR/module/kudfont.prx')
                with Iso(source_path) as source:
                    original = source.find(item['path'])
                    if source.read(original['offset'], original['size']) != iso.read(
                            backup['offset'], backup['size']):
                        raise ValueError('Original font library was not preserved')


def build_iso(source_path, output_path, replacements, *, font_module=None):
    output_path = Path(output_path)
    if output_path.resolve() == Path(source_path).resolve():
        raise ValueError('Refusing to overwrite source ISO')
    edits, appended, final_size = plan_extents(source_path, replacements, font_module=font_module)
    if output_path.exists():
        raise ValueError('Output already exists; use a new filename')
    if shutil.disk_usage(output_path.parent).free < final_size + 256 * 1024 * 1024:
        raise ValueError('Insufficient space for rebuilt ISO plus 256 MiB safety margin')
    with Path(source_path).open('rb') as source, output_path.open('xb') as output:
        shutil.copyfileobj(source, output, 8 * 1024 * 1024)
        for item in appended:
            if output.tell() != item['offset']:
                raise ValueError('Append alignment mismatch')
            output.write(item['data'])
            output.write(b'\0' * (item['padded_size'] - len(item['data'])))
        for offset, payload in edits:
            output.seek(offset)
            output.write(payload)
        output.flush()
        os.fsync(output.fileno())
    audit_rebuilt_iso(source_path, output_path, edits, appended, final_size)
    return {'output_bytes': final_size, 'appended_bytes': final_size - Path(source_path).stat().st_size,
            'scripts_relocated': len(replacements), 'metadata_edits': len(edits)}
