"""Check that a built program holds the recoloured icons and none of the upstream ones.
Usage: python -I okabe/check_exe.py <exe> --icon <new.ico> [--also <new image>]... [--inside <file> <new image>...]
The exe's first icon group (the one Explorer shows) must be exactly <new.ico>. The --also icons must be groups of the
same exe. The --inside images must be in that file byte for byte. Upstream's originals are read from ./look-originals."""
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from look import FILES, PNG, ico_frames  # noqa: E402

ORIG = pathlib.Path("look-originals")


def groups(data):
    """All icon groups of a PE file in resource order, each as a list of frames."""
    pe = struct.unpack_from("<I", data, 60)[0]
    assert data[pe:pe + 4] == b"PE\0\0"
    count, opt = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    start = pe + 24
    dirs = start + (112 if struct.unpack_from("<H", data, start)[0] == 0x20B else 96)
    rva = struct.unpack_from("<I", data, dirs + 16)[0]
    secs = [struct.unpack_from("<IIII", data, start + opt + 40 * i + 8) for i in range(count)]

    def off(r):
        for vs, va, rs, ra in secs:
            if va <= r < va + max(vs, rs):
                return r - va + ra
        sys.exit("bad resource address")
    base = off(rva)

    def entries(o):
        a, b = struct.unpack_from("<HH", data, base + o + 12)
        return [struct.unpack_from("<II", data, base + o + 16 + 8 * i) for i in range(a + b)]

    def leaf(o):
        while o & 0x80000000:
            o = entries(o & 0x7FFFFFFF)[0][1]
        r, size = struct.unpack_from("<II", data, base + o)
        return data[off(r):off(r) + size]
    kinds = {k: v & 0x7FFFFFFF for k, v in entries(0)}
    icons = {k: leaf(v) for k, v in entries(kinds[3])}
    out = []
    for name, v in entries(kinds[14]):
        g = leaf(v)
        ids = [struct.unpack_from("<H", g, 6 + 14 * i + 12)[0] for i in range(struct.unpack_from("<H", g, 4)[0])]
        out.append((name, [icons[i] for i in ids]))
    return out


def frames(path):
    d = pathlib.Path(path).read_bytes()
    return [f for _, f in ico_frames(d)] if d[:4] == b"\0\0\1\0" else [d]


args = sys.argv[1:]
exe = args.pop(0)
if not pathlib.Path(exe).name.endswith("-Okabe.exe"):
    sys.exit(f"the exe name lacks -Okabe: {exe}")
icon, also, inside = None, [], None
while args:
    a = args.pop(0)
    if a == "--icon":
        icon = args.pop(0)
    elif a == "--also":
        also.append(args.pop(0))
    elif a == "--inside":
        inside, args = args, []
data = pathlib.Path(exe).read_bytes()
found = groups(data)
for name, fr in found:
    print("icon group", name & 0x7FFFFFFF, [len(f) for f in fr])
if found[0][1] != frames(icon):
    sys.exit("the exe's main icon is not the recoloured one")
print("ok: the main icon of", exe, "is", icon)
for a in also:
    if frames(a) not in [fr for _, fr in found]:
        sys.exit(f"{a} is not an icon of the exe")
    print("ok: icon", a)
blobs = {exe: data}
if inside:
    blobs[inside[0]] = pathlib.Path(inside[0]).read_bytes()
    for a in inside[1:]:
        for f in frames(a):
            if f not in blobs[inside[0]]:
                sys.exit(f"{a} is not in {inside[0]}")
        print("ok:", a, "is in", inside[0])
for name in FILES:
    for f in frames(ORIG / name.replace("/", "__")):
        for where, b in blobs.items():
            if f in b:
                sys.exit(f"upstream's {name} is still in {where}")
print("ok: none of the", len(FILES), "upstream images is left")
