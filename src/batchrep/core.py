"""find files and replace text in them"""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

DEFAULT_EXCLUDE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__",
    ".venv", "venv", ".idea", ".vscode", "dist", "build",
}

BOM = b"\xef\xbb\xbf"


@dataclass
class Options:
    find: str
    replace: str
    regex: bool = False
    ignore_case: bool = False
    whole_word: bool = False
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    recursive: bool = True
    hidden: bool = False
    encoding: str = "auto"
    backup: bool = False
    dry_run: bool = False


@dataclass
class FileResult:
    path: Path
    count: int = 0
    skipped: str | None = None
    old_text: str = ""
    new_text: str = ""


def build_pattern(opts: Options) -> re.Pattern[str]:
    pattern = opts.find if opts.regex else re.escape(opts.find)
    if opts.whole_word:
        pattern = rf"\b(?:{pattern})\b"
    flags = re.MULTILINE
    if opts.ignore_case:
        flags |= re.IGNORECASE
    return re.compile(pattern, flags)


def _matches_any(name: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _is_hidden(name: str) -> bool:
    return name.startswith(".")


def iter_files(paths: Iterable[str | Path], opts: Options) -> Iterator[Path]:
    """Yield files under the given paths, honoring include/exclude rules."""
    seen: set[Path] = set()
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            candidates: Iterable[Path] = [p]
        elif p.is_dir():
            candidates = _walk(p, opts)
        else:
            continue
        for f in candidates:
            key = f.resolve()
            if key in seen:
                continue
            seen.add(key)
            if opts.include and not _matches_any(f.name, opts.include):
                continue
            if opts.exclude and _matches_any(f.name, opts.exclude):
                continue
            yield f


def _walk(root: Path, opts: Options) -> Iterator[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in DEFAULT_EXCLUDE_DIRS
            and (opts.hidden or not _is_hidden(d))
            and not _matches_any(d, opts.exclude)
        )
        for name in sorted(filenames):
            if not opts.hidden and _is_hidden(name):
                continue
            yield Path(dirpath) / name
        if not opts.recursive:
            break


def decode(data: bytes, encoding: str) -> tuple[str, str] | None:
    """Return (text, encoding_used) or None if the file looks binary/undecodable."""
    if b"\x00" in data[:8192]:
        return None
    if encoding != "auto":
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            return None
    if data.startswith(BOM):
        return data[len(BOM):].decode("utf-8", errors="strict"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return None


def encode(text: str, encoding: str) -> bytes:
    if encoding == "utf-8-sig":
        return BOM + text.encode("utf-8")
    return text.encode(encoding)


def atomic_write(path: Path, data: bytes) -> None:
    # write to a temp file first so we never leave a half written file
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        try:
            shutil.copymode(path, tmp)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def process_file(path: Path, pattern: re.Pattern[str], opts: Options) -> FileResult:
    result = FileResult(path=path)
    try:
        data = path.read_bytes()
    except OSError as exc:
        result.skipped = f"cannot read ({exc.strerror or exc})"
        return result

    decoded = decode(data, opts.encoding)
    if decoded is None:
        result.skipped = "binary or not decodable (try --encoding)"
        return result
    text, used_encoding = decoded

    replacement = opts.replace if opts.regex else opts.replace.replace("\\", "\\\\")
    try:
        new_text, count = pattern.subn(replacement, text)
    except re.error as exc:
        raise ValueError(f"invalid replacement: {exc}") from exc

    result.count = count
    if count == 0 or new_text == text:
        result.count = 0
        return result

    result.old_text, result.new_text = text, new_text
    if opts.dry_run:
        return result

    if opts.backup:
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    atomic_write(path, encode(new_text, used_encoding))
    return result


def run(paths: Iterable[str | Path], opts: Options) -> list[FileResult]:
    pattern = build_pattern(opts)
    return [process_file(f, pattern, opts) for f in iter_files(paths, opts)]
