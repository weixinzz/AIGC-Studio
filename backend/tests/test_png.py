import json
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio.offline.png import read_prompt

SIG = b"\x89PNG\r\n\x1a\n"
MIB = 1024 * 1024


def _chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def _ihdr() -> bytes:
    return _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))


def _idat(size: int) -> bytes:
    return _chunk(b"IDAT", b"\x00" + b"\xff" * size)


def _text(keyword: bytes, text: bytes) -> bytes:
    return _chunk(b"tEXt", keyword + b"\x00" + text)


def _png(*body: bytes) -> bytes:
    return SIG + b"".join(body) + _chunk(b"IEND", b"")


def _prompt_bytes(obj: dict) -> bytes:
    return json.dumps(obj).encode("utf-8")


def _write(tmp_path: Path, data: bytes) -> Path:
    target = tmp_path / "synthetic.png"
    target.write_bytes(data)
    return target


def test_reads_prompt_object(tmp_path):
    obj = {"shot": 7, "notes": "synthetic", "nested": {"ok": True}}
    path = _write(tmp_path, _png(_ihdr(), _idat(64), _text(b"prompt", _prompt_bytes(obj))))
    assert read_prompt(path) == obj


def test_missing_prompt_with_other_text_chunk_raises(tmp_path):
    path = _write(tmp_path, _png(_ihdr(), _idat(16), _text(b"Comment", b"hello")))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_missing_prompt_without_text_chunks_raises(tmp_path):
    path = _write(tmp_path, _png(_ihdr(), _idat(16)))
    with pytest.raises(ValueError):
        read_prompt(path)


@pytest.mark.parametrize("raw", [b"[1, 2, 3]", b'"just a string"', b"42", b"null"])
def test_non_object_prompt_raises(tmp_path, raw):
    path = _write(tmp_path, _png(_ihdr(), _text(b"prompt", raw)))
    with pytest.raises(ValueError):
        read_prompt(path)


@pytest.mark.parametrize("raw", [b"not json", b"{broken", b"\xff\xfe\xff invalid utf-8"])
def test_invalid_json_prompt_raises(tmp_path, raw):
    path = _write(tmp_path, _png(_ihdr(), _text(b"prompt", raw)))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_duplicate_prompt_raises(tmp_path):
    path = _write(
        tmp_path,
        _png(
            _ihdr(),
            _text(b"prompt", _prompt_bytes({"a": 1})),
            _text(b"prompt", _prompt_bytes({"b": 2})),
        ),
    )
    with pytest.raises(ValueError):
        read_prompt(path)


def test_bad_signature_raises(tmp_path):
    data = _png(_ihdr(), _text(b"prompt", _prompt_bytes({"a": 1})))
    path = _write(tmp_path, b"\x00\x00PNG\r\n\x1a\n" + data[8:])
    with pytest.raises(ValueError):
        read_prompt(path)


def test_empty_file_raises(tmp_path):
    path = _write(tmp_path, b"")
    with pytest.raises(ValueError):
        read_prompt(path)


def test_truncated_inside_pixel_chunk_raises(tmp_path):
    data = _png(_ihdr(), _idat(4096), _text(b"prompt", _prompt_bytes({"a": 1})))
    path = _write(tmp_path, data[: len(data) * 3 // 4])
    with pytest.raises(ValueError):
        read_prompt(path)


def test_missing_iend_raises(tmp_path):
    body = _ihdr() + _text(b"prompt", _prompt_bytes({"a": 1}))
    path = _write(tmp_path, SIG + body)
    with pytest.raises(ValueError):
        read_prompt(path)


def test_text_crc_mismatch_raises(tmp_path):
    good = _text(b"prompt", _prompt_bytes({"a": 1}))
    bad = good[:-1] + bytes([good[-1] ^ 0x01])
    path = _write(tmp_path, _png(_ihdr(), bad))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_non_prompt_text_crc_checked(tmp_path):
    good = _text(b"Comment", b"hi")
    bad = good[:-1] + bytes([good[-1] ^ 0x01])
    path = _write(tmp_path, _png(_ihdr(), bad, _text(b"prompt", _prompt_bytes({"a": 1}))))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_non_text_chunk_crc_not_verified(tmp_path):
    good = _chunk(b"IDAT", b"\x00\x01\x02")
    bad = good[:-1] + bytes([good[-1] ^ 0xFF])
    path = _write(tmp_path, _png(_ihdr(), bad, _text(b"prompt", _prompt_bytes({"a": 1}))))
    assert read_prompt(path) == {"a": 1}


def test_metadata_over_2mib_raises(tmp_path):
    big = b'{"a":"' + b"a" * (2 * MIB) + b'"}'
    path = _write(tmp_path, _png(_ihdr(), _text(b"prompt", big)))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_metadata_at_2mib_boundary_passes(tmp_path):
    text = b'{"a":"' + b"a" * (2 * MIB - 15) + b'"}'
    assert len(text) + 7 == 2 * MIB
    path = _write(tmp_path, _png(_ihdr(), _text(b"prompt", text)))
    assert read_prompt(path)["a"] == "a" * (2 * MIB - 15)


def test_metadata_limit_is_cumulative_across_text_chunks(tmp_path):
    filler = _text(b"Comment", b"c" * (MIB + 10))
    path = _write(
        tmp_path,
        _png(_ihdr(), filler, filler, _text(b"prompt", _prompt_bytes({"a": 1}))),
    )
    with pytest.raises(ValueError):
        read_prompt(path)


def test_forged_huge_text_length_raises_without_reading(tmp_path):
    header = struct.pack(">I", 256 * MIB) + b"tEXt"
    path = _write(tmp_path, SIG + _ihdr() + header + b"short file, never read")
    with pytest.raises(ValueError):
        read_prompt(path)


def test_chunk_count_over_4096_raises(tmp_path):
    filler = _text(b"Comment", b"") * 5000
    path = _write(tmp_path, _png(_ihdr(), filler))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_chunk_count_at_4096_passes(tmp_path):
    filler = _text(b"Comment", b"") * (4096 - 3)
    path = _write(
        tmp_path,
        _png(_ihdr(), _text(b"prompt", _prompt_bytes({"a": 1})), filler),
    )
    assert read_prompt(path) == {"a": 1}


def test_large_pixel_chunk_skipped_by_seek(tmp_path):
    path = _write(
        tmp_path,
        _png(_ihdr(), _idat(3 * MIB), _text(b"prompt", _prompt_bytes({"a": 1}))),
    )
    assert read_prompt(path) == {"a": 1}


def test_compressed_and_international_text_ignored(tmp_path):
    itxt = _chunk(b"iTXt", b"prompt\x00\x00\x00en\x00" + _prompt_bytes({"a": 1}))
    ztxt = _chunk(b"zTXt", b"prompt\x00\x00\x78\x9c<junk>")
    path = _write(tmp_path, _png(_ihdr(), itxt, ztxt))
    with pytest.raises(ValueError):
        read_prompt(path)


def test_truncated_end(tmp_path):
    data=_png(_ihdr(), _text(b"prompt",b'{}'))
    with pytest.raises(ValueError):
        read_prompt(_write(tmp_path,data[:-1]))

