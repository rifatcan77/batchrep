# batchrep

[![tests](https://github.com/rifatcan77/batchrep/actions/workflows/tests.yml/badge.svg)](https://github.com/rifatcan77/batchrep/actions/workflows/tests.yml)

Find & replace text in lots of files at once. Works the same on Windows, macOS and Linux, no dependencies.

I made this because I kept needing to change things like a year (2030 -> 2031) across a whole folder of documents, and `sed -i` works differently on Mac, doesn't exist on Windows, and is easy to mess up.

```
$ batchrep 2030 2031 ./docs -w
    2  docs/report.txt
    1  docs/notes/plan.md
Would replace 3 match(es) in 2 file(s).
Apply these changes? [y/N] y
Replaced 3 match(es) in 2 file(s).
```

It always shows what it's going to change and asks first. Line endings (CRLF/LF) and UTF-8 BOM are kept as they were, binary files are skipped, and `.git`, `node_modules`, `venv` and hidden files are ignored.

## Install

Needs Python 3.9 or newer.

```
pip install git+https://github.com/rifatcan77/batchrep
```

or clone it and run `pip install .`

## Usage

```
batchrep FIND REPLACE [PATHS...] [options]
```

If you don't give a path it uses the current folder.

```
-n, --dry-run        only show what would change
-d, --diff           show line by line diff
-y, --yes            don't ask, just do it (for scripts)
-w, --whole-word     2030 won't match inside 203045
-i, --ignore-case
-r, --regex          FIND is a regex, \1 works in REPLACE
--include "*.txt"    only these files (can repeat)
--exclude NAME       skip these files/folders (can repeat)
--no-recursive       don't go into subfolders
--hidden             include hidden files too
-b, --backup         keep a .bak copy
--encoding cp1254    for files that aren't UTF-8
-q, --quiet
```

Some examples:

```
batchrep 2030 2031 . --include "*.txt" --include "*.md" -w --diff -n
batchrep "Acme Corp" "Acme Inc" . -i --backup
batchrep "(\d{4})-(\d{2})-(\d{2})" "\3.\2.\1" ./data -r
```

On Windows use double quotes, not single quotes.

You can also use it from Python:

```python
from batchrep import Options, run

for r in run(["./docs"], Options(find="2030", replace="2031", whole_word=True)):
    if r.count:
        print(r.path, r.count)
```

## Development

```
pip install -e . pytest
pytest
```

Issues and PRs welcome.

## Türkçe

Bir klasördeki bütün metin dosyalarında toplu bul-değiştir yapar. Örneğin tüm dosyalardaki 2030'ları 2031 yapmak için:

```
batchrep 2030 2031 "C:\Belgeler\Raporlar" -w
```

Önce neyin değişeceğini gösterir, onay verince yazar. Türkçe karakterlerde sorun yok. Eski Windows dosyaları (ANSI) için `--encoding cp1254` ekleyin.

## License

MIT
