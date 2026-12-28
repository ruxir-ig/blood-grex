# blood-grex

Turn a list of strings into one anchored regular expression. By default, each example is literal. A dot in the input matches a dot.

```console
$ ./blood-grex cat car cart
^ca(?:t|rt?)$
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

## When speed costs space

![With 86 package names, generation took 0.76 ms with blood-grex and 25.95 ms with grex.](docs/benchmark.png)

The generator sorts the examples and builds a prefix tree. Branches become alternatives, adjacent characters can share a class, and a word that ends inside a longer word makes the rest optional. Duplicates and input order do not affect the result.

The trade-off is at the **end** of a word. If 1,000 strings end in `-production-worker`, this implementation repeats that suffix. [grex](https://github.com/pemistahl/grex) can factor it out.

| Examples | Generation, Blood / grex | Pattern bytes, Blood / grex |
|---|---:|---:|
| 10 short literals | 0.94 / 2.10 ms | 56 / 55 |
| 86 installed python-* package names | 0.76 / 25.95 ms | 818 / 812 |
| 1,000 numbers with a shared suffix | 3.56 / 70.39 ms | 20,556 / 38 |
| 10,000 sequential task IDs | 2.26 / 50.00 ms | 7,561 / 29 |

These are median process times on CachyOS, Core i7-13620H, against grex 1.4.6. Both read the same lines from stdin. The package-name case used 16 alternating pairs and the others used 24. Every pattern accepted its examples and rejected the generated near misses with Python’s `re.fullmatch`. The times exclude compiling and using the regex. For the shared suffix, compiling the Blood output in Python took another 10.69 ms, versus 0.03 ms for grex.

To try the shared-suffix case, run each command with the same input.

```sh
seq -f '%04g-production-worker' 0 999 | ./blood-grex | wc -c
seq -f '%04g-production-worker' 0 999 | grex - | wc -c
```

The counts include a trailing newline. Subtract one for the pattern alone.

## Using the pattern

Use a Unicode-aware engine such as Python, Perl, PCRE2 in UTF mode, Rust regex, or JavaScript with the `u` flag. POSIX ERE lacks noncapturing groups. Avoid multiline and case-insensitive flags when you want exact matches.

- In Python, use `re.fullmatch` because `$` alone may accept a final newline. Perl and PCRE2 also allow a final newline before `$`. Use `\z` there for a strict end.
- Text is compared by code point, without Unicode normalization. Long sequences of nested prefixes can exceed an engine’s nesting limit.
- For repetition detection, word classes, case folding, or shorter output on repeated suffixes, use grex.

The tests run seeded examples and near misses. Installed copies of Node.js, Perl, ripgrep and pcre2grep add cross-engine checks.

[Measurement details](docs/measurements.json) · [Blood compiler](https://github.com/anomalyco/blood)
