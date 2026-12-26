"""Conservative ZIP local-header reader for archives missing a central directory.

Supports only stored/DEFLATE entries with explicit 32-bit sizes in local headers.
It never guesses offsets or missing bytes.
"""
import io
from pathlib import Path
import struct
import zipfile
import zlib

MAX_ENTRY = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_ENTRIES = 10000
LOCAL = b"PK\x03\x04"
CENTRAL = {b"PK\x01\x02", b"PK\x05\x06"}


class LocalZipReader:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries = []
        self.locations = {}
        self.trailing_issue = None
        total = 0
        with self.path.open("rb") as handle:
            while True:
                marker = handle.read(4)
                if not marker or marker in CENTRAL:
                    break
                if marker != LOCAL:
                    if self.entries:
                        self.trailing_issue = "unrecognized_tail"
                        break
                    raise zipfile.BadZipFile("Unrecognized local ZIP header; no offsets were guessed.")
                header = handle.read(26)
                if len(header) != 26:
                    if self.entries:
                        self.trailing_issue = "truncated_tail_header"
                        break
                    raise zipfile.BadZipFile("Truncated local ZIP header.")
                (_version, flags, method, _time, _date, crc, packed, size,
                 name_length, extra_length) = struct.unpack("<HHHHHIIIHH", header)
                if flags & (1 | 8) or method not in (0, 8) or packed == 0xFFFFFFFF or size == 0xFFFFFFFF:
                    if self.entries:
                        self.trailing_issue = "unsupported_tail_entry"
                        break
                    raise zipfile.BadZipFile("Local entry uses an unsupported descriptor, encryption or method.")
                if size > MAX_ENTRY or packed > MAX_ENTRY or total + size > MAX_TOTAL:
                    if self.entries:
                        self.trailing_issue = "oversized_tail_entry"
                        break
                    raise ValueError("Local entry exceeds the conservative salvage limit.")
                name_bytes = handle.read(name_length)
                extra = handle.read(extra_length)
                if len(name_bytes) != name_length or len(extra) != extra_length:
                    if self.entries:
                        self.trailing_issue = "truncated_tail_name"
                        break
                    raise zipfile.BadZipFile("Truncated local ZIP name or extra field.")
                try:
                    name = name_bytes.decode("utf-8" if flags & 0x800 else "cp437")
                except UnicodeError as error:
                    if self.entries:
                        self.trailing_issue = "unreadable_tail_name"
                        break
                    raise zipfile.BadZipFile("Unreadable local ZIP name.") from error
                info = zipfile.ZipInfo(name)
                info.file_size, info.compress_size, info.CRC = size, packed, crc
                info.compress_type, info.flag_bits = method, flags
                offset = handle.tell()
                if len(self.entries) >= MAX_ENTRIES:
                    raise ValueError("Too many local ZIP entries.")
                self.entries.append(info)
                self.locations[id(info)] = offset
                handle.seek(packed, 1)
                if handle.tell() > self.path.stat().st_size:
                    self.entries.pop()
                    self.locations.pop(id(info))
                    if self.entries:
                        self.trailing_issue = "truncated_tail_data"
                        break
                    raise zipfile.BadZipFile("Truncated compressed entry.")
                total += size
        if not self.entries:
            raise zipfile.BadZipFile("No complete local ZIP entries were found.")

    def infolist(self):
        return self.entries

    def getinfo(self, name):
        for info in self.entries:
            if info.filename == name:
                return info
        raise KeyError(name)

    def open(self, info):
        with self.path.open("rb") as handle:
            handle.seek(self.locations[id(info)])
            compressed = handle.read(info.compress_size)
        if len(compressed) != info.compress_size:
            raise zipfile.BadZipFile("Truncated compressed entry.")
        if info.compress_type == zipfile.ZIP_STORED:
            data = compressed
        else:
            decoder = zlib.decompressobj(-15)
            data = decoder.decompress(compressed, MAX_ENTRY + 1)
            if decoder.unconsumed_tail or not decoder.eof or decoder.unused_data:
                raise zipfile.BadZipFile("Incomplete or oversized DEFLATE entry.")
            data += decoder.flush()
        if len(data) != info.file_size or len(data) > MAX_ENTRY or zlib.crc32(data) != info.CRC:
            raise zipfile.BadZipFile("Local entry size or CRC mismatch.")
        return io.BytesIO(data)

    def __enter__(self):
        return self

    def __exit__(self, *_arguments):
        return False
