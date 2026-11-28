"""Independent protocol primitives; no vendor SDK required."""
from dataclasses import dataclass
from binascii import crc_hqx
import struct
from datetime import datetime, timedelta, timezone

MAGIC = 0x5A
MAX_PAYLOAD = 32767  # Android reader uses signed short; conservative compatibility bound
SERVICE = '0000ae20-0000-1000-8000-00805f9b34fb'
WRITE = SERVICE.replace('ae20','ae21')
NOTIFY = SERVICE.replace('ae20','ae22')
KEY = SERVICE.replace('ae20','ae23')
OTA = SERVICE.replace('ae20','ae24')
TCP_ENDPOINT = ('192.168.1.1', 27689)

@dataclass(frozen=True)
class Frame:
    seq: int
    payload: bytes

    def encode(self) -> bytes:
        if not 0 <= self.seq <= 255 or not 1 <= len(self.payload) <= MAX_PAYLOAD:
            raise ValueError('invalid sequence or payload length')
        body = struct.pack('<H', len(self.payload)) + self.payload
        return bytes((MAGIC, self.seq)) + struct.pack('<H', crc_hqx(body, 0)) + body

    @classmethod
    def decode(cls, raw: bytes) -> 'Frame':
        if len(raw) < 7 or raw[0] != MAGIC:
            raise ValueError('invalid frame header')
        crc, length = struct.unpack_from('<HH', raw, 2)
        if not 1 <= length <= MAX_PAYLOAD or len(raw) != length + 6:
            raise ValueError('invalid frame length')
        if crc_hqx(raw[4:], 0) != crc:
            raise ValueError('CRC mismatch')
        return cls(raw[1], bytes(raw[6:]))

class Decoder:
    """One instance per byte stream; reset on disconnect/timeout."""
    def __init__(self):
        self.buffer = bytearray()
        self.discarded = 0

    def reset(self):
        self.buffer.clear()

    def feed(self, chunk: bytes) -> list[Frame]:
        self.buffer.extend(chunk)
        out = []
        while self.buffer:
            i = self.buffer.find(b'\x5a')
            if i < 0:
                self.discarded += len(self.buffer); self.buffer.clear(); break
            if i:
                self.discarded += i; del self.buffer[:i]
            if len(self.buffer) < 6:
                break
            length = int.from_bytes(self.buffer[4:6], 'little')
            if not 1 <= length <= MAX_PAYLOAD:
                self.discarded += 1; del self.buffer[0]; continue
            end = 6 + length
            if len(self.buffer) < end:
                break
            try:
                frame = Frame.decode(bytes(self.buffer[:end]))
            except ValueError:
                self.discarded += 1; del self.buffer[0]; continue
            out.append(frame); del self.buffer[:end]
        return out

class Sequence:
    def __init__(self): self.value = 0
    def next(self):
        result = self.value; self.value = (self.value + 1) % 256; return result

def command(kind: int, cmd: int, params: bytes = b'') -> bytes:
    return bytes((kind, cmd)) + params

def ack_candidates(received_seq: int, outgoing_seq: int) -> tuple[Frame, Frame]:
    """Documentation variant then Android helper variant. Do not auto-send."""
    return Frame(received_seq, b'\x03'), Frame(outgoing_seq, bytes((3, received_seq)))

def clock_payload(value: datetime) -> bytes:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware datetime required')
    d = value.astimezone(timezone(timedelta(hours=8)))
    return command(0, 0, struct.pack('<HBBBBB', d.year,d.month,d.day,d.hour,d.minute,d.second))

def import_payload(filename: str, offset: int = 0) -> bytes:
    # Wire name must be the exact device name, not a local path.
    if not filename or any(c in filename for c in ('\x00','/','\\')):
        raise ValueError('invalid device filename')
    return command(2, 2, struct.pack('<I', offset) + filename.encode('ascii'))

@dataclass(frozen=True)
class Recording:
    duration_s: int
    size_bytes: int
    wire_name: str
    request_name: str

def parse_file_list(params: bytes) -> list[Recording]:
    if len(params) < 4: raise ValueError('truncated count')
    count = int.from_bytes(params[:4], 'big')
    remainder = len(params) - 4
    if not count:
        if remainder: raise ValueError('unexpected data for empty list')
        return []
    if remainder % count or remainder // count < 28:
        raise ValueError('invalid file record lengths')
    stride = remainder // count
    result = []
    for i in range(count):
        pos = 4 + stride*i
        seconds, size = struct.unpack_from('>II', params, pos)
        name = params[pos+8:pos+stride].split(b'\0',1)[0].decode('ascii')
        if not name or '/' in name or '\\' in name: raise ValueError('invalid device filename')
        normalized = name if name.lower().endswith('.opus') else name.rstrip('.') + '.opus'
        result.append(Recording(seconds,size,name,normalized))
    return result

def decode_advertisement(vendor_data: bytes) -> tuple[int, str]:
    """Input exactly seven vendor bytes, excluding any OS company-ID prefix."""
    if len(vendor_data) != 7: raise ValueError('expected category and six MAC bytes')
    raw = bytes(x ^ 0x35 for x in vendor_data)
    return raw[0], ':'.join(f'{x:02X}' for x in raw[1:])

# Deliberately narrow read-only diagnostic command set.
QUERIES = {
    'battery': (0,3,0,4), 'capacity': (0,1,0,2),
    'firmware': (0,10,0,11), 'record-state': (3,19,3,20),
    'gain': (3,25,3,26), 'low-power': (0,25,0,26),
    'files': (2,0,2,18),
}
