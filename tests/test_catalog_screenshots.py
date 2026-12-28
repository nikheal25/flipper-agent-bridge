"""fap/catalog/screenshots: the Flipper Apps Catalog takes 512x256 pictures in its own orange and black only."""

import struct
import zlib
from pathlib import Path

import pytest

SHOTS = sorted((Path(__file__).resolve().parent.parent / "fap" / "catalog" / "screenshots").glob("*.png"))
CATALOG_COLOURS = {bytes((254, 138, 44)), bytes((0, 0, 0))}  # `flipper-bridge screen -o` saves (255, 130, 0)


def _rgb_rows(png: bytes) -> tuple[int, int, list[bytes]]:
    """Width, height and the unfiltered rows of an 8-bit RGB PNG."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos, ihdr, idat = 8, b"", b""
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        tag, body = png[pos + 4 : pos + 8], png[pos + 8 : pos + 8 + length]
        ihdr = body if tag == b"IHDR" else ihdr
        idat += body if tag == b"IDAT" else b""
        pos += 12 + length
    w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", ihdr)
    assert (depth, ctype, interlace) == (8, 2, 0), "save the picture as 8-bit RGB, not interlaced"
    raw, stride, rows, prev = zlib.decompress(idat), 1 + w * 3, [], bytes(w * 3)
    for y in range(h):
        kind, row = raw[y * stride], bytearray(raw[y * stride + 1 : (y + 1) * stride])
        for i in range(len(row) if kind else 0):
            left, up, corner = (row[i - 3] if i >= 3 else 0), prev[i], (prev[i - 3] if i >= 3 else 0)
            if kind == 1:
                add = left
            elif kind == 2:
                add = up
            elif kind == 3:
                add = (left + up) // 2
            else:  # Paeth
                pl, pu, pc = abs(up - corner), abs(left - corner), abs(left + up - 2 * corner)
                add = left if pl <= pu and pl <= pc else up if pu <= pc else corner
            row[i] = (row[i] + add) & 0xFF
        rows.append(prev := bytes(row))
    return w, h, rows


def test_the_catalog_has_screenshots():
    assert SHOTS


@pytest.mark.parametrize("shot", SHOTS, ids=lambda p: p.name)
def test_a_catalog_screenshot_fits_the_catalog_rules(shot):
    w, h, rows = _rgb_rows(shot.read_bytes())
    assert (w, h) == (512, 256)
    colours = {row[i : i + 3] for row in set(rows) for i in range(0, len(row), 3)}
    assert colours == CATALOG_COLOURS, f"{shot.name} has other colours: {sorted(map(tuple, colours))[:4]}"
