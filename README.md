# blood-grex

Turn a list of strings into one anchored regular expression. By default, each example is literal. A dot in the input matches a dot.

```console
$ ./blood-grex cat car cart
^ca(?:rt?|t)$
$ printf 'a.b\na.c\n' | ./blood-grex
^a\.[bc]$
$ ./blood-grex -d v1.22 v3.44
^v[0-9]\.[0-9]{2}$
```

## Build and run

Use Blood 0.0.25, Clang 16 or later and Make. The test suite also needs Python 3.

```sh
make build
./blood-grex -- -1 -2
./blood-grex '' yes
printf 'api/v1\napi/v2\n' | ./blood-grex
make test
```

Pass examples as arguments or pipe one example per line. Arguments take precedence over stdin. Use `--` before examples starting with a dash. A blank line or `''` is the empty string. Input is UTF-8, and a carriage return before a newline stays part of the example.

- `-d` or `--digits` lets each ASCII digit stand for any digit from 0 to 9. In the version example above, `v9.07` matches and `v10.22` does not.
- `-h` prints help. `-V` prints the version.
- Exit codes are 0 for success, 1 for an I/O or encoding failure, and 2 for incorrect usage.

## How small is the pattern?

![The regex for 1,000 names with a shared suffix takes 29 bytes, down from 20,556 in the previous Blood build.](docs/benchmark.png)

Give the tool `0000-production-worker` through `0999-production-worker` and it prints one expression.

```text
^0[0-9]{3}-production-worker$
```

The leading zero matters. The example set stops at 0999, so `1000-production-worker` must fail. The generator sorts the examples and merges states that accept the same endings. It can then share prefixes and suffixes and shorten repeated characters or classes. Duplicates and input order do not change the pattern.

To try it, run these from the repository root.

```sh
seq -f '%04g-production-worker' 0 999 | ./blood-grex
seq -f '%04g-production-worker' 0 999 | grex -
```

## Measurements

Each cell gives [grex 1.4.6](https://github.com/pemistahl/grex), the [previous Blood build](https://github.com/ruxir-ig/blood-grex/tree/2f15a37d3c5e5943c3ec663f1eb3557cf9b331fa) and the current build, in that order.

| Examples | Generation, ms | Pattern bytes | Python compilation, ms |
|---|---:|---:|---:|
| Installed Python packages | 28.47 / 0.89 / 0.93 | 812 / 818 / 816 | 0.499 / 0.515 / 0.512 |
| 10 short literals | 2.06 / 0.97 / 1.00 | 55 / 56 / 56 | 0.109 / 0.129 / 0.128 |
| 1,000 IDs with a shared suffix | 68.95 / 3.66 / 1.17 | 38 / 20,556 / 29 | 0.071 / 10.410 / 0.027 |
| 10,000 sequential IDs | 51.73 / 2.29 / 1.56 | 29 / 7,561 / 16 | 0.059 / 4.843 / 0.022 |
| 366 sparse IDs | 23.55 / 1.52 / 1.02 | 1,560 / 6,021 / 1,364 | 1.169 / 3.296 / 1.046 |
| 1,000 random build IDs | 891.42 / 1.93 / 1.98 | 8,770 / 8,567 / 8,554 | 5.831 / 5.627 / 5.637 |

The shared-suffix pattern shrank from 20,556 bytes to 29. On the 86 installed `python-*` package names, generation took 0.93 ms here and 28.47 ms in grex. For inputs with few common endings, the extra planning can cost more than it saves. In these runs, generation was 2–5% slower than the previous Blood version on package names, short literals and random IDs. Repeated groups such as `ababab` are left as literals.

All commands read the same lines from stdin. Generation includes process startup. Pattern sizes exclude the final newline. I measured 36 rounds per case, 12 for the random IDs, with three warmups and all six program orders equally represented. The machine ran CachyOS on a Core i7-13620H. The compilation column measures 13 separate cache-cleared runs in Python 3.14.

All patterns passed `re.fullmatch` checks on 12,462 positive and 64,479 negative inputs per generator. Separate randomized tests checked 125,292 probes across 180 patterns, including Unicode and digit generalization.

## Using the pattern

Use a Unicode-aware engine such as Python, Perl, PCRE2 in UTF mode, Rust regex, or JavaScript with the `u` flag. POSIX ERE lacks noncapturing groups. Avoid multiline and case-insensitive flags when you want exact matches.

- In Python, use `re.fullmatch` because `$` alone may accept a final newline. Perl and PCRE2 also allow a final newline before `$`. Use `\z` there for a strict end.
- Text is compared by code point, without Unicode normalization. Long sequences of nested prefixes can exceed an engine’s nesting limit.
- Use grex for word classes or case folding. Pattern size depends on the example set.

The tests run seeded examples and near misses. Installed copies of Node.js, Perl, ripgrep and pcre2grep add cross-engine checks.

[Measurement details](docs/measurements.json) · [Blood compiler](https://github.com/anomalyco/blood)
