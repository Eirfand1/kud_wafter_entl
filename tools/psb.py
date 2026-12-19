"""Experimental relocation for this game's unencrypted inline script format.

Only string records, the observed jump operands, and entry-point offsets move.
Unknown opcodes/record forms are rejected, not guessed. Executables are untouched.
"""
from dataclasses import dataclass

BASE = 0x418
OPS = set(bytes.fromhex(
    '01 09 0a 0c 0d 0e 0f 10 11 12 14 16 18 1b 1e 1f 20 21 23 24 26 '
    '30 31 38 39 3a 3b 40 44 49 4a 4b 50 53 54 '
    'a2 a3 a4 b0 b1 b5 b8 b9 ba bb bd be bf'))
BRANCHES = {0x0d, 0xa3}


@dataclass(frozen=True)
class Token:
    offset: int
    opcode: int
    raw: bytes

    @property
    def payload(self):
        return self.raw[3:]

    @property
    def is_string(self):
        return self.opcode == 0xf0 and self.payload[:1] == b'\x02'


def parse(data):
    if len(data) < BASE or data[:4] != b'\x04\x18\x01\x00':
        raise ValueError('Unsupported PSB header')
    tokens = []
    position = BASE
    while position < len(data):
        opcode = data[position]
        if opcode in (0xf0, 0xf1):
            if position + 3 > len(data):
                raise ValueError('Truncated packet header')
            size = int.from_bytes(data[position + 1:position + 3], 'big')
            end = position + 3 + size
            if size < 1 or end > len(data):
                raise ValueError(f'Invalid packet at {position:#x}')
            raw = data[position:end]
            payload = raw[3:]
            if opcode == 0xf1:
                if size != 4:
                    raise ValueError('Unsupported message-marker packet')
            elif payload[0] == 1:
                if size != 5:
                    raise ValueError('Unsupported integer packet')
            elif payload[0] == 2:
                if size < 4 or payload[-1] or int.from_bytes(payload[1:3], 'big') != size - 4:
                    raise ValueError('Invalid inline string packet')
                if b'\0' in payload[3:-1]:
                    raise ValueError('Embedded string terminator')
            elif payload[0] in (3, 4, 5):
                if size != 1:
                    raise ValueError('Unsupported constant packet')
            else:
                raise ValueError('Unsupported value packet type')
        elif opcode in OPS:
            end = position + 1
            raw = data[position:end]
        else:
            raise ValueError(f'Unknown opcode {opcode:#x} at {position:#x}')
        tokens.append(Token(position, opcode, raw))
        position = end
    boundaries = {token.offset: token for token in tokens}
    for index, token in enumerate(tokens):
        if token.opcode in BRANCHES:
            if index == 0:
                raise ValueError('Branch without an immediate operand')
            previous = tokens[index - 1]
            if previous.opcode != 0xf0 or previous.payload[:1] != b'\x01':
                raise ValueError('Unsupported computed branch; relocation refused')
            target = BASE + int.from_bytes(previous.payload[1:], 'big')
            if target not in boundaries or boundaries[target].opcode != 0xa4:
                raise ValueError('Branch target is not a label boundary')
    for position in range(16, 0x410, 4):
        relative = int.from_bytes(data[position:position + 4], 'big')
        if relative and (BASE + relative not in boundaries or boundaries[BASE + relative].opcode != 0xa4):
            raise ValueError('Header entry point is not a label boundary')
    capacity = int.from_bytes(data[12:16], 'big')
    for token in tokens:
        if token.opcode == 0xf1 and int.from_bytes(token.payload, 'big') >= capacity:
            raise ValueError('Message ID exceeds header capacity')
    return tokens


def string_packet(raw):
    if not isinstance(raw, bytes) or b'\0' in raw or len(raw) > 65531:
        raise ValueError('String must be bytes without NUL, at most 65531 bytes')
    raw.decode('cp932')
    payload = b'\x02' + len(raw).to_bytes(2, 'big') + raw + b'\0'
    return b'\xf0' + len(payload).to_bytes(2, 'big') + payload


def rebuild(source, replacements):
    tokens = parse(source)
    by_offset = {token.offset: token for token in tokens}
    for offset in replacements:
        if offset not in by_offset or not by_offset[offset].is_string:
            raise ValueError('Only complete existing inline string records may be replaced')
    packets = [string_packet(replacements[token.offset]) if token.offset in replacements else token.raw
               for token in tokens]
    positions = {}
    new_position = BASE
    for token, packet in zip(tokens, packets):
        positions[token.offset] = new_position
        new_position += len(packet)
    header = bytearray(source[:BASE])
    entries_changed = 0
    for position in range(16, 0x410, 4):
        relative = int.from_bytes(source[position:position + 4], 'big')
        if relative:
            relocated = positions[BASE + relative] - BASE
            header[position:position + 4] = relocated.to_bytes(4, 'big')
            entries_changed += relocated != relative
    branches_changed = 0
    branch_operands = set()
    for index, token in enumerate(tokens):
        if token.opcode not in BRANCHES:
            continue
        operand = tokens[index - 1]
        relative = int.from_bytes(operand.payload[1:], 'big')
        relocated = positions[BASE + relative] - BASE
        packets[index - 1] = b'\xf0\x00\x05\x01' + relocated.to_bytes(4, 'big')
        branches_changed += relocated != relative
        branch_operands.add(index - 1)
    result = bytes(header) + b''.join(packets)
    # Re-parse the result and require unchanged instruction identities. Only
    # string packets and explicitly identified branch operands can differ.
    rebuilt = parse(result)
    if len(rebuilt) != len(tokens):
        raise ValueError('Instruction count changed')
    ordinal = {token.offset: index for index, token in enumerate(tokens)}
    new_ordinal = {token.offset: index for index, token in enumerate(rebuilt)}
    for index, (old, new) in enumerate(zip(tokens, rebuilt)):
        if old.opcode != new.opcode:
            raise ValueError('Instruction identity changed')
        if old.offset in replacements:
            if new.payload[3:-1] != replacements[old.offset]:
                raise ValueError('Replacement string changed during assembly')
        elif index in branch_operands:
            old_target = BASE + int.from_bytes(old.payload[1:], 'big')
            new_target = BASE + int.from_bytes(new.payload[1:], 'big')
            if ordinal[old_target] != new_ordinal[new_target]:
                raise ValueError('Branch destination instruction changed')
        elif old.raw != new.raw:
            raise ValueError('Unexpected non-text instruction change')
    return result, {'old_size': len(source), 'new_size': len(result),
                    'strings_replaced': len(replacements),
                    'branches_relocated': branches_changed,
                    'entry_points_relocated': entries_changed,
                    'instructions': len(tokens)}
