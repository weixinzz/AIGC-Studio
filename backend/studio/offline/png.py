"""Read the prompt JSON stored in an uncompressed PNG tEXt chunk (stdlib only)."""

import json
import struct
import zlib
from pathlib import Path

MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_CHUNKS = 4096

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PROMPT_KEYWORD = b"prompt"

_UINT32 = struct.Struct(">I")


def read_prompt(path: Path) -> dict:
    prompt_text: bytes | None = None
    metadata_bytes = 0
    chunk_count = 0

    with Path(path).open("rb") as handle:
        if handle.read(len(_SIGNATURE)) != _SIGNATURE:
            raise ValueError("not a PNG file")

        while True:
            header = handle.read(8)
            if len(header) < 8:
                raise ValueError("truncated PNG file")
            chunk_count += 1
            if chunk_count > MAX_CHUNKS:
                raise ValueError("PNG chunk count exceeds limit")

            length = _UINT32.unpack(header[:4])[0]
            ctype = header[4:]
            if ctype == b"IEND":
                if length or handle.read(4) != _UINT32.pack(zlib.crc32(ctype) & 0xFFFFFFFF):
                    raise ValueError("invalid PNG end")
                break

            if ctype == b"tEXt":
                if metadata_bytes + length > MAX_METADATA_BYTES:
                    raise ValueError("PNG text metadata exceeds size limit")
                data = handle.read(length)
                stored_crc = handle.read(4)
                if len(data) < length or len(stored_crc) < 4:
                    raise ValueError("truncated PNG file")
                if _UINT32.unpack(stored_crc)[0] != zlib.crc32(ctype + data) & 0xFFFFFFFF:
                    raise ValueError("PNG tEXt chunk CRC mismatch")
                metadata_bytes += length
                keyword, separator, text = data.partition(b"\x00")
                if separator and keyword == _PROMPT_KEYWORD:
                    if prompt_text is not None:
                        raise ValueError("duplicate prompt tEXt chunk")
                    prompt_text = text
            else:
                handle.seek(length + 4, 1)

    if prompt_text is None:
        raise ValueError("missing prompt tEXt chunk")
    try:
        prompt = json.loads(prompt_text.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("invalid prompt JSON") from None
    if not isinstance(prompt, dict):
        raise ValueError("prompt metadata is not a JSON object")
    return prompt
