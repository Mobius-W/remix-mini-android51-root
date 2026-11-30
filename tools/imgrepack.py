#!/usr/bin/env python3
"""Repack an Allwinner IMAGEWTY firmware container (PhoenixSuit / PhoenixUSBPro).

Container layout, verified byte-exact against RemixLite.img, RemixLive.img and
factory_image_rm1g_B2016110301-secure.img:

  0x0000  main header, 96 bytes used, zero padded to 0x400
  0x0400  item header table: N entries x 0x400
  0x0400 + N*0x400   data area  (0x8800 when N == 33)

Main header (all fields constant across the three reference images except size):
  +0x000  char[8]  "IMAGEWTY"
  +0x008  u32      0x00000300
  +0x00C  u32      0x00000060   header size
  +0x010  u32      0x04D00000
  +0x014  u32      0x00100234
  +0x018  u32      total container size          <-- the only field we patch
  +0x01C  u32      0
  +0x020  u32      0x00000400
  +0x024  u32      0x00001234
  +0x028  u32      0x00008743
  +0x02C  u32      0x00000100
  +0x030  u32      0x00000100
  +0x034  u32      1
  +0x038  u32      0x00000400
  +0x03C  u32      item count
  +0x040  u32      0x00000400

Item header:
  +0x000  u32      magic 0x00000100
  +0x004  u32      entry size 0x00000400
  +0x008  char[8]  maintype
  +0x010  char[16] subtype
  +0x020  u32      0
  +0x024  char[256] source filename (may contain a Windows path)
  +0x120  u32      0
  +0x124  u32      stored_size = align16(orig_size)
  +0x128  u32      0
  +0x12C  u32      orig_size
  +0x130  u32      0
  +0x134  u32      data_offset = align1024(prev_offset + prev_stored)
  +0x138..0x17F    0x00
  +0x180..0x3FF    0xFF

Gap between the end of one item and the start of the next is filled with 0xCD.

Per-partition checksums  <-- this is the one that bites you
----------------------------------------------------------
Six of the 33 items are a 4-byte *verify companion* for another item.  The name
is always "V" + the partition item's name:

    bootloader.fex   ->  Vbootloader.fex      boot.fex      ->  Vboot.fex
    env.fex          ->  Venv.fex             system.fex    ->  Vsystem.fex
    verity_block.fex ->  Vverity_block.fex    recovery.fex  ->  Vrecovery.fex

The value is the sum of the payload interpreted as little-endian u32 words,
modulo 2**32.  Not a CRC, not a hash -- a plain 32-bit accumulator sum, and the
trailing 1..3 bytes of a payload that is not a multiple of 4 are ignored.

    V<name>.fex == sum(unpack("<%dI" % (len(payload)//4), payload)) & 0xFFFFFFFF

Confirmed exactly on all 24 (item, image) pairs across RemixLite.img,
RemixLive.img and factory_image_rm1g_B2016110301-secure.img.

Why it matters: the flash tool and the FES-mode u-boot verify every partition
against these values.  The strings live in toc1.fex / boot_package.fex:

    sunxi burn: part %s verify error          <- flashing aborts
    FEX_CMD_fes_verify_status / _value        <- the FES download handshake
    download part[%d] verify file :%s
    boota: verify the %s failed               <- u-boot refuses to hand off
    sunxi sprite err: part %s not need to verify

Ship a container whose V item is stale and the build is rejected -- either at
flash time or at boot.  `build` therefore recomputes them unconditionally, and
`roundtrip` fails loudly if the source image was already inconsistent.

Usage:
  imgrepack.py list      <in.img>
  imgrepack.py verify    <in.img>                  check every V item
  imgrepack.py verify-release <in.img>             verify the published v1.8 release
  imgrepack.py roundtrip <in.img> <out.img>        byte-exactness self test
  imgrepack.py build     <in.img> <out.img> [name=path ...]
"""
import errno
import hashlib
import os
import re
import stat
import struct
import sys
import tempfile
from contextlib import nullcontext

MAIN_HDR = 0x400
ITEM_HDR = 0x400
GAP_FILL = 0xCD
ALIGN_ITEM = 16
ALIGN_OFF = 1024
OFF_STORED = 0x124
OFF_ORIG = 0x12C
OFF_DATA = 0x134
OFF_NAME = 0x24
NAME_LEN = 256
MAGIC_ITEM = 0x00000100
VERIFY_PREFIX = "V"
VERIFY_LEN = 4
EXPECTED_ITEMS = 33
RELEASE_BYTES = 499491840
RELEASE_SHA256 = "b055281a9af286c81065e0d0f1a5894e174a37612062656de6e35832d06f7ac4"
VERIFY_TARGETS = {
    "bootloader.fex", "boot.fex", "env.fex", "system.fex",
    "verity_block.fex", "recovery.fex",
}


def u32_sum(data):
    """Allwinner's partition checksum: sum of LE u32 words, mod 2**32.

    A payload whose length is not a multiple of 4 has its ragged tail ignored.
    Zero-length payloads sum to 0.  Work in bounded chunks so a large sparse
    system payload does not create one enormous tuple of Python integers.
    """
    view = memoryview(data)
    n = len(view) - (len(view) % 4)
    total = 0
    chunk_bytes = 1 << 20
    for off in range(0, n, chunk_bytes):
        end = min(off + chunk_bytes, n)
        words = struct.unpack_from("<%dI" % ((end - off) // 4), view, off)
        total = (total + sum(words)) & 0xFFFFFFFF
    return total


def verify_pairs(c):
    """Map every verify item name to the partition item name it guards."""
    names = {it["name"] for it in c.items}
    out = {}
    for it in c.items:
        n = it["name"]
        if not n.startswith(VERIFY_PREFIX) or len(n) <= len(VERIFY_PREFIX):
            continue
        target = n[len(VERIFY_PREFIX):]
        if target in names:
            out[n] = target
    return out


def align_up(v, a):
    return (v + a - 1) // a * a


def cstr(buf, off, n):
    raw = buf[off:off + n]
    z = raw.find(b"\x00")
    if z >= 0:
        raw = raw[:z]
    return raw.decode("latin-1")


class Container:
    def __init__(self, path, fileobj=None):
        self.path = path
        self._file = fileobj
        if fileobj is None:
            self.size = os.path.getsize(path)
            f = open(path, "rb")
        else:
            f = fileobj
            f.seek(0, os.SEEK_END)
            self.size = f.tell()
            f.seek(0)
        with (nullcontext(f) if fileobj is not None else f):
            head = f.read(MAIN_HDR)
            if head[:8] != b"IMAGEWTY":
                raise SystemExit(f"not an IMAGEWTY container: {path}")
            self.main = bytearray(head)
            self.count = struct.unpack_from("<I", head, 0x3C)[0]
            if self.count != EXPECTED_ITEMS:
                raise SystemExit(f"expected {EXPECTED_ITEMS} IMAGEWTY items, found {self.count}")
            f.seek(MAIN_HDR)
            self.table = bytearray(f.read(ITEM_HDR * self.count))
        self.data_start = MAIN_HDR + ITEM_HDR * self.count
        self.items = []
        for i in range(self.count):
            o = i * ITEM_HDR
            name = cstr(self.table, o + OFF_NAME, NAME_LEN)
            stored = struct.unpack_from("<I", self.table, o + OFF_STORED)[0]
            orig = struct.unpack_from("<I", self.table, o + OFF_ORIG)[0]
            offset = struct.unpack_from("<I", self.table, o + OFF_DATA)[0]
            self.items.append({
                "index": i,
                "hdr_off": o,
                "maintype": cstr(self.table, o + 0x08, 8),
                "subtype": cstr(self.table, o + 0x10, 16),
                "srcname": name,
                "name": os.path.basename(name.replace("\\", "/")),
                "stored": stored,
                "orig": orig,
                "offset": offset,
            })
        self.validate()

    def validate(self):
        """Reject empty, truncated, ambiguous or non-RemixTV containers."""
        if self.count != EXPECTED_ITEMS:
            raise SystemExit(f"expected {EXPECTED_ITEMS} IMAGEWTY items, found {self.count}")
        if len(self.table) != ITEM_HDR * self.count:
            raise SystemExit("truncated IMAGEWTY item table")
        declared = struct.unpack_from("<I", self.main, 0x18)[0]
        if declared != self.size:
            raise SystemExit(f"container size mismatch: declared={declared}, actual={self.size}")
        names = [it["name"] for it in self.items]
        if any(not name for name in names) or len(names) != len(set(names)):
            raise SystemExit("empty or duplicate IMAGEWTY item name")
        previous_end = self.data_start
        previous_offset = -1
        for it in self.items:
            o = it["hdr_off"]
            magic = struct.unpack_from("<I", self.table, o)[0]
            entry_size = struct.unpack_from("<I", self.table, o + 4)[0]
            if magic != MAGIC_ITEM or entry_size != ITEM_HDR:
                raise SystemExit(f"invalid item header: {it['name']}")
            if it["orig"] > it["stored"]:
                raise SystemExit(f"stored size smaller than original: {it['name']}")
            if it["stored"] != (align_up(it["orig"], ALIGN_ITEM) if it["orig"] else 0):
                raise SystemExit(f"invalid align16 stored size: {it['name']}")
            if it["offset"] < self.data_start or it["offset"] % ALIGN_OFF:
                raise SystemExit(f"invalid data offset: {it['name']}")
            if it["offset"] < previous_offset or it["offset"] < previous_end:
                raise SystemExit(f"overlapping or out-of-order data: {it['name']}")
            if it["offset"] + it["stored"] > self.size:
                raise SystemExit(f"item extends past end of container: {it['name']}")
            previous_offset = it["offset"]
            previous_end = it["offset"] + it["stored"]
        pairs = verify_pairs(self)
        expected = {f"V{name}" for name in VERIFY_TARGETS}
        if set(pairs) != expected or set(pairs.values()) != VERIFY_TARGETS:
            raise SystemExit("missing, unknown or duplicate verify companion item")
        for vname in pairs:
            vit = next(it for it in self.items if it["name"] == vname)
            if vit["orig"] != VERIFY_LEN:
                raise SystemExit(f"verify companion is not 4 bytes: {vname}")

    def read_item(self, it):
        """Return the true payload: only `orig` bytes, not the align16 tail."""
        if self._file is not None:
            self._file.seek(it["offset"])
            return self._file.read(it["orig"] if it["orig"] else it["stored"])
        with open(self.path, "rb") as f:
            f.seek(it["offset"])
            return f.read(it["orig"] if it["orig"] else it["stored"])

    def read_gap_after(self, it, next_off):
        end = it["offset"] + it["stored"]
        if next_off <= end:
            return b""
        with open(self.path, "rb") as f:
            f.seek(end)
            return f.read(next_off - end)


def cmd_list(path):
    c = Container(path)
    print(f"{path}")
    print(f"  items={c.count}  data_start=0x{c.data_start:X}  "
          f"file=0x{c.size:X}  declared=0x{struct.unpack_from('<I', c.main, 0x18)[0]:X}")
    for it in c.items:
        print(f"  [{it['index']:2d}] {it['maintype']:<8} {it['name']:<24} "
              f"off=0x{it['offset']:08X} stored={it['stored']:>12,} orig={it['orig']:>12,}")


def prepare_output(src_path, out_path):
    """Reject aliases and return the directory for an atomic temporary file."""
    if os.path.islink(out_path):
        raise SystemExit(f"refusing symlink output: {out_path}")
    if os.path.lexists(out_path):
        if not os.path.isfile(out_path):
            raise SystemExit(f"output is not a regular file: {out_path}")
        try:
            if os.path.samefile(src_path, out_path):
                raise SystemExit("source and output refer to the same file")
        except OSError as exc:
            raise SystemExit(f"cannot compare source and output: {exc}")
    if os.path.realpath(src_path) == os.path.realpath(out_path):
        raise SystemExit("source and output resolve to the same path")
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if not os.path.isdir(out_dir):
        raise SystemExit(f"output directory does not exist: {out_dir}")
    return out_dir


def sha256_stream(f):
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_stream(f)


def fsync_directory(path):
    """Persist a rename where directory fsync is supported."""
    unsupported = {errno.EINVAL, errno.ENOTSUP, errno.EACCES, errno.EPERM}
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        if exc.errno in unsupported:
            return False
        raise
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno in unsupported:
            return False
        raise
    finally:
        os.close(fd)
    return True


def write_container(src_path, out_path, replacements, recompute_verify=True):
    """Rebuild src_path into out_path, swapping in replacements {item name: bytes}.

    Returns (total_size, notes) where notes lists every verify item that had to
    be corrected: [(vname, target, old_value, new_value), ...].
    """
    c = Container(src_path)
    out_dir = prepare_output(src_path, out_path)
    known = {it["name"] for it in c.items}
    unknown = sorted(set(replacements) - known)
    if unknown:
        raise SystemExit(f"unknown replacement item(s): {', '.join(unknown)}")

    # 1. materialise payloads + gaps
    payloads = {}
    for it in c.items:
        if it["name"] in replacements:
            payloads[it["name"]] = replacements[it["name"]]
        else:
            payloads[it["name"]] = c.read_item(it)

    # 1b. bring every V<name>.fex companion back in sync with its partition.
    #     Stale values make the flash tool / u-boot reject the whole image.
    notes = []
    if recompute_verify:
        for vname, target in sorted(verify_pairs(c).items()):
            vit = next(x for x in c.items if x["name"] == vname)
            want = struct.pack("<I", u32_sum(payloads[target]))
            old = payloads[vname]
            if old != want:
                notes.append((vname, target,
                              struct.unpack_from("<I", old + b"\0\0\0\0", 0)[0],
                              struct.unpack_from("<I", want, 0)[0]))
            payloads[vname] = want

    # 2. recompute geometry
    offsets = {}
    pos = c.data_start
    order = []
    for it in c.items:
        data = payloads[it["name"]]
        stored = align_up(len(data), ALIGN_ITEM) if data else 0
        offsets[it["index"]] = pos
        pos = align_up(pos + stored, ALIGN_OFF)
        order.append((it, data, stored))
    total = pos

    # 3. patch item table
    for it, data, stored in order:
        o = it["hdr_off"]
        struct.pack_into("<I", c.table, o + OFF_STORED, stored)
        struct.pack_into("<I", c.table, o + OFF_ORIG, len(data))
        struct.pack_into("<I", c.table, o + OFF_DATA, offsets[it["index"]])

    # 4. patch main header total size
    struct.pack_into("<I", c.main, 0x18, total)

    # 5. write atomically in the destination directory.  A failed build must
    # never leave a truncated image that looks like a valid output file.
    mode = stat.S_IMODE(os.stat(out_path).st_mode) if os.path.exists(out_path) else 0o644
    fd, tmp_path = tempfile.mkstemp(prefix=".imgrepack-", dir=out_dir)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(c.main)
            f.write(c.table)
            for it, data, stored in order:
                f.write(data)
                if stored > len(data):
                    f.write(b"\x00" * (stored - len(data)))
                gap = offsets[it["index"]] + stored
                nxt = None
                for it2, _d2, s2 in order:
                    if offsets[it2["index"]] > offsets[it["index"]]:
                        nxt = offsets[it2["index"]]
                        break
                if nxt is None:
                    nxt = total
                if nxt > gap:
                    f.write(bytes([GAP_FILL]) * (nxt - gap))
            os.fchmod(f.fileno(), mode)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, out_path)
        fsync_directory(out_dir)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass
        raise
    return total, notes


def cmd_verify(path):
    """Check every V<name>.fex against its partition payload.  Read-only."""
    c = path if isinstance(path, Container) else Container(path)
    pairs = verify_pairs(c)
    print(f"{c.path}")
    print(f"  items={c.count}  verify companions={len(pairs)}")
    bad = 0
    for vname, target in sorted(pairs.items()):
        vit = next(x for x in c.items if x["name"] == vname)
        stored = struct.unpack_from("<I", c.read_item(vit) + b"\0\0\0\0", 0)[0]
        calc = u32_sum(c.read_item(next(x for x in c.items if x["name"] == target)))
        mark = "ok " if stored == calc else "BAD"
        if stored != calc:
            bad += 1
        print(f"  {mark} {vname:<20} 0x{stored:08X}"
              + ("" if stored == calc else f"  should be 0x{calc:08X}  ({target})"))
    print(f"RESULT: {'PASS' if not bad else f'FAIL - {bad} stale checksum(s)'}")
    return 0 if not bad else 1


def cmd_verify_release(path):
    """Verify the exact published Android 5.1 root release, including burn_key."""
    with open(path, "rb") as f:
        before = os.fstat(f.fileno())
        size = before.st_size
        if size != RELEASE_BYTES:
            raise SystemExit(f"release size mismatch: expected {RELEASE_BYTES}, found {size}")
        digest = sha256_stream(f)
        if digest != RELEASE_SHA256:
            raise SystemExit(f"release SHA256 mismatch: expected {RELEASE_SHA256}, found {digest}")
        print(f"  OK   release SHA256 {digest}")

        # Hash and parse through one descriptor so a path swap cannot validate
        # different bytes.  The metadata check also rejects concurrent writes.
        c = Container(path, fileobj=f)
        if cmd_verify(c):
            return 1
        item = next((it for it in c.items if it["name"] == "sys_config.fex"), None)
        if item is None:
            raise SystemExit("sys_config.fex is missing; cannot verify burn_key")
        text = c.read_item(item).decode("utf-8", errors="replace")
        in_target = False
        values = []
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].split(";", 1)[0].strip()
            if not line:
                continue
            if line.startswith("[") and line.endswith("]"):
                in_target = line[1:-1].strip().lower() == "target"
                continue
            if in_target:
                match = re.fullmatch(r"burn_key\s*=\s*([^\s]+)", line, re.IGNORECASE)
                if match:
                    values.append(match.group(1))
        if values != ["1"]:
            raise SystemExit(f"expected exactly one [target] burn_key=1, found {values!r}")
        after = os.fstat(f.fileno())
        identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        if identity(before) != identity(after):
            raise SystemExit("release image changed during verification")
    print("  OK   [target] burn_key=1")
    print("RELEASE-VERIFY-PASS")
    return 0


def cmd_roundtrip(src, out):
    n, notes = write_container(src, out, {})
    ssize = os.path.getsize(src)
    same = os.path.getsize(out) == ssize
    first = None
    if same:
        with open(src, "rb") as a, open(out, "rb") as b:
            off = 0
            while True:
                x = a.read(1 << 20)
                y = b.read(1 << 20)
                if x != y:
                    for i in range(min(len(x), len(y))):
                        if x[i] != y[i]:
                            first = off + i
                            break
                    same = False
                    break
                if not x:
                    break
                off += len(x)
    diffs = 0
    if not same:
        with open(src, "rb") as a, open(out, "rb") as b:
            pos = 0
            while True:
                x = a.read(1 << 20)
                y = b.read(1 << 20)
                if not x:
                    break
                if x != y:
                    for i in range(min(len(x), len(y))):
                        if x[i] != y[i]:
                            diffs += 1
                            if diffs <= 12:
                                print(f"    diff @ 0x{pos+i:08X}: "
                                      f"{x[i]:02X} -> {y[i]:02X}")
                pos += len(x)
    print(f"roundtrip: {ssize:,} -> {n:,} bytes")
    if not same and first is None:
        first = min(ssize, n)
    if notes:
        print("  the source image itself had stale verify companions:")
        for vname, target, old, new in notes:
            print(f"    {vname:<20} 0x{old:08X} -> 0x{new:08X}   ({target})")
    print(f"RESULT: {'IDENTICAL' if same else f'DIFFERENT at 0x{first:X} ({diffs} differing bytes)'}")
    return 0 if (same and not notes) else 1


def cmd_build(src, out, specs):
    repl = {}
    for s in specs:
        if "=" not in s:
            raise SystemExit(f"bad replacement spec: {s} (want name=path)")
        name, path = s.split("=", 1)
        if name in repl:
            raise SystemExit(f"duplicate replacement item: {name}")
        with open(path, "rb") as f:
            repl[name] = f.read()
        print(f"  {name:<24} <- {path}  ({len(repl[name]):,} bytes)")
    n, notes = write_container(src, out, repl)
    for vname, target, old, new in notes:
        print(f"  {vname:<24} 0x{old:08X} -> 0x{new:08X}   (resynced to {target})")
    print(f"wrote {out}  ({n:,} bytes / 0x{n:X})")
    return 0


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    mode = sys.argv[1]
    if mode == "list":
        if len(sys.argv) != 3:
            raise SystemExit("usage: imgrepack.py list <in.img>")
        cmd_list(sys.argv[2])
    elif mode == "verify":
        if len(sys.argv) != 3:
            raise SystemExit("usage: imgrepack.py verify <in.img>")
        sys.exit(cmd_verify(sys.argv[2]))
    elif mode == "verify-release":
        if len(sys.argv) != 3:
            raise SystemExit("usage: imgrepack.py verify-release <in.img>")
        sys.exit(cmd_verify_release(sys.argv[2]))
    elif mode == "roundtrip":
        if len(sys.argv) != 4:
            raise SystemExit("usage: imgrepack.py roundtrip <in.img> <out.img>")
        sys.exit(cmd_roundtrip(sys.argv[2], sys.argv[3]))
    elif mode == "build":
        if len(sys.argv) < 4:
            raise SystemExit("usage: imgrepack.py build <in.img> <out.img> [name=path ...]")
        sys.exit(cmd_build(sys.argv[2], sys.argv[3], sys.argv[4:]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
