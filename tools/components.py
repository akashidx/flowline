"""Offline Flowline 6.3 resources. Verify all members before creating files."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
import zipfile
import zlib

ROOT = Path(__file__).absolute().parent.parent
INDEX = ROOT / "tools" / "components.json"
INDEX_SHA256 = "c175e80e51b984f22daeefd30ec6b34403f79e6e089ebe8d320e120a71baeddc"
ENGINE = "app/engine/swmm5.exe"
PIN = "217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530"
CORE = {ENGINE, "app/chm2025.sqlite3", "app/rain25.sqlite3",
        "app/climate/grid.sqlite", "app/climate/soil.bin"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def regular(path, *, new=False):
    """Reject path links, Windows junctions and hard-linked files."""
    path = Path(path).absolute()
    for entry in (*reversed(path.parents), path):
        try:
            st = entry.lstat()
        except FileNotFoundError:
            if new:
                return
            raise
        require(not stat.S_ISLNK(st.st_mode) and not getattr(st, "st_file_attributes", 0) & 0x400,
                f"Links and reparse points are not accepted: {entry}")
        if entry == path:
            require(not new, f"Refusing to overwrite: {path}")
            require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, f"Not a single regular file: {path}")
        else:
            require(stat.S_ISDIR(st.st_mode), f"Not a directory: {entry}")


def manifest():
    regular(INDEX)
    raw = INDEX.read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == INDEX_SHA256, "Unexpected tools/components.json")
    data = json.loads(raw)
    require(len(data) == 663 and {p for p in data if not p.startswith("offline-manual/")} == CORE
            and data[ENGINE][1] == PIN, "Wrong manifest version")
    return data


def verify_file(path, name, expected):
    regular(path)
    size, checksum = expected
    require(path.stat().st_size == size, f"Size mismatch: {name}")
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == checksum, f"SHA-256 mismatch: {name}")


def verify_tree(root, index):
    for name, expected in index.items():
        verify_file(root / name, name, expected)


def process(z, index, root=None):
    """The names and sizes from the pinned local index are the only allowed paths."""
    infos = z.infolist()
    require(len(infos) == len(index) and {i.filename for i in infos} == set(index),
            "Missing, duplicate or extra members. Use the 6.3 resources ZIP without a wrapper directory.")
    for member in infos:
        name = member.filename
        require(member.orig_filename == name and not member.is_dir(), f"Invalid member name: {name}")
        require(not member.flag_bits & 1 and member.compress_type in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED),
                f"Unsupported ZIP member: {name}")
        require(stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG)
                and not member.external_attr & 0x410, f"Link or special file: {name}")
        require(member.file_size == index[name][0], f"Unexpected size: {name}")
        if root is not None:
            regular(root / name, new=True)
    for name, (_, expected) in index.items():
        with z.open(name) as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == expected, f"SHA-256 mismatch: {name}")
    if root is None:
        return
    # Only write into an exclusively used local checkout. Never replace a file.
    for name, (size, _) in index.items():
        dest = root / name
        regular(dest, new=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        regular(dest, new=True)
        with z.open(name) as src, dest.open("xb") as dst:
            left = size
            while left:
                data = src.read(min(left, 1024 * 1024))
                require(data, f"Unexpected end of member: {name}")
                dst.write(data)
                left -= len(data)
    verify_tree(root, index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="Flowline-6.3-Resources.zip")
    parser.add_argument("--install", action="store_true", help="Add the verified files to this clean checkout")
    args = parser.parse_args()
    if args.install and args.archive is None:
        parser.error("--install requires an archive")
    try:
        data = manifest()
        if args.archive is None:
            verify_tree(ROOT, data)
            mode = "Local files verified"
        else:
            regular(args.archive)
            if args.install:
                regular(ROOT / "app/main.py")
                regular(ROOT / "app/ui/index.html")
            with zipfile.ZipFile(args.archive) as z:
                process(z, data, ROOT if args.install else None)
            mode = "Added and verified" if args.install else "Archive verified, no changes"
        print(f"{mode}: {len(data)} files, {sum(size for size, _ in data.values()):,} bytes")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error) as e:
        print(f"Resources: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
