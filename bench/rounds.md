# Five optimization rounds, 2026-12-29

Baseline: `9dda40e`, the program in `77885fd`. Each round builds on the best build of the round before.

## Protocol

- Core i7-13620H, CachyOS, Blood 0.0.25, release builds, one performance core. The governor was `powersave`, and other jobs were running on the machine.
- A small C program starts each build once per round in random order, with the examples on stdin. It takes the wall time of the whole process, 150 to 250 rounds per case and 6 for the 200,000 IDs. Ratios are medians of paired ratios, and intervals are bootstrapped.
- User instructions, user cycles, page faults and peak memory were read for every variant. A single-stepping profiler and a cycle sampler showed where the time went.
- In rounds 1 to 4 the output had to be **byte for byte** that of the round before, on the nine sets below and on 2,520 random sets per build, each with and without `-d`. Round 5 changes output, so its patterns were checked against the examples and near misses instead.

| Set | Examples |
|---|---|
| literals | 10 short words |
| python | 86 installed `python-*` package names |
| packages | all 1,839 installed package names |
| random IDs | 1,000 `build-` + 8 random hex digits |
| sparse IDs | 366 of 5,000 `NNNN.audit.log` |
| pages | `page-1.html` to `page-999.html` |
| suffix | 1,000 `NNNN-production-worker` |
| sequence | 10,000 `task-NNNNN` |
| 200k IDs | 200,000 random IDs |

## Results

Time relative to the baseline after each round, lower is better:

| Set | Baseline | 1 | 2 | 3 | 4 | 5 | Final | 95% interval |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| literals | 0.286 ms | 1.01 | 0.98 | 0.98 | 0.99 | 0.98 | 0.282 ms | 0.976 to 0.985 |
| python | 0.348 ms | 1.00 | 0.97 | 0.95 | 0.92 | 0.92 | 0.319 ms | 0.913 to 0.921 |
| packages | 1.385 ms | 0.98 | 0.88 | 0.77 | 0.68 | 0.66 | 0.914 ms | 0.659 to 0.664 |
| random IDs | 0.902 ms | 0.99 | 0.87 | 0.79 | 0.71 | 0.69 | 0.621 ms | 0.685 to 0.691 |
| sparse IDs | 0.433 ms | 0.97 | 0.92 | 0.88 | 0.86 | 0.85 | 0.366 ms | 0.843 to 0.851 |
| pages | 0.417 ms | 0.93 | 0.91 | 0.91 | 0.92 | 0.92 | 0.382 ms | 0.913 to 0.922 |
| suffix | 0.495 ms | 0.82 | 0.79 | 0.76 | 0.74 | 0.73 | 0.363 ms | 0.729 to 0.737 |
| sequence | 0.681 ms | 0.83 | 0.79 | 0.79 | 0.74 | 0.73 | 0.499 ms | 0.728 to 0.737 |
| 200k IDs | 94.5 ms | 0.95 | 0.89 | 0.77 | 0.56 | 0.52 | 48.7 ms | 0.513 to 0.527 |

The columns come from three separate runs, so differences of 0.01 between them mean nothing.

Peak memory, baseline to final: 200k IDs 57.3 to 34.1 MB (it varies by a few MB between runs), packages 2,960 to 2,580 KiB, random IDs 2,704 to 2,452 KiB, literals 2,320 to 2,196 KiB. The other sets changed by 4 KiB or less.

Pattern bytes and Python compile time on these nine sets did not change.

## Round 1: build from shared byte prefixes (`b2ef56c`)

- **Bottleneck:** every character of every word opened and closed its own list of edges, and every state went through a general hash lookup.
- **Kept:** only states where words part or end are kept open. The rest of a word is linked as a run of single-edge states, which have their own lookup. Suffix 0.82, sequence 0.83.
- **Rejected:** the same without the separate lookup. It ran 21% fewer instructions on suffix but took 35% *more* cycles, because each edge went through memory.

## Round 2: one compact state table (`68b8436`)

- **Bottleneck:** three copies of the input, and about 70 bytes per state in nine tables.
- **Kept:** a single-edge state is just its character and target, in a table that the automaton and the plan share. Only forks have more. Peak memory for 200k IDs fell from about 55 to 31 MB, random IDs took 0.87.
- **Rejected:** growing the hash table 2x instead of 4x (3 to 4% slower), filling it to 75% (7 to 10% slower), and starting it at 256 slots (python 2% slower). None of them saved memory worth having.

## Round 3: plan and print directly (`56317a2`)

- **Bottleneck:** each printed character was held back in case it repeats, and each fork went through the merge step.
- **Kept:** characters are held back only if the next part can repeat them, forks without an early meeting point skip the merge, and single-edge states get a cheaper hash. Packages 0.77, random IDs 0.79.
- **Rejected:** `@inline` on the two hottest printing helpers. The instruction counts were identical.

## Round 4: sorting, stalls and mispredictions (`d0e8049`)

- **Bottleneck:** removing the table of widths and tightening the print loop cut instructions by 13% on packages, but cycles by only 3%. The rest was mispredicted branches in the walk that finds where paths meet, and a store-to-load stall on the print stack.
- **Kept:** both of those changes, a walk that does not branch on which path is higher, one stack frame per open group, and a sort on the eight bytes after the prefix all words share. Packages 0.68, 200k IDs 0.56.
- **No gain:** pages, which measured 0.91 before and 0.92 after.

## Round 5: pattern size (`f756d5a`)

- **Kept:** several exits can now be taken out as one optional prefix: `ab`, `xab`, `yyab` give `(?:x|yy)?ab` instead of `(?:ab|xab|yyab)`. It replaces one lookup per exit by one pass, so it is also a little faster.
- **Kept:** `.`, `?`, `*` and `+` are no longer escaped inside a class.
- Over 2,240 random sets with and without `-d`, 270 patterns got shorter and none longer, but the total shrank by only 0.13%. The nine sets above have nothing for these rules to shorten.
- **Rejected:** leaving `$ ( ) { } |` and a final `-` unescaped in classes as well. All the unescaping together saved about 0.03%, and such a class breaks in Perl source or under the `v` flag of JavaScript.
- **Not tried:** factoring endings first, as grex does. grex gets python to 812 bytes that way, against 816 here.

## Build modes

Measured on the round 4 code against the default release build:

- `--opt 3` made no difference, `--opt s` was up to 2% slower and `--lto thin` up to 2% slower.
- `--lto full` was 4 to 12% faster on every set. It needs `lld`, so it is not the default: use `make LTO=full`. With it the final code takes 0.260 ms on literals and 0.583 ms on random IDs.
- A statically linked build took 0.77 on literals and 0.90 on random IDs, and up to 0.8 MB less memory. Blood 0.0.25 has no option for it with glibc. It was forced with a wrapper around Clang and is not in the Makefile. The musl target is supported, but needs a musl sysroot, which was not installed.

## What is left

A Blood program that only copies stdin to stdout took this long in the same runs. It is the practical floor for this design and toolchain, not a physical limit:

| Set | Floor | Final | Above the floor, baseline to final |
|---|---:|---:|---|
| literals | 0.253 ms | 0.282 ms | 0.034 to 0.029 ms, 13% less |
| python | 0.257 ms | 0.319 ms | 0.091 to 0.063 ms, 31% less |
| packages | 0.281 ms | 0.914 ms | 1.103 to 0.632 ms, 43% less |
| random IDs | 0.274 ms | 0.621 ms | 0.628 to 0.347 ms, 45% less |
| suffix | 0.258 ms | 0.363 ms | 0.237 to 0.105 ms, 56% less |
| 200k IDs | 1.6 ms | 48.7 ms | 92.9 to 47.1 ms, 49% less |

- An 80% cut of the total time is out of reach for the small sets: the floor alone is 88% of the baseline on literals and 74% on python. No set reached 80%.
- A C program that does nothing takes 0.19 ms here. Blood's allocator also reads the whole environment once, about a third of all instructions on literals in the shell used here.
- Memory has the same kind of floor: 2,140 KiB of the 2,196 KiB on literals.
- For larger sets the time is spread over building, sorting, planning and printing, with no single hot spot left.
- Repeated groups such as `ababab` are still spelled out, and prefix chains such as `a`, `ab`, `abc` still nest one group per step.
