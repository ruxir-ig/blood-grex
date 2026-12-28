# blood-grex

Give it example strings and it prints a regular expression that matches those strings and nothing else. It is a small command-line tool written in [Blood](https://github.com/anomalyco/blood).

```console
$ blood-grex foobar foobaz
^fooba[rz]$

$ blood-grex foo foobar cat
^(?:cat|foo(?:bar)?)$

$ printf 'a.b\na.c\n' | blood-grex
^a\.[bc]$

$ blood-grex '' yes
^(?:yes)?$

$ blood-grex -d v1.22 v3.44
^v[0-9]\.[0-9]{2}$

$ blood-grex -- -1 -2
^-[12]$
```

## Usage

```text
blood-grex [OPTIONS] [--] EXAMPLE...
blood-grex [OPTIONS] < examples.txt
```

| Option | Effect |
|---|---|
| `-d`, `--digits` | Let each ASCII digit match any ASCII digit. Run lengths stay fixed. |
| `-h`, `--help` | Print help. |
| `-V`, `--version` | Print the version. |
| `--` | Treat everything after this as examples. |

- **Arguments:** each one is an example, and `''` is the empty string. Standard input is not read.
- **Standard input:** without example arguments, each line is an example and a blank line is the empty string. Lines end at LF. A CR is kept as part of the example, so convert CRLF files first.
- **Exit status:** 0 for success, 1 for an input or output error (including invalid UTF-8), 2 for a usage error.

## How it works

The examples go into a trie, a tree in which strings share their common prefixes. The regex is that tree written out:

- Branches become `(?:a…|b…)`.
- Single-character endings become a class such as `[a-c]`.
- An example that is a prefix of another makes the rest optional with `?`.

Regex syntax is escaped, and control characters are written as escapes such as `\n` or `\x00`, so the output is always one line. The order of the examples and any duplicates do not matter.

Without `-d`, nothing is generalised. With `-d`, `v1.22` also stands for `v9.07`, but not for `v10.22`.

## Limitations

- **Engines:** the output is for Unicode-aware engines: PCRE2 in UTF mode, Perl, Python `re`, JavaScript with the `u` flag, and Rust (ripgrep). POSIX `grep -E` does not support `(?:…)`. Use the regex without flags such as multiline, verbose or ignore-case.
- **Final newline:** in Perl, PCRE2 and Python, `$` also matches just before a newline at the very end of the text. Use `re.fullmatch` in Python, or replace the final `$` with `\z` in Perl and PCRE2, if that matters.
- **Size of the output:** only prefixes are shared. `walking talking` gives `^(?:talking|walking)$`, and repeats are not detected.
- **Nested prefixes:** examples that each extend the last (`a`, `aa`, `aaa`, …) nest one group per step. In local tests ripgrep refused more than 84 such steps, PCRE2 252 and Python 497.
- **Unicode:** characters are compared by code point. `é` as one code point and `e` plus a combining accent are different strings.
- **Compared with [grex](https://github.com/pemistahl/grex):** this covers a small part of what grex does. It has no word or space classes, repetition detection, case-insensitive mode, capture groups or verbose output.

## Build and test

You need Blood 0.0.25 and Clang 16 or later. The tests also need Python 3.

```sh
make build   # writes ./blood-grex
make test    # builds, then runs the Blood unit tests and the black-box tests
```

The black-box tests run the program on fixed and seeded random examples. They check every example, plus near misses, in Python. Perl, Node.js, ripgrep and pcre2grep repeat those checks when they are installed.
