"""Command-line interface for batchrep."""

from __future__ import annotations

import argparse
import difflib
import os
import sys
from pathlib import Path

from . import __version__
from .core import Options, run


def _supports_color(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if not hasattr(stream, "isatty") or not stream.isatty():
        return False
    if os.name == "nt":
        os.system("")  # colors on windows
    return True


class Painter:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def __call__(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="batchrep",
        description="Find and replace text in many files at once (Windows, macOS, Linux).",
        epilog='Example: batchrep 2030 2031 ./docs --include "*.txt" --whole-word',
    )
    p.add_argument("find", help="text (or regex with -r) to search for")
    p.add_argument("replace", help="replacement text (with -r, \\1 or \\g<name> work)")
    p.add_argument("paths", nargs="*", default=["."], help="files or folders (default: current folder)")
    p.add_argument("-r", "--regex", action="store_true", help="treat FIND as a regular expression")
    p.add_argument("-i", "--ignore-case", action="store_true", help="case-insensitive matching")
    p.add_argument("-w", "--whole-word", action="store_true", help="match whole words only")
    p.add_argument("--include", action="append", default=[], metavar="GLOB",
                   help='only files matching this name pattern, e.g. "*.txt" (repeatable)')
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                   help="skip files/folders matching this pattern (repeatable)")
    p.add_argument("--no-recursive", action="store_true", help="do not go into subfolders")
    p.add_argument("--hidden", action="store_true", help="include hidden files and folders")
    p.add_argument("--encoding", default="auto",
                   help="file encoding, e.g. cp1254 or latin-1 (default: auto = UTF-8, with or without BOM)")
    p.add_argument("-n", "--dry-run", action="store_true", help="show what would change, write nothing")
    p.add_argument("-d", "--diff", action="store_true", help="show a line-by-line diff of each change")
    p.add_argument("-b", "--backup", action="store_true", help="keep a .bak copy of each changed file")
    p.add_argument("-y", "--yes", action="store_true", help="apply without asking for confirmation")
    p.add_argument("-q", "--quiet", action="store_true", help="only print the summary")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _print_diff(res, paint: Painter) -> None:
    diff = difflib.unified_diff(
        res.old_text.splitlines(), res.new_text.splitlines(),
        fromfile=str(res.path), tofile=str(res.path), lineterm="", n=1,
    )
    for line in diff:
        if line.startswith(("+++", "---")):
            print(paint(line, "1"))
        elif line.startswith("+"):
            print(paint(line, "32"))
        elif line.startswith("-"):
            print(paint(line, "31"))
        elif line.startswith("@@"):
            print(paint(line, "36"))
        else:
            print(line)


def _report(results, args, paint: Painter, applied: bool) -> tuple[int, int]:
    files = total = 0
    for res in results:
        if res.skipped:
            if not args.quiet and args.include:
                print(paint(f"skip  {res.path}: {res.skipped}", "33"), file=sys.stderr)
            continue
        if res.count:
            files += 1
            total += res.count
            if not args.quiet:
                print(f"{paint(str(res.count).rjust(5), '32')}  {res.path}")
                if args.diff:
                    _print_diff(res, paint)
    verb = "Replaced" if applied else "Would replace"
    print(paint(f"{verb} {total} match(es) in {files} file(s).", "1"))
    return files, total


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    args = build_parser().parse_args(argv)
    if args.find == "":
        print("batchrep: FIND must not be empty", file=sys.stderr)
        return 2
    for p in args.paths:
        if not Path(p).exists():
            print(f"batchrep: path not found: {p}", file=sys.stderr)
            return 2

    paint = Painter(_supports_color(sys.stdout))
    opts = Options(
        find=args.find, replace=args.replace, regex=args.regex,
        ignore_case=args.ignore_case, whole_word=args.whole_word,
        include=args.include, exclude=args.exclude,
        recursive=not args.no_recursive, hidden=args.hidden,
        encoding=args.encoding, backup=args.backup, dry_run=True,
    )

    try:
        preview = run(args.paths, opts)
    except (ValueError, LookupError) as exc:
        print(f"batchrep: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"batchrep: {exc}", file=sys.stderr)
        return 2

    files, _ = _report(preview, args, paint, applied=False)
    if args.dry_run or files == 0:
        return 0

    if not args.yes:
        if not sys.stdin.isatty():
            print("Not a terminal: re-run with --yes to apply.", file=sys.stderr)
            return 1
        answer = input("Apply these changes? [y/N] ").strip().lower()
        if answer not in ("y", "yes", "e", "evet"):
            print("Nothing changed.")
            return 0

    opts.dry_run = False
    changed = [r.path for r in preview if r.count]
    results = run(changed, opts)
    args.quiet = True
    _report(results, args, paint, applied=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
