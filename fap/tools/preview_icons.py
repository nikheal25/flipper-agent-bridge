"""Print every icon PNG as one ASCII sheet, so a reviewer can look without a device. No Pillow needed.

Run: python3 fap/tools/preview_icons.py [--width 110] [DIR]
DIR defaults to fap/images; the app's menu icon (fap/agent_bridge.png) is added when it exists.
'#' = black pixel (drawn on the screen), '.' = transparent. Icons are grouped by size, largest first.
"""

import argparse
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def decode_png(data: bytes) -> list[list[int]]:
    """Decode a non-interlaced PNG into rows of 1 (black) / 0 (white or transparent)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, palette, trns = 8, b"", None, None
    width = height = depth = ctype = 0
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag, body = data[pos + 4 : pos + 8], data[pos + 8 : pos + 8 + length]
        if tag == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if interlace:
                raise ValueError("interlaced PNGs are not supported")
        elif tag == b"PLTE":
            palette = [tuple(body[i : i + 3]) for i in range(0, len(body), 3)]
        elif tag == b"tRNS":
            trns = body
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        pos += 12 + length

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    if depth != 8 and ctype not in (0, 3):
        raise ValueError(f"unsupported bit depth {depth} for colour type {ctype}")
    bits = channels * depth
    stride = (width * bits + 7) // 8
    bpp = max(1, bits // 8)
    raw = zlib.decompress(idat)

    rows, prev, i = [], bytearray(stride), 0
    for _ in range(height):
        kind, line = raw[i], bytearray(raw[i + 1 : i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if kind == 1:
                line[x] = (line[x] + a) & 0xFF
            elif kind == 2:
                line[x] = (line[x] + b) & 0xFF
            elif kind == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 0xFF
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
        rows.append(bytes(line))
        prev = line

    def sample(row: bytes, x: int) -> int:
        if depth < 8:
            per = 8 // depth
            shift = 8 - depth * (x % per + 1)
            return (row[x // per] >> shift) & ((1 << depth) - 1)
        return row[x * channels]

    out = []
    for row in rows:
        px = []
        for x in range(width):
            if ctype == 3:
                index = sample(row, x)
                r, g, b = palette[index]
                alpha = trns[index] if trns and index < len(trns) else 255
            elif ctype == 0:
                r = g = b = sample(row, x) * 255 // ((1 << depth) - 1)
                alpha = 255
            else:
                r, g, b = row[x * channels : x * channels + 3] if ctype in (2, 6) else [row[x * channels]] * 3
                alpha = row[x * channels + channels - 1] if ctype in (4, 6) else 255
            luma = (299 * r + 587 * g + 114 * b) // 1000
            px.append(1 if alpha >= 128 and luma < 128 else 0)
        out.append(px)
    return out


def sheet(icons: list[tuple[str, list[list[int]]]], width: int) -> str:
    """Lay icons out side by side, grouped by size, wrapping at `width` characters."""
    lines = []
    sizes = sorted({(len(g[0]), len(g)) for _, g in icons}, key=lambda s: (-s[1], -s[0]))
    for w, h in sizes:
        group = [(name, g) for name, g in icons if (len(g[0]), len(g)) == (w, h)]
        lines.append(f"== {w}x{h} ({len(group)})")
        col = max(w, max(len(name) for name, _ in group)) + 2
        per_row = max(1, width // col)
        for start in range(0, len(group), per_row):
            chunk = group[start : start + per_row]
            lines.append("".join(name.ljust(col) for name, _ in chunk).rstrip())
            for y in range(h):
                lines.append(
                    "".join("".join("#" if v else "." for v in g[y]).ljust(col) for _, g in chunk).rstrip()
                )
            lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir", nargs="?", type=Path, default=HERE / "images")
    ap.add_argument("--width", type=int, default=110, help="sheet width in characters")
    args = ap.parse_args()

    paths = sorted(args.dir.glob("*.png"))
    menu = HERE / "agent_bridge.png"
    if args.dir.resolve() == (HERE / "images").resolve() and menu.exists():
        paths.append(menu)
    icons = [(p.stem, decode_png(p.read_bytes())) for p in paths]
    if not icons:
        raise SystemExit(f"no PNGs in {args.dir}")
    print(sheet(icons, args.width))


if __name__ == "__main__":
    main()
