"""Theme v2.3 Statistics - information theory (info.*, 25 visible ops).

Declared in src/registry.rs (info.binary_entropy .. info.xor_checksum),
implemented in src/information.rs. The five aliases info.snr_db_to_linear,
info.snr_linear_to_db, info.parity_even, info.parity_odd and
info.savings_percent belong to signal.* / data.* and are not covered here.

References, never copied from the engine: the definitions evaluated with
fractions.Fraction for every rational quantity and mpmath (50 digits) for the
logarithms, so each expected double is the correctly rounded true value.

Conventions found in the implementation:
- every entropy-type quantity is in BITS (log base 2): shannon_entropy,
  cross_entropy, kl_divergence, js_divergence (so 0 <= JS <= 1),
  binary_entropy, surprisal, self_information; hartley_information,
  max_entropy and uniform_entropy are all log2(n) and accept non-integer
  n >= 1; perplexity is 2^h for any finite h (h < 0 allowed).
- 0 log 0 = 0: zero probabilities in p are skipped; a zero in q where p > 0
  is DOMAIN (infinite cross-entropy / KL), not +inf.
- distributions are NOT normalised: each entry must lie in [0, 1] and the sum
  must be within 1e-9 of 1 (absolute), otherwise DOMAIN; a distribution
  inside that slack is used as given. An empty distribution is LIMIT.
- compression_ratio = compressed / original (smaller is better); code_rate =
  k / n; efficiency and redundancy take an entropy and a maximum (efficiency
  in percent); symbols_for_bits = ceil(bits / log2(levels)).
- strings: hamming / levenshtein count Unicode scalar values (chars), jaccard
  and dice compare the SETS of distinct chars; two empty strings have
  similarity 1. levenshtein refuses len(a) * len(b) > 4e6 (LIMIT).
- checksum8 / xor_checksum take integers 0..255: a negative or fractional
  element is TYPE (not an unsigned integer), 256+ is DOMAIN.

Defects (KNOWN_DEFECTS at the end): binary_entropy and channel_capacity_bsc
lose relative accuracy for p near 0 and near 1/2 respectively, and
shannon_capacity for a small SNR, because log2(1 - p) and log2(1 + snr) are
taken directly instead of through ln_1p.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mpmath.mpf(q.numerator) / q.denominator


def log2(x):
    return mpmath.log(M(x), 2) if not isinstance(x, mpmath.mpf) else mpmath.log(x, 2)


def H(p):
    return float(-sum(M(v) * log2(v) for v in p if v > 0))


def cross(p, q):
    return float(-sum(M(a) * log2(b) for a, b in zip(p, q) if a > 0))


def kl(p, q):
    return float(sum(M(a) * (log2(a) - log2(b)) for a, b in zip(p, q) if a > 0))


def js(p, q):
    m = [(M(a) + M(b)) / 2 for a, b in zip(p, q)]
    d = lambda x: sum(M(a) * (log2(a) - mpmath.log(c, 2)) for a, c in zip(x, m) if a > 0)
    return float((d(p) + d(q)) / 2)


def hb(p):
    p = M(p)
    return 0 if p in (0, 1) else -p * mpmath.log(p, 2) - (1 - p) * mpmath.log(1 - p, 2)


def rel(x, r=4e-16):
    return max(r * abs(x), 1e-300)


CASES = []
ERRORS = []

# --------------------------------------------------------------------------
# distributions
# --------------------------------------------------------------------------

DISTS = [
    [0.5, 0.5],
    [0.25, 0.25, 0.25, 0.25],
    [1.0],
    [0.5, 0.25, 0.25],
    [0.0, 0.5, 0.5],                         # 0 log 0 = 0
    [0.1, 0.2, 0.3, 0.4],
    [0.999, 0.001],
    [1e-12, 1 - 1e-12],
    [0.5, 0.5000000001],                     # sum 1 + 1e-10: accepted as given, not normalised
]
for p in DISTS:
    CASES.append(("info.shannon_entropy", [p], H(p), rel(H(p), 1e-15) + 1e-17))
ERRORS += [
    ("info.shannon_entropy", [[0.5, 0.6]], "DOMAIN"),
    ("info.shannon_entropy", [[0.5, 0.4999999]], "DOMAIN"),       # 1e-7 short of 1
    ("info.shannon_entropy", [[1.2, -0.2]], "DOMAIN"),
    ("info.shannon_entropy", [[]], "LIMIT"),
    ("info.shannon_entropy", [["0.5", 0.5]], "TYPE"),
    ("info.shannon_entropy", [0.5], "TYPE"),
    ("info.shannon_entropy", [[0.5, 0.5], [0.5, 0.5]], "ARG"),
]

PAIRS = [
    ([0.5, 0.5], [0.5, 0.5]),
    ([1.0, 0.0], [0.5, 0.5]),
    ([0.5, 0.5], [0.25, 0.75]),
    ([0.1, 0.2, 0.7], [0.3, 0.3, 0.4]),
    ([0.0, 1.0], [0.9, 0.1]),
    ([0.25, 0.25, 0.5], [0.5, 0.25, 0.25]),
    ([0.999999, 0.000001], [0.000001, 0.999999]),
]
for p, q in PAIRS:
    CASES.append(("info.cross_entropy", [p, q], cross(p, q), rel(cross(p, q), 1e-15) + 1e-16))
    CASES.append(("info.kl_divergence", [p, q], kl(p, q), rel(kl(p, q), 1e-15) + 2e-16))
    CASES.append(("info.js_divergence", [p, q], js(p, q), rel(js(p, q), 1e-15) + 2e-16))
CASES += [
    ("info.js_divergence", [[1.0, 0.0], [0.0, 1.0]], 1.0, 1e-16),    # disjoint supports: the bit bound
    ("info.js_divergence", [[1.0, 0.0, 0.0], [0.0, 0.5, 0.5]], 1.0, 1e-16),
    ("info.kl_divergence", [[0.0, 1.0], [0.5, 0.5]], 1.0, 1e-16),
]
for op in ("info.cross_entropy", "info.kl_divergence"):
    ERRORS += [
        (op, [[0.5, 0.5], [1.0, 0.0]], "DOMAIN"),      # q = 0 where p > 0: infinite
        (op, [[0.5, 0.5], [0.5, 0.25, 0.25]], "SHAPE"),
        (op, [[0.5, 0.6], [0.5, 0.5]], "DOMAIN"),
        (op, [[0.5, 0.5], [0.6, 0.6]], "DOMAIN"),
        (op, [[0.5, 0.5]], "ARG"),
        (op, [[], []], "LIMIT"),
    ]
ERRORS += [
    ("info.js_divergence", [[0.5, 0.5], [1.0]], "SHAPE"),
    ("info.js_divergence", [[0.5, 0.5], [0.7, 0.7]], "DOMAIN"),
    ("info.js_divergence", [[0.5, 0.5], "x"], "TYPE"),
]

# --------------------------------------------------------------------------
# scalar measures
# --------------------------------------------------------------------------

for h in (3, 0, -1, 1.5, 10.25, -1074, 1023.5):
    want = float(mpmath.power(2, M(h)))
    CASES.append(("info.perplexity", [h], want, rel(want, 1e-15)))
ERRORS += [("info.perplexity", [1024], "NONFINITE"), ("info.perplexity", ["3"], "TYPE"), ("info.perplexity", [], "ARG")]

for op in ("info.surprisal", "info.self_information"):
    for p in (0.125, 0.5, 1.0, 0.3, 1e-300, 5e-324):
        want = float(-log2(p))
        CASES.append((op, [p], want, rel(want, 1e-15)))
    ERRORS += [(op, [0], "DOMAIN"), (op, [1.5], "DOMAIN"), (op, [-0.5], "DOMAIN"), (op, [0.5, 0.5], "ARG")]

for p in (0.5, 0.0, 1.0, 0.11, 0.25, 0.75, 0.01, 0.9):   # small p: KNOWN_DEFECTS
    want = float(hb(p))
    CASES.append(("info.binary_entropy", [p], want, rel(want, 1e-15)))
ERRORS += [("info.binary_entropy", [1.5], "DOMAIN"), ("info.binary_entropy", [-0.1], "DOMAIN"),
           ("info.binary_entropy", [True], "TYPE")]

for op in ("info.uniform_entropy", "info.max_entropy", "info.hartley_information"):
    for n in (1, 2, 8, 10, 2.5, 26, 1e300, 1023):
        want = float(log2(n))
        CASES.append((op, [n], want, rel(want, 1e-15)))
    ERRORS += [(op, [0.5], "DOMAIN"), (op, [0], "DOMAIN"), (op, [-4], "DOMAIN"), (op, ["8"], "TYPE")]

for h, m in ((1.5, 2), (0, 3), (2, 2), (0.9, 1.0), (1, 3)):
    want = float(1 - Fr(h) / Fr(m))
    CASES.append(("info.redundancy", [h, m], want, rel(want) + 1e-17))
ERRORS += [("info.redundancy", [2.5, 2], "DOMAIN"), ("info.redundancy", [-0.1, 2], "DOMAIN"),
           ("info.redundancy", [0, 0], "DOMAIN"), ("info.redundancy", [1], "ARG")]

for h, L in ((1.5, 2), (0, 1), (2, 2), (2.3, 2.5), (1, 3)):
    want = float(Fr(h) / Fr(L) * 100)
    CASES.append(("info.efficiency", [h, L], want, rel(want, 1e-15) + 1e-15))
ERRORS += [("info.efficiency", [3, 2], "DOMAIN"), ("info.efficiency", [1, 0], "DOMAIN"),
           ("info.efficiency", [-1, 2], "DOMAIN")]

for o, c in ((100, 25), (10, 0), (3, 7), (1e9, 1), (0.5, 0.25)):
    want = float(Fr(c) / Fr(o))
    CASES.append(("info.compression_ratio", [o, c], want, rel(want)))
ERRORS += [("info.compression_ratio", [0, 5], "DOMAIN"), ("info.compression_ratio", [10, -1], "DOMAIN"),
           ("info.compression_ratio", [-10, 1], "DOMAIN")]

for k, n in ((4, 7), (223, 255), (0, 5), (5, 5), (0.5, 1.5)):
    want = float(Fr(k) / Fr(n))
    CASES.append(("info.code_rate", [k, n], want, rel(want)))
ERRORS += [("info.code_rate", [8, 7], "DOMAIN"), ("info.code_rate", [1, 0], "DOMAIN"), ("info.code_rate", [-1, 7], "DOMAIN")]

for b, p in ((1000, 0.11), (1, 0.5), (1, 0.0), (1, 1.0), (2e6, 0.01), (1, 0.75), (0, 0.3)):
    want = float(M(b) * (1 - hb(p)))
    CASES.append(("info.channel_capacity_bsc", [b, p], want, rel(want, 2e-15) + 1e-300))
ERRORS += [("info.channel_capacity_bsc", [-1, 0.1], "DOMAIN"), ("info.channel_capacity_bsc", [1, 1.1], "DOMAIN")]

for B, snr in ((3000, 1000), (1e6, 0), (1, 1), (20e6, 31.6227766), (5000, 0.25), (1, 1e300)):
    want = float(M(B) * mpmath.log(1 + M(snr), 2))
    CASES.append(("info.shannon_capacity", [B, snr], want, rel(want, 1e-15) + 1e-300))
ERRORS += [("info.shannon_capacity", [-1, 10], "DOMAIN"), ("info.shannon_capacity", [1, -0.5], "DOMAIN"),
           ("info.shannon_capacity", [1, 1e308, 1], "ARG")]

for B, L in ((3000, 2), (3000, 4), (1e6, 10), (0, 8), (4000, 2.5)):
    want = float(2 * M(B) * log2(L))
    CASES.append(("info.nyquist_bitrate", [B, L], want, rel(want, 1e-15)))
ERRORS += [("info.nyquist_bitrate", [3000, 1], "DOMAIN"), ("info.nyquist_bitrate", [-1, 2], "DOMAIN")]


def sym_ref(bits, levels):
    q = M(bits) / log2(levels)
    return float(mpmath.ceil(q))


for bits, levels in ((3, 8), (10, 4), (100, 10), (0, 2), (7, 2), (1000, 1024), (6, 8), (1, 3), (8.5, 2)):
    CASES.append(("info.symbols_for_bits", [bits, levels], sym_ref(bits, levels), 0.0))
ERRORS += [("info.symbols_for_bits", [8, 1], "DOMAIN"), ("info.symbols_for_bits", [-1, 2], "DOMAIN"),
           ("info.symbols_for_bits", [8], "ARG")]

# --------------------------------------------------------------------------
# strings
# --------------------------------------------------------------------------


def lev(a, b):
    a, b = list(a), list(b)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


STRS = [("kitten", "sitting"), ("", "abc"), ("flaw", "lawn"), ("日本語", "日本"), ("abc", "abc"), ("", ""),
        ("intention", "execution"), ("héllo", "hallo"), ("😀a", "a😀")]
for a, b in STRS:
    CASES.append(("info.levenshtein", [a, b], lev(a, b), 0))
    sa, sb = set(a), set(b)
    jac = 1.0 if not (sa | sb) else float(Fr(len(sa & sb), len(sa | sb)))
    dice = 1.0 if not (sa or sb) else float(Fr(2 * len(sa & sb), len(sa) + len(sb)))
    CASES.append(("info.jaccard_chars", [a, b], jac, 0.0))
    CASES.append(("info.dice_chars", [a, b], dice, 0.0))
    if len(a) == len(b):
        CASES.append(("info.hamming_string", [a, b], sum(x != y for x, y in zip(a, b)), 0))
CASES += [
    ("info.hamming_string", ["karolin", "kathrin"], 3, 0),
    ("info.hamming_string", ["1011101", "1001001"], 2, 0),
    ("info.jaccard_chars", ["aab", "abb"], 1.0, 0.0),          # sets, not multisets
    ("info.dice_chars", ["night", "nacht"], 0.6, 0.0),
    ("info.jaccard_chars", ["abc", ""], 0.0, 0.0),
]
ERRORS += [
    ("info.hamming_string", ["abc", "ab"], "SHAPE"),
    ("info.hamming_string", ["日本", "日"], "SHAPE"),
    ("info.hamming_string", [123, "abc"], "TYPE"),
    ("info.levenshtein", ["a" * 2001, "b" * 2001], "LIMIT"),   # 2001^2 > 4e6
    ("info.levenshtein", ["a", None], "TYPE"),
    ("info.jaccard_chars", ["a"], "ARG"),
    ("info.dice_chars", [["a"], "b"], "TYPE"),
]
CASES.append(("info.levenshtein", ["a" * 2000, "b" * 2000], 2000, 0))   # exactly at the 4e6 cap

# --------------------------------------------------------------------------
# checksums
# --------------------------------------------------------------------------

for bs in ([1, 2, 3], [255, 1], [200, 100, 50], [], [0], list(range(256)), [0xAA, 0x55, 0xFF]):
    CASES.append(("info.checksum8", [bs], sum(bs) % 256, 0))
    x = 0
    for v in bs:
        x ^= v
    CASES.append(("info.xor_checksum", [bs], x, 0))
for op in ("info.checksum8", "info.xor_checksum"):
    ERRORS += [(op, [[256]], "DOMAIN"), (op, [[-1]], "TYPE"), (op, [[1.5]], "TYPE"), (op, [[1, "2"]], "TYPE"),
               (op, [5], "TYPE"), (op, [[1], [2]], "ARG")]

# --------------------------------------------------------------------------
# properties
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _dist(rng, n, zeros=False):
    w = [rng.random() ** 2 for _ in range(n)]
    if zeros:
        w[rng.randrange(n)] = 0.0
    s = sum(w)
    return [v / s for v in w]


def prop_divergence_laws(run):
    """Random distributions: H(p, q) = H(p) + KL(p || q); KL >= 0 and KL(p || p) = 0;
    JS symmetric, 0 <= JS <= 1; every value matches the 50-digit definition."""
    rng, out = random.Random(2310), []
    for _ in range(30):
        n = rng.randint(1, 12)
        p, q = _dist(rng, n, zeros=n > 2 and rng.random() < 0.3), _dist(rng, n)
        h, ce = _ok(run, "info.shannon_entropy", [p]), _ok(run, "info.cross_entropy", [p, q])
        k, kpp = _ok(run, "info.kl_divergence", [p, q]), _ok(run, "info.kl_divergence", [p, p])
        j1, j2 = _ok(run, "info.js_divergence", [p, q]), _ok(run, "info.js_divergence", [q, p])
        if None in (h, ce, k, kpp, j1, j2):
            out.append(f"error on {p} {q}")
            continue
        if abs(ce - (h + k)) > 1e-13 * max(1, ce) or k < -1e-15 or kpp != 0 or abs(j1 - j2) > 1e-15 or not -1e-16 <= j1 <= 1 + 1e-15:
            out.append(f"law broken for {p} {q}: H={h} CE={ce} KL={k} KLpp={kpp} JS={j1},{j2}")
        for op, ref in (("info.shannon_entropy", H(p)), ("info.cross_entropy", cross(p, q)),
                        ("info.kl_divergence", kl(p, q)), ("info.js_divergence", js(p, q))):
            got = _ok(run, op, [p] if op == "info.shannon_entropy" else [p, q])
            if abs(got - ref) > 1e-14 * max(1, abs(ref)):
                out.append(f"{op} {p} {q}: {got} vs {ref}")
    return out


def prop_scalar_consistency(run):
    """perplexity(H(uniform n)) = n; binary_entropy(p) = H([p, 1-p]); bsc capacity = b (1 - H(p));
    surprisal = self_information; redundancy + efficiency/100 = 1 for the same pair."""
    rng, out = random.Random(2311), []
    for n in (1, 2, 3, 7, 64, 1000):
        h = _ok(run, "info.shannon_entropy", [[1 / n] * n])
        px = _ok(run, "info.perplexity", [h])
        if abs(px - n) > 1e-12 * n:
            out.append(f"perplexity(H(uniform {n})) = {px}")
        u = _ok(run, "info.uniform_entropy", [n])
        if abs(u - h) > 1e-13 * max(1, h):
            out.append(f"uniform_entropy({n}) = {u}, H = {h}")
    for _ in range(25):
        p = rng.random()
        b = _ok(run, "info.binary_entropy", [p])
        h2 = _ok(run, "info.shannon_entropy", [[p, 1 - p]])
        cap = _ok(run, "info.channel_capacity_bsc", [100.0, p])
        if abs(b - h2) > 1e-15 or abs(cap - 100 * (1 - b)) > 1e-12:
            out.append(f"binary entropy / bsc mismatch at p={p}: {b} {h2} {cap}")
        if _ok(run, "info.surprisal", [p or 0.5]) != _ok(run, "info.self_information", [p or 0.5]):
            out.append(f"surprisal != self_information at {p}")
        m = rng.uniform(0.1, 10)
        h = rng.uniform(0, m)
        r, e = _ok(run, "info.redundancy", [h, m]), _ok(run, "info.efficiency", [h, m])
        if abs(r + e / 100 - 1) > 1e-15:
            out.append(f"redundancy + efficiency != 1 at {h}, {m}")
    return out


def prop_string_metrics(run):
    """Random strings over a 4-letter alphabet: levenshtein matches a reference DP, is symmetric, obeys the
    triangle inequality, lies between |len a - len b| and max(len); <= hamming on equal lengths;
    dice = 2 J / (1 + J)."""
    rng, out = random.Random(2312), []
    alpha = "abcé"
    words = ["".join(rng.choice(alpha) for _ in range(rng.randint(0, 9))) for _ in range(14)]
    for a, b, c in zip(words, words[1:], words[2:]):
        dab, dba = _ok(run, "info.levenshtein", [a, b]), _ok(run, "info.levenshtein", [b, a])
        dbc, dac = _ok(run, "info.levenshtein", [b, c]), _ok(run, "info.levenshtein", [a, c])
        if dab != lev(a, b) or dab != dba or dac > dab + dbc or not abs(len(a) - len(b)) <= dab <= max(len(a), len(b)):
            out.append(f"levenshtein laws fail on {a!r} {b!r} {c!r}: {dab} {dba} {dbc} {dac}")
        j, d = _ok(run, "info.jaccard_chars", [a, b]), _ok(run, "info.dice_chars", [a, b])
        if abs(d - 2 * j / (1 + j)) > 1e-15:
            out.append(f"dice {d} != 2J/(1+J) for J={j} ({a!r}, {b!r})")
        if len(a) == len(b) and dab > _ok(run, "info.hamming_string", [a, b]):
            out.append(f"levenshtein > hamming for {a!r} {b!r}")
    return out


def prop_checksums(run):
    """Random byte arrays: checksum8 = sum mod 256, xor_checksum = fold xor; appending the two's
    complement of checksum8 makes it 0, appending the xor makes xor_checksum 0."""
    rng, out = random.Random(2313), []
    for _ in range(20):
        bs = [rng.randrange(256) for _ in range(rng.randint(0, 50))]
        s, x = _ok(run, "info.checksum8", [bs]), _ok(run, "info.xor_checksum", [bs])
        xr = 0
        for v in bs:
            xr ^= v
        if s != sum(bs) % 256 or x != xr:
            out.append(f"{bs}: {s} {x}")
        if _ok(run, "info.checksum8", [bs + [(-s) % 256]]) != 0 or _ok(run, "info.xor_checksum", [bs + [x]]) != 0:
            out.append(f"self-cancelling append failed for {bs}")
    return out


PROPERTIES = [prop_divergence_laws, prop_scalar_consistency, prop_string_metrics, prop_checksums]

# --------------------------------------------------------------------------
# confirmed defects (not in CASES)
# --------------------------------------------------------------------------

# Found by this file, fixed in v2.3 (src/fixes_stats_v2.rs, src/dist_v2.rs, src/special_functions.rs)
# and now checked by verify/themes/stats_fixes.py. Kept as the record.
FIXED_IN_V2_3 = [
    ("info.binary_entropy", [1e-20], ("ok", 6.643856189774724e-19), float(hb(1e-20)),
     "information.rs bin_entropy: -(1-p).log2() with 1 - 1e-20 == 1.0 in double drops the (1-p) log2(1-p) "
     "~ p/ln 2 term entirely (2.1% relative error); 3.4e-9 relative at p = 1e-10, 3.6e-12 at p = 1e-5. "
     "Fix: -(1-p) * ln_1p(-p) / ln 2."),
    ("info.channel_capacity_bsc", [1, 0.500000001], ("ok", 0.0), float(1 - hb(0.500000001)),
     "information.rs: b * (1 - bin_entropy(p)) cancels to 0 near p = 1/2 (true 2.885e-18). "
     "Fix: 1 - H(p) = p log2(2p) + (1-p) log2(2(1-p)) with d = p - 1/2 exact and ln_1p(+-2d)."),
    ("info.shannon_capacity", [1, 1e-10], ("ok", 1.4426951601859516e-10), float(mpmath.log(1 + M(1e-10), 2)),
     "information.rs: b * (1.0 + snr).log2() rounds 1 + snr first; for snr = 1e-10 the relative error is "
     "~8e-8 (snr = 1e-20 gives 0 instead of 1.44e-20). Fix: b * ln_1p(snr) / ln 2."),
]
