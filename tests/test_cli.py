"""Run from the repository root with python3 -B tests/test_cli.py."""
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import string
import subprocess
import unittest
import warnings

BIN = os.environ.get("BLOOD_GREX", Path(__file__).resolve().parents[1] / "blood-grex")
EXACT = [
    (["abc"], "^abc$"), ([""], "^$"), (["foobar", "foobaz"], "^fooba[rz]$"),
    (["foo", "foobar"], "^foo(?:bar)?$"), (["a", "ab"], "^ab?$"),
    (["cat", "dog"], "^(?:cat|dog)$"), (["", "a"], "^a?$"),
    (list("abc"), "^[a-c]$"), (["a.b"], r"^a\.b$"),
    (["cat", "bat"], "^[bc]at$"), (["walking", "talking"], "^[tw]alking$"),
    (["cats", "dogs"], "^(?:cat|dog)s$"), (["foo-next", "bar-next", "x"], "^(?:(?:bar|foo)-next|x)$"),
    (["foo-new", "bar-new", "x"], "^(?:bar-new|foo-new|x)$"),
    (["ab", "xab", "yyab"], "^(?:x|yy)?ab$"), (["1", "x-1", "y.1", "x-", "y.", ""], r"^(?:x-|y\.)?1?$"),
    (list(".?*+$("), r"^[\$\(*+.?]$"), (list("-."), r"^[\-.]$"),
    (["a", "aa"], "^aa?$"), (["", "a", "aa", "aaa"], "^a{0,3}$"), (["ab", "aab", "aaab"], "^a{1,3}b$"),
    (["aaaa"], "^aaaa$"), (["a" * 40], "^a{40}$"), (["." * 4], r"^\.{4}$"),
    (["\n\r\t"], r"^\n\r\t$"), (["é中😀٣"], "^é中😀٣$"),
]
DIGITS = [(["v1.22", "v3.44"], r"^v[0-9]\.[0-9]{2}$"),
          (["1", "12"], "^[0-9]{1,2}$"), (["1", "123"], "^[0-9](?:[0-9]{2})?$"), (["٣2"], "^٣[0-9]$"),
          ([".", "/", "7", ":"], r"^[./0-9:]$")]


def cases():
    for digits, table in enumerate((EXACT, DIGITS)):
        for words, expected in table:
            yield words, digits, expected
    for c in string.punctuation:
        yield [c], False, None
        yield ["x" + c + "y"], False, None
    for words in [list(string.punctuation), list("^-][\\&~"), list("éêë"),
                  ["é", "é", "中国", "中文", "😀", "😁", "😂", "🦊"],
                  ["", "a", "ab", "abc", "abcd", "xyz"], ["-", "--", "-d", "--help"],
                  ["a\nb", "a\rb", "\t"], ["a\rb", "\t", "\0"], ["v1", "v123", "v99999", "٣", "v１"],
                  ["a1x", "a2y", "b3z", "a44q", "a", "a1"]]:
        for digits in (False, True):
            yield words, digits, None
    for i in [*range(32), 127]:
        if i not in (9, 10, 13):
            yield [chr(i)], False, None
    rng = random.Random(7201)
    # Sets with much to share: products of a few parts with holes, number ranges and repeats.
    for n in range(60):
        parts = [["".join(rng.choices("abx1é-.]", k=rng.randrange(4))) for _ in range(rng.randint(1, 3))]
                 for _ in range(rng.randint(2, 4))]
        words = sorted({"".join(p) for p in itertools.product(*parts)})
        products = rng.sample(words, rng.randint((len(words) + 1) // 2, len(words)))
        low = rng.randrange(120)
        numbers = [f"{i:{rng.choice(['', '03'])}}{rng.choice(['', '.t', '.tar'])}"
                   for i in range(low, low + rng.randint(1, 25))]
        repeats = ["é" * i + rng.choice(["", "b", "ab"]) for i in rng.sample(range(14), 5)]
        for digits in (False, True):
            yield (products, numbers, repeats)[n % 3], digits, None
    alphabet = "aaZ09٣é中😀😁́.^$*?()[]-\\|&~ \t\r"
    for _ in range(220):
        words = ["".join(rng.choices(alphabet, k=rng.randrange(8)))
                 for _ in range(rng.randint(1, 7))]
        for digits in (False, True):
            yield words, digits, None


def probes(words, digits):
    def key(s):
        return re.sub("[0-9]", "0", s) if digits else s
    accepted = set(map(key, words))
    samples = set(words)
    for s in words:
        samples.update((s.swapcase(), "!" + s, s + "!", re.sub("[0-9]", "8", s),
                        re.sub("[0-9]", "٣", s)))
        samples.update(s + other for other in words)
        for i in range(len(s)):
            samples.update((s[:i], s[:i] + s[i+1:]))
            for c in "x7":
                samples.update((s[:i] + c + s[i:], s[:i] + c + s[i+1:]))
        samples.add(s + "7")
    return [(s, key(s) in accepted) for s in sorted(samples)]


def invoke(args, data=b"", code=0):
    result = subprocess.run([BIN, *args], input=data, capture_output=True, timeout=5)
    if (result.returncode != code or bool(result.stderr) != bool(code)
            or bool(result.stdout) == bool(code)):
        raise AssertionError((repr(args)[:150], result.returncode, result.stdout[:150],
                              result.stderr[:300]))
    return result.stdout.decode()


def pattern(args, data=b""):
    out = invoke(args, data)
    if not re.fullmatch(r"\^[^\r\n]*\$\n", out):
        raise AssertionError(repr(out[:200]))
    return out[:-1]


def compile_pattern(p):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return re.compile(p)


class CLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = []
        cls.failures = []
        for words, digits, expected in cases():
            flags = ["-d"] if digits else []
            try:
                if any("\0" in w for w in words):
                    p = pattern(flags, ("\n".join(words) + "\n").encode())
                else:
                    p = pattern([*flags, "--", *words])
                cls.batch.append((p, probes(words, digits), words, digits, expected))
            except (AssertionError, UnicodeError) as exc:
                cls.failures.append((words, digits, str(exc)))

    def test_generation(self):
        self.assertFalse(self.failures, self.failures[:3])

    def test_python(self):
        for p, samples, words, digits, expected in self.batch:
            with self.subTest(words=words, digits=digits):
                rx = compile_pattern(p)
                for s, ok in samples:
                    self.assertEqual(bool(rx.fullmatch(s)), ok, (p, s))
                    if "\n" not in s:
                        self.assertEqual(bool(rx.search(s)), ok, (p, s))

    def test_format(self):
        for p, _, words, digits, expected in self.batch:
            with self.subTest(words=words, digits=digits):
                if expected:
                    self.assertEqual(p, expected)
                self.assertNotRegex(p, r"[\x00-\x1f\x7f]")
                if len(words) == 1 and len(words[0]) == 1:
                    n = ord(words[0])
                    if n < 32 and n not in (9, 10, 13) or n == 127:
                        self.assertEqual(p.lower(), f"^\\x{n:02x}$")

    def test_input(self):
        for data, words in [(b"\n", [""]), (b"abc\n", ["abc"]), (b"abc", ["abc"]),
                            (b"a\n\nb\n", ["a", "", "b"]), (b"a\n\n", ["a", ""]),
                            (b"a\r\nb\r", ["a\r", "b\r"]), ("é\n😀".encode(), ["é", "😀"]),
                            (b"-\n--help\n", ["-", "--help"])]:
            with self.subTest(data=data):
                self.assertEqual(pattern([], data), pattern(["--", *words], b"\xff"))
        self.assertEqual(pattern(["-"], b"\xff"), pattern(["--", "-"]))
        self.assertEqual(pattern([""], b"ignored"), "^$")
        self.assertEqual(pattern(["a\nb"]), r"^a\nb$")

    def test_options(self):
        for flag in ("-d", "--digits"):
            for args in ([flag, "v1", "v2"], ["v1", flag, "v2"], ["v1", "v2", flag]):
                self.assertEqual(pattern(args), "^v[0-9]$")
            self.assertEqual(pattern([flag], b"v1\n"), "^v[0-9]$")
        for flag in ("-h", "--help", "-V", "--version"):
            for args in ([flag], ["abc", flag]):
                out = invoke(args)
                if flag in ("-V", "--version"):
                    self.assertTrue(out.startswith("blood-grex "), out)

    def test_errors(self):
        for args, data, code in [([], b"", 2), (["--"], b"", 2), (["-d"], b"", 2),
                                 (["-x"], b"abc", 2), (["a", "--bad"], b"", 2),
                                 (["-12"], b"", 2), ([], b"ok\n\xff", 1),
                                 ([], b"\xc0\x80", 1), ([], b"\xf0\x9f", 1),
                                 ([b"ab\xff"], b"", 1)]:
            with self.subTest(args=args, data=data):
                invoke(args, data, code)

    def test_order(self):
        for words in (["", "aa", "a", "中", "😀", "dog", "cat"], ["x12", "x34", "x1", "z"]):
            for flags in ([], ["-d"]):
                self.assertEqual(pattern(flags + words), pattern(flags + words[::-1] + words))

    def check_engine(self, command):
        data = json.dumps([[p, samples] for p, samples, *_ in self.batch]).encode()
        result = subprocess.run(command, input=data, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr[:600])

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_node(self):
        self.check_engine(["node", "-e", r"""
for (const [p, samples] of JSON.parse(require('fs').readFileSync(0,'utf8'))) {
  const rx = new RegExp(p, 'u');
  for (const [s, ok] of samples) if (rx.test(s) !== ok)
    throw Error(JSON.stringify([p,s,ok]));
}"""])

    @unittest.skipUnless(shutil.which("/usr/bin/perl"), "Perl unavailable")
    def test_perl(self):
        self.check_engine(["/usr/bin/perl", "-MJSON::PP", "-Mutf8", "-e", r"""
local $/;
for my $row (@{decode_json(<STDIN>)}) {
    my ($p, $samples) = @$row;
    my $rx = qr/(?:$p)\z/u;
    for my $pair (@$samples) {
        my ($s, $ok) = @$pair;
        die encode_json([$p,$s,$ok]) if !!($s =~ $rx) != !!$ok;
    }
}"""])

    @unittest.skipUnless(shutil.which("rg"), "ripgrep unavailable")
    def test_ripgrep(self):
        self.check_grep(["rg", "--no-config", "-a", "-U", "-o", "-r", "$1", "-e"], 80)

    @unittest.skipUnless(shutil.which("pcre2grep"), "pcre2grep unavailable")
    def test_pcre2(self):
        # With -M, a buffer smaller than the input can end inside a character, which is an error.
        self.check_grep(["pcre2grep", "--buffer-size=4M", "-u", "-M", "-a", "-o1", "-e"], 16)

    def check_grep(self, command, size):
        # Frame each candidate with an ID and a private-use delimiter. Replace
        # outer anchors with record boundaries for batched multiline matching.
        for start in range(0, len(self.batch), size):
            branches, records, want = [], [], []
            for i, (p, samples, *_) in enumerate(self.batch[start:start+size]):
                branches.append(f"{i}:(?:{p[1:-1]})")
                for s, ok in samples:
                    if ok:
                        want.append(str(len(records)))
                    records.append(f"{len(records)}:{i}:{s}\ue000\n")
            expr = "^([0-9]+):(?:" + "|".join(branches) + ")\ue000"
            result = subprocess.run([*command, expr], input="".join(records).encode(),
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr[:500])
            got = result.stdout.decode().splitlines()
            if got != want:
                bad = next(iter(set(got) ^ set(want)), "0")
                self.fail((start, records[int(bad)], bad in want))

    def test_shared_endings(self):
        rng = random.Random(366)
        sparse = [f"{i:04}.audit.log" for i in rng.sample(range(5000), 366)]
        for words, expected in [
                ([f"{i:04}-production-worker" for i in range(1000)], "^0[0-9]{3}-production-worker$"),
                ([f"task-{i:05}" for i in range(10000)], "^task-0[0-9]{4}$"),
                ([f"p{i}.html" for i in range(1, 1000)], r"^p[1-9][0-9]{0,2}\.html$"),
                (sparse, None)]:
            p = pattern([], "\n".join(words).encode())
            if expected:
                self.assertEqual(p, expected)
            else:
                self.assertEqual(p.count("audit"), 1)
            rx = compile_pattern(p)
            known = set(words)
            for s in {t for w in words for t in (w, w[1:], w[:-1], "9" + w[1:], w + "0")}:
                self.assertEqual(bool(rx.search(s)), s in known, s)

    def test_nesting_and_repeat_limits(self):
        # Ever longer endings must not nest beyond what engines accept.
        tail = "abcdefghij" * 40
        words = [chr(0x4e00 + i) + tail[-i:] for i in range(1, 400)]
        p = pattern([], "\n".join(words).encode())
        rx = compile_pattern(p)
        for s in words:
            self.assertTrue(rx.search(s))
            self.assertIsNone(rx.search(s[:-1] + "!"))
        depths = itertools.accumulate((c == "(") - (c == ")") for c in p)
        self.assertLessEqual(max(depths), 30)
        rx = compile_pattern(pattern([], "\n".join("a" * i for i in range(1, 3001)).encode()))
        self.assertEqual([bool(rx.search("a" * i)) for i in (0, 1, 2999, 3000, 3001)],
                         [False, True, True, True, False])

    def test_scale(self):
        words = [f"word{i:04}" for i in range(5000)]
        rx = compile_pattern(pattern([], "\n".join(words).encode()))
        self.assertTrue(all(rx.fullmatch(w) for w in words))
        for s in ("word", "word5000", "word00000", "xword0000"):
            self.assertIsNone(rx.search(s))
        word = "a" * 100000
        rx = compile_pattern(pattern([word]))
        self.assertTrue(rx.fullmatch(word))
        for s in (word[:-1], word + "a", "b" + word, word[:-1] + "b"):
            self.assertIsNone(rx.search(s))


if __name__ == "__main__":
    unittest.main()
