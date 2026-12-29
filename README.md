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

Use Blood 0.0.25, Clang 16 or later and Make. The test suite also needs Python 3. With `ld.lld` installed, you can opt into link-time optimization with `make build LTO=full`.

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

```console
$ ./blood-grex ab xab yyab
^(?:x|yy)?ab$
$ seq -f '%04g-production-worker' 0 999 | ./blood-grex
^0[0-9]{3}-production-worker$
```

The first pattern makes the prefix optional and writes `ab` once. The second matches exactly 1,000 IDs. Its leading zero rules out `1000-production-worker`. The generator sorts examples and merges states with identical endings. Repeated groups like `ababab` are still spelled out.

## Generation time and output size

![blood-grex. 42.6% less time to turn 200,000 IDs into a regex. Median generation time. Current Blood 56.94 ms, Previous Blood 99.25 ms. Peak memory dropped from 55.7 to 30.8 MiB. 16 pairs  /  random IDs.](docs/benchmark.png)

On 200,000 generated IDs, median generation time fell from 99.25 to 56.94 ms across 16 pairs. Peak RSS went from 55.7 to 30.8 MiB. For small inputs, launching the process accounts for much of the time. The current `--version` command alone took 0.772 ms.

Each cell lists [grex 1.4.6](https://github.com/pemistahl/grex), previous Blood and current Blood, in order. Generation includes startup. Pattern sizes exclude the trailing newline.

| Workload | Generation, ms | Pattern bytes | Python compile, ms |
|---|---:|---:|---:|
| 86 package names | 29.792 / 0.882 / 0.815 | 812 / 816 / 816 | 0.523 / 0.517 / 0.519 |
| 10 literals | 1.905 / 0.900 / 0.899 | 55 / 56 / 56 | 0.185 / 0.143 / 0.129 |
| 1,000 IDs with a shared suffix | 70.164 / 1.193 / 0.911 | 38 / 29 / 29 | 0.032 / 0.027 / 0.027 |
| 10,000 sequential IDs | 48.209 / 1.449 / 1.280 | 29 / 16 / 16 | 0.037 / 0.039 / 0.022 |
| 366 sparse IDs | 25.699 / 0.989 / 0.888 | 1,560 / 1,364 / 1,364 | 1.188 / 1.051 / 1.048 |
| 1,000 random IDs | 889.774 / 1.869 / 1.400 | 8,770 / 8,554 / 8,554 | 5.787 / 5.605 / 5.643 |

The commands read identical lines on stdin. Medians cover 36 rounds per set, 12 for random IDs, and 13 Python compilations with the cache cleared each time. Each generator passed 12,462 positive and 64,479 negative full-match checks. Separate tests ran 125,292 probes across 180 patterns. The large timing case used a sample of 4,096 positive IDs plus near misses for validation.

Measurements include the [starting build](https://github.com/ruxir-ig/blood-grex/tree/77885fdc60fd93965c8b96b9ed9257784dd8449d) and the updated build on a Core i7-13620H running CachyOS and Blood 0.0.25. See [five optimization rounds](bench/rounds.md) for the changes and rejected experiments.

## Using the pattern

Use a Unicode-aware engine such as Python, Perl, PCRE2 in UTF mode, Rust regex, or JavaScript with the `u` flag. POSIX ERE lacks noncapturing groups. Avoid multiline and case-insensitive flags when you want exact matches.

- In Python, use `re.fullmatch` because `$` alone may accept a final newline. Perl and PCRE2 also allow a final newline before `$`. Use `\z` there for a strict end.
- Text is compared by code point, without Unicode normalization. Long sequences of nested prefixes can exceed an engine’s nesting limit.
- Use grex for word classes or case folding. Pattern size depends on the example set.

The tests run seeded examples and near misses. Installed copies of Node.js, Perl, ripgrep and pcre2grep add cross-engine checks.

[Measurement details](docs/measurements.json) · [Blood compiler](https://github.com/anomalyco/blood)
