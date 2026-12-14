from pathlib import Path

import pytest

from batchrep.cli import main
from batchrep.core import Options, run


def write(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_basic_replace_in_folder(tmp_path):
    a = write(tmp_path / "a.txt", b"Plan 2030, budget 2030.\n")
    b = write(tmp_path / "sub" / "b.txt", b"Year: 2030\n")
    assert main(["2030", "2031", str(tmp_path), "--yes", "-q"]) == 0
    assert a.read_bytes() == b"Plan 2031, budget 2031.\n"
    assert b.read_bytes() == b"Year: 2031\n"


def test_dry_run_changes_nothing(tmp_path):
    a = write(tmp_path / "a.txt", b"2030\n")
    assert main(["2030", "2031", str(tmp_path), "--dry-run"]) == 0
    assert a.read_bytes() == b"2030\n"


def test_whole_word(tmp_path):
    a = write(tmp_path / "a.txt", b"2030 and 203045\n")
    main(["2030", "2031", str(tmp_path), "-w", "-y", "-q"])
    assert a.read_bytes() == b"2031 and 203045\n"


def test_preserves_crlf_and_bom(tmp_path):
    a = write(tmp_path / "win.txt", b"\xef\xbb\xbfline 2030\r\nnext\r\n")
    main(["2030", "2031", str(tmp_path), "-y", "-q"])
    assert a.read_bytes() == b"\xef\xbb\xbfline 2031\r\nnext\r\n"


def test_unicode_text(tmp_path):
    a = write(tmp_path / "tr.txt", "İstanbul şehri 2030 yılı\n".encode("utf-8"))
    main(["şehri", "kenti", str(tmp_path), "-y", "-q"])
    assert a.read_text(encoding="utf-8") == "İstanbul kenti 2030 yılı\n"


def test_skips_binary(tmp_path):
    binfile = write(tmp_path / "img.bin", b"\x00\x012030\x00")
    main(["2030", "2031", str(tmp_path), "-y", "-q"])
    assert binfile.read_bytes() == b"\x00\x012030\x00"


def test_include_and_exclude(tmp_path):
    txt = write(tmp_path / "a.txt", b"2030")
    md = write(tmp_path / "a.md", b"2030")
    log = write(tmp_path / "skip.log", b"2030")
    main(["2030", "2031", str(tmp_path), "--include", "*.txt", "--include", "*.md",
          "--exclude", "a.md", "-y", "-q"])
    assert txt.read_bytes() == b"2031"
    assert md.read_bytes() == b"2030"
    assert log.read_bytes() == b"2030"


def test_no_recursive(tmp_path):
    top = write(tmp_path / "a.txt", b"2030")
    deep = write(tmp_path / "sub" / "b.txt", b"2030")
    main(["2030", "2031", str(tmp_path), "--no-recursive", "-y", "-q"])
    assert top.read_bytes() == b"2031"
    assert deep.read_bytes() == b"2030"


def test_skips_git_and_hidden(tmp_path):
    git = write(tmp_path / ".git" / "config", b"2030")
    hidden = write(tmp_path / ".env", b"2030")
    main(["2030", "2031", str(tmp_path), "-y", "-q"])
    assert git.read_bytes() == b"2030"
    assert hidden.read_bytes() == b"2030"


def test_regex_with_groups(tmp_path):
    a = write(tmp_path / "a.txt", b"2030-01-15\n")
    main([r"(\d{4})-(\d{2})-(\d{2})", r"\3.\2.\1", str(tmp_path), "-r", "-y", "-q"])
    assert a.read_bytes() == b"15.01.2030\n"


def test_literal_backslash_replacement(tmp_path):
    a = write(tmp_path / "a.txt", b"path: C:/old\n")
    main(["C:/old", r"C:\new\1", str(tmp_path), "-y", "-q"])
    assert a.read_bytes() == b"path: C:\\new\\1\n"


def test_ignore_case(tmp_path):
    a = write(tmp_path / "a.txt", b"Hello hello HELLO")
    main(["hello", "hi", str(tmp_path), "-i", "-y", "-q"])
    assert a.read_bytes() == b"hi hi hi"


def test_backup(tmp_path):
    a = write(tmp_path / "a.txt", b"2030")
    main(["2030", "2031", str(tmp_path), "-b", "-y", "-q"])
    assert a.read_bytes() == b"2031"
    assert (tmp_path / "a.txt.bak").read_bytes() == b"2030"


def test_custom_encoding(tmp_path):
    a = write(tmp_path / "a.txt", "Çağrı 2030".encode("cp1254"))
    main(["2030", "2031", str(tmp_path), "--encoding", "cp1254", "-y", "-q"])
    assert a.read_bytes().decode("cp1254") == "Çağrı 2031"


def test_missing_path(tmp_path):
    assert main(["a", "b", str(tmp_path / "nope")]) == 2


def test_api(tmp_path):
    write(tmp_path / "a.txt", b"x 2030 2030")
    results = run([tmp_path], Options(find="2030", replace="2031", dry_run=True))
    assert [r.count for r in results] == [2]


def test_non_tty_requires_yes(tmp_path, monkeypatch):
    a = write(tmp_path / "a.txt", b"2030")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert main(["2030", "2031", str(tmp_path)]) == 1
    assert a.read_bytes() == b"2030"
