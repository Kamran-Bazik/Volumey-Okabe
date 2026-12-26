"""Recolour the upstream icons to the Okabe teal (#33D5CA). Python standard library only.
Usage: python -I okabe/look.py <src> <keep>
The upstream images in <src> are overwritten; their originals go to <keep>, so check_exe.py can prove that the built
program holds the new ones and none of the old. Shapes, sizes and frame formats stay as upstream drew them."""
import colorsys
import pathlib
import struct
import sys
import zlib

TEAL = (0x33, 0xD5, 0xCA)
DARK = (0x08, 0x2B, 0x33)
PNG = b"\x89PNG\r\n\x1a\n"


def png_read(data):
    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(data):
        n, kind = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, *rest = struct.unpack(">IIBBBBB", body)
            if rest != [8, 6, 0, 0, 0]:
                sys.exit(f"PNG type not handled: {rest}")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    raw, stride, out, prev = zlib.decompress(idat), w * 4, bytearray(), bytearray(w * 4)
    for y in range(h):
        start = y * (stride + 1)
        f, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a, b, c = (row[i - 4] if i > 3 else 0), prev[i], (prev[i - 4] if i > 3 else 0)
            if f == 1:
                p = a
            elif f == 2:
                p = b
            elif f == 3:
                p = (a + b) // 2
            elif f == 4:
                q = a + b - c
                da, db, dc = abs(q - a), abs(q - b), abs(q - c)
                p = a if da <= db and da <= dc else b if db <= dc else c
            else:
                p = 0
            row[i] = (row[i] + p) & 255
        out += row
        prev = row
    return w, h, out


def png_write(w, h, px):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows, prev = bytearray(), bytes(w * 4)
    for y in range(h):  # filter 2 (up) keeps the files small enough
        row = px[y * w * 4:(y + 1) * w * 4]
        rows.append(2)
        rows += bytes((a - b) & 255 for a, b in zip(row, prev))
        prev = row
    return (PNG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def map_png(data, fn, keep=None):
    w, h, px = png_read(data)
    memo = {}
    for i in range(0, len(px), 4):
        if px[i + 3] == 0 or (keep and keep((i // 4 % w) / w, (i // 4 // w) / h)):
            continue
        c = (px[i], px[i + 1], px[i + 2])
        if c not in memo:
            memo[c] = bytes(fn(c))
        px[i:i + 3] = memo[c]
    return png_write(w, h, px)


def map_dib(data, fn, keep=None):
    d = bytearray(data)
    size, w, h2, _, bits, comp = struct.unpack_from("<IiiHHI", d, 0)
    h = h2 // 2
    if size != 40 or comp or bits not in (4, 8, 32):
        sys.exit("icon frame type not handled")
    count = w * h if bits == 32 else 1 << bits  # 32-bit: the pixels; else: the palette
    memo = {}
    for n in range(count):
        i = 40 + n * 4
        if bits == 32 and (d[i + 3] == 0 or (keep and keep((n % w) / w, (h - 1 - n // w) / h))):
            continue
        c = (d[i + 2], d[i + 1], d[i])
        if c not in memo:
            memo[c] = bytes(fn(c))[::-1]
        d[i:i + 3] = memo[c]
    return bytes(d)


def ico_frames(data):
    n = struct.unpack_from("<H", data, 4)[0]
    for i in range(n):
        size, off = struct.unpack_from("<II", data, 6 + 16 * i + 8)
        yield data[6 + 16 * i:6 + 16 * i + 8], data[off:off + size]


def map_ico(data, fn, keep=None):
    frames = [(e, map_png(f, fn, keep) if f[:8] == PNG else map_dib(f, fn, keep)) for e, f in ico_frames(data)]
    off, head, body = 6 + 16 * len(frames), struct.pack("<HHH", 0, 1, len(frames)), b""
    for entry, f in frames:
        head += entry + struct.pack("<II", len(f), off + len(body))
        body += f
    return head + body


def mix(a, b, t):
    return tuple(max(0, min(255, round(x + (y - x) * t))) for x, y in zip(a, b))


def segments(base, new_base, ends, far=60):
    """Colours that lie between base and one of the ends move to the same place between new_base and that end's new
    colour, so soft edges stay soft. A colour far from every such line is left alone."""
    def fn(c):
        best = None
        for old, new in ends:
            v = [o - b for o, b in zip(old, base)]
            t = sum((x - b) * k for x, b, k in zip(c, base, v)) / sum(k * k for k in v)
            t = max(0.0, min(1.0, t))
            miss = sum((x - (b + k * t)) ** 2 for x, b, k in zip(c, base, v)) ** 0.5
            if best is None or miss < best[0]:
                best = (miss, mix(new_base, new, t))
        return c if best[0] > far else best[1]
    return fn


def hue(low, high, ks, kv, floor=0.0):
    """Give colours whose hue is between low and high (degrees) the teal's hue; greys and other hues stay."""
    def fn(c):
        h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
        if s < 0.04 or v < floor or not low <= h * 360 <= high:
            return c
        r = colorsys.hsv_to_rgb(175.9 / 360, min(1, s * ks), min(1, v * kv))
        return tuple(round(x * 255) for x in r)
    return fn


def grey_to_teal(c):
    """White becomes teal, black stays black, coloured parts stay."""
    return mix((0, 0, 0), TEAL, max(c) / 255) if max(c) - min(c) < 48 else c


def keycap(c):
    """The app icon: the grey key becomes teal, its blue symbol dark."""
    lo, hi = min(c), max(c)
    blue = max(0.0, min(1.0, ((hi - lo) / hi - 0.15) / 0.6)) if hi and c[2] == hi else 0.0
    cap = mix((0, 0, 0), TEAL, min(1, 0.25 + 0.75 * (sum(c) / 3) / 100))
    return mix(cap, DARK, blue)


def coloured(c):
    return max(c) - min(c) > 60


def on_dark(c):
    """Tray glyphs for a dark taskbar: white lines become teal, the dim waves stay dim, the red cross stays red."""
    return c if coloured(c) else mix((0, 0, 0), TEAL, max(c) / 255)


def on_light(c):
    """Tray glyphs for a light taskbar: the same teal darker, because #33D5CA can hardly be seen on white."""
    return c if coloured(c) else mix((0x0F, 0x86, 0x7E), (255, 255, 255), max(c) / 255)


ICONS = "Volumey/Resources/Icons"
FILES = {f"{ICONS}/icon.ico": lambda d: map_ico(d, keycap)}
for _n in ("high", "mid", "low", "mute", "no-device"):
    FILES[f"{ICONS}/TrayLight/{_n}.ico"] = lambda d: map_ico(d, on_dark)
    FILES[f"{ICONS}/TrayDark/{_n}.ico"] = lambda d: map_ico(d, on_light)

if __name__ == "__main__":
    src, keep_dir = map(pathlib.Path, sys.argv[1:3])
    keep_dir.mkdir(parents=True)
    for name, change in FILES.items():
        p = src / name
        old = p.read_bytes()
        new = change(old)
        if new == old:
            sys.exit(f"LOOK FAILED: {name} did not change")
        (keep_dir / name.replace("/", "__")).write_bytes(old)
        p.write_bytes(new)
        print("recoloured", name, len(old), "->", len(new))
