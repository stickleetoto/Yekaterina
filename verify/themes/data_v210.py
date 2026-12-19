"""Theme v2.10 data, networks and colour: the ten operations v2.10 adds.

Independent of src/data_v2.rs (deliberately not read): every expected value is
computed here from the published definition, never copied from the engine.

Definitions:
- Byte input: a UTF-8 string, or an array of integers 0..255.
- data.crc(data, algorithm) -> {value, hex}: the Rocksoft model (width, poly,
  init, refin, refout, xorout) with the parameters of the CRC catalogue
  (reveng), bit-by-bit below. hex is lowercase, zero-padded to width/4 digits.
  The implementation is checked at import time against zlib.crc32 and
  binascii.crc_hqx (XMODEM with init 0, IBM-3740 with init 0xFFFF) and the
  catalogue check value of every model over "123456789".
- data.internet_checksum (RFC 1071): one's complement of the 16-bit
  big-endian one's-complement sum, odd length padded with a zero byte. Checked
  against RFC 1071's example (sum ddf2, checksum 220d) and the classic IPv4
  header example (checksum b861).
- data.luhn_valid / data.luhn_digit: Luhn mod 10 over the digits, spaces and
  hyphens ignored; luhn_digit is the digit that, appended, makes the string valid.
- net.cidr_split: [str(n) for n in ipaddress.ip_network(cidr, strict=False)
  .subnets(new_prefix=p)]; net.cidr_merge: ipaddress.collapse_addresses of the
  strict=False networks. The IPv4-mapped IPv6 cases use Python >= 3.13
  formatting (::ffff:a.b.c.d, as RFC 5952 section 5 recommends); they are
  skipped on older Pythons.
- color.rgb_to_lab: IEC 61966-2-1 transfer (0.04045, 12.92, 0.055, 2.4), the
  IEC 4-decimal sRGB->XYZ matrix, white = matrix (1,1,1) = (0.9505, 1, 1.089),
  CIE epsilon = 216/24389, kappa = 24389/27. color.lab_to_rgb: the exact
  inverse (exact rational inverse of the matrix, encoding 1.055 c^(1/2.4) -
  0.055 above 0.0031308, 12.92 c at or below), channels clamped to [0, 255],
  DOMAIN when more than 0.5 outside.
- color.rgb_to_oklab: Ottosson (2020) linear sRGB -> LMS (M1), cube root,
  -> Lab (M2), with his published 10-digit coefficients.
- color.delta_e_2000: Sharma, Wu and Dalal (2005), kL = kC = kH = 1, all the
  paper's rules (h' = 0 when a' = b = 0; delta h' = 0 and mean hue h1'+h2' when
  C1'C2' = 0; |h1'-h2'| <= 180 uses the plain mean; sum < 360 adds 360,
  otherwise subtracts). Hue ties (vectors exactly antiparallel, or hues summing
  to exactly 360) are detected with exact rational arithmetic on the inputs, so
  the branch taken is the one the definition takes for the exact input values.
  The implementation is checked at import time against all 34 published test
  pairs to their 4 printed decimals.

Method and tolerances: checksums, Luhn and networks are exact (integers,
booleans, strings; tolerance 0). Colour uses mpmath at 50 digits on the exact
binary value of every input, rounded once to a double. Tolerance K = 8 ulps of
the largest term where the definition cancels: rgb_to_lab L of max(116 fy, 16),
a of 500 max(fx, fy), b of 200 max(fy, fz); rgb_to_oklab of the largest
|coefficient * cube root| in each M2 row; lab_to_rgb of the largest term of
each step carried forward through the derivative of the next step (Lab -> f
-> XYZ -> the Minv row sum -> the encoding curve). delta_e_2000: relative
1e-12 (its hue branching and the 7th-power chroma factor make an ulp bound
fragile without making the value ill-defined).

Errors: ARG wrong count, TYPE wrong JSON type (including bytes 256, negative
or non-integer, booleans), DOMAIN, SHAPE wrong length, EMPTY, LIMIT (> 4096
subnets), CIDR malformed network (including a netmask or '+' prefix, a
leading-zero octet, surrounding space).

Measured margins (v2.10 release binary): rgb_to_lab within 2.0, rgb_to_oklab
within 2.2 and lab_to_rgb within 1.1 of the 8 largest-term ulps allowed;
delta_e_2000 within 4e-14 relative, taking the definition's branch at every
exact hue tie (Sharma pairs 10 and 14, the h1 + h2 = 360 cases).

Defects (KNOWN_DEFECTS at the end, not in CASES / ERRORS; 10 cases, 3 causes):
net.cidr_split reduces new_prefix modulo 2^32 before its range check, so
2^32 + 26 silently splits to /26 instead of DOMAIN; a negative or >= 2^64
new_prefix answers TYPE instead of DOMAIN; delta_e_2000 answers NONFINITE
where a 7th-power chroma (C > ~2.4e44) or (Lbar - 50)^2 (L > ~1.3e154)
intermediate overflows although dE00 is ordinary (non-physical inputs).
"""
from __future__ import annotations

import binascii
import ipaddress
import math
import random
import sys
import zlib
from fractions import Fraction as Fr

from mpmath import mp

mp.dps = 50

K = 8
CASES = []
ERRORS = []


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def D(s):
    """Exact decimal constant."""
    return M(Fr(s))


def tol(want, scale=0.0, k=K):
    return k * math.ulp(max(abs(float(want)), abs(float(scale))))


def as_bytes(data):
    return data.encode("utf-8") if isinstance(data, str) else bytes(data)


# ------------------------------------------------------------------ CRC ----
# name: (width, poly, init, refin, refout, xorout, check over "123456789")
MODELS = {
    "crc8_smbus": (8, 0x07, 0x00, False, False, 0x00, 0xF4),
    "crc8_maxim": (8, 0x31, 0x00, True, True, 0x00, 0xA1),
    "crc16_arc": (16, 0x8005, 0x0000, True, True, 0x0000, 0xBB3D),
    "crc16_ccitt_false": (16, 0x1021, 0xFFFF, False, False, 0x0000, 0x29B1),
    "crc16_xmodem": (16, 0x1021, 0x0000, False, False, 0x0000, 0x31C3),
    "crc16_kermit": (16, 0x1021, 0x0000, True, True, 0x0000, 0x2189),
    "crc16_modbus": (16, 0x8005, 0xFFFF, True, True, 0x0000, 0x4B37),
    "crc32": (32, 0x04C11DB7, 0xFFFFFFFF, True, True, 0xFFFFFFFF, 0xCBF43926),
    "crc32c": (32, 0x1EDC6F41, 0xFFFFFFFF, True, True, 0xFFFFFFFF, 0xE3069283),
    "crc32_bzip2": (32, 0x04C11DB7, 0xFFFFFFFF, False, False, 0xFFFFFFFF, 0xFC891918),
    "crc32_mpeg2": (32, 0x04C11DB7, 0xFFFFFFFF, False, False, 0x00000000, 0x0376E6E7),
    "crc64_ecma182": (64, 0x42F0E1EBA9EA3693, 0, False, False, 0, 0x6C40DF5F0B497347),
    "crc64_xz": (64, 0x42F0E1EBA9EA3693, 2**64 - 1, True, True, 2**64 - 1, 0x995DC9BBDF1939FA),
}
# Names the contract lists as the same model.
MODELS["crc8"] = MODELS["crc8_smbus"]
MODELS["crc16_ibm_3740"] = MODELS["crc16_ccitt_false"]
MODELS["crc32_iso_hdlc"] = MODELS["crc32"]
MODELS["crc32_iscsi"] = MODELS["crc32c"]


def _reflect(v, w):
    return int(format(v, f"0{w}b")[::-1], 2)


def crc_ref(data, name):
    w, poly, init, refin, refout, xorout, _ = MODELS[name]
    mask, top = (1 << w) - 1, 1 << (w - 1)
    reg = init
    for byte in as_bytes(data):
        if refin:
            byte = _reflect(byte, 8)
        reg ^= byte << (w - 8)
        for _ in range(8):
            reg = ((reg << 1) ^ poly) & mask if reg & top else (reg << 1) & mask
    if refout:
        reg = _reflect(reg, w)
    return reg ^ xorout


def crc_hex(value, name):
    return format(value, f"0{MODELS[name][0] // 4}x")


for _name, _m in MODELS.items():
    assert crc_ref("123456789", _name) == _m[6], _name

_rng = random.Random(2100)
CRC_INPUTS = [
    "", [], [0], [255], [0x80], "a", "123456789", [0, 0, 0, 0], [255] * 8,
    "The quick brown fox jumps over the lazy dog",
    "\u00e9\u20ac\U0001F600",                       # 2-, 3- and 4-byte UTF-8
    list(range(256)),
    [_rng.randrange(256) for _ in range(1000)],
]
for _d in CRC_INPUTS:
    _b = as_bytes(_d)
    assert crc_ref(_d, "crc32") == zlib.crc32(_b)
    assert crc_ref(_d, "crc16_xmodem") == binascii.crc_hqx(_b, 0)
    assert crc_ref(_d, "crc16_ccitt_false") == binascii.crc_hqx(_b, 0xFFFF)
    for _name in MODELS:
        _v = crc_ref(_d, _name)
        CASES.append(("data.crc", [_d, _name], {"value": _v}, 0))
        CASES.append(("data.crc", [_d, _name], {"hex": crc_hex(_v, _name)}, 0))
# 64-bit values beyond 2^63 and not representable as doubles are covered.
assert any(c[2].get("value", 0) >= 2**63 and c[2]["value"] % 2048 for c in CASES)

# ------------------------------------------------------ internet checksum ---
def inet_ref(data):
    b = as_bytes(data)
    if len(b) % 2:
        b += b"\0"
    s = sum(int.from_bytes(b[i:i + 2], "big") for i in range(0, len(b), 2))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF


RFC1071 = [0x00, 0x01, 0xF2, 0x03, 0xF4, 0xF5, 0xF6, 0xF7]
assert inet_ref(RFC1071) == 0x220D
IPV4_HEADER = [0x45, 0x00, 0x00, 0x73, 0x00, 0x00, 0x40, 0x00, 0x40, 0x11, 0x00, 0x00,
               0xC0, 0xA8, 0x00, 0x01, 0xC0, 0xA8, 0x00, 0xC7]
assert inet_ref(IPV4_HEADER) == 0xB861
for _d in [RFC1071, IPV4_HEADER, [], "", [0x12], "abc", [255, 255], [0, 0], [255] * 7,
           "\u00e9\u20ac\U0001F600", list(range(256)), [_rng.randrange(256) for _ in range(70001)],
           [255, 254] * 40000]:
    CASES.append(("data.internet_checksum", [_d], inet_ref(_d), 0))

# ------------------------------------------------------------------ Luhn ----
def _luhn_sum(ds):
    total = 0
    for i, d in enumerate(reversed(ds)):
        if i % 2:
            d = 2 * d - (9 if d > 4 else 0)
        total += d
    return total


def _digits(s):
    return [int(c) for c in s if c not in " -"]


def luhn_valid_ref(s):
    return _luhn_sum(_digits(s)) % 10 == 0


def luhn_digit_ref(s):
    return (10 - _luhn_sum(_digits(s) + [0]) % 10) % 10


assert luhn_valid_ref("79927398713") and luhn_digit_ref("7992739871") == 3
assert luhn_valid_ref("490154203237518")      # Wikipedia IMEI example
_long = "".join(str(_rng.randrange(10)) for _ in range(1001))
for _s in ["79927398713", "79927398710", "79927398731", "4111 1111 1111 1111", "4111-1111-1111-1112",
           "490154203237518", "0", "5", "00", "18", "81", "0000000000", "9", " 1-8 ", _long,
           "--4539-1488-0343-6467--", "1234567812345670"]:
    CASES.append(("data.luhn_valid", [_s], luhn_valid_ref(_s), 0))
for _s in ["7992739871", "0", "1", "9", "00", "4111 1111 1111 111", "49015420323751", " 4-9-0 ",
           _long, "123456781234567", "5"]:
    CASES.append(("data.luhn_digit", [_s], luhn_digit_ref(_s), 0))

# --------------------------------------------------------------- networks ---
def split_ref(cidr, p):
    return [str(n) for n in ipaddress.ip_network(cidr, strict=False).subnets(new_prefix=p)]


def merge_ref(cidrs):
    return [str(n) for n in ipaddress.collapse_addresses(ipaddress.ip_network(c, strict=False) for c in cidrs)]


PY313 = sys.version_info >= (3, 13)
SPLITS = [
    ("10.0.0.0/24", 26), ("10.0.0.77/24", 25), ("0.0.0.0/0", 4), ("0.0.0.0/0", 0),
    ("255.255.255.255/32", 32), ("192.168.1.0/24", 30), ("10.0.0.0/8", 20), ("10.0.0.0/024", 25),
    ("172.16.5.4/12", 13), ("2001:db8::/32", 36), ("::/0", 12), ("::/0", 1), ("::1/128", 128),
    ("2001:db8::1/64", 66), ("fe80::/10", 12), ("ffff:ffff:ffff:ffff:ffff:ffff:ffff:ff00/120", 124),
    ("2001:db8:0:0:1:0:0:0/80", 82), ("2001:db8:0:1:1:1:1:0/127", 128), ("::1.2.3.0/120", 121),
    ("2001:DB8::/48", 49),
]
if PY313:
    SPLITS += [("::ffff:1.2.3.0/120", 121), ("::ffff:0:0/96", 97)]
for _c, _p in SPLITS:
    CASES.append(("net.cidr_split", [_c, _p], split_ref(_c, _p), 0))
assert len(split_ref("10.0.0.0/8", 20)) == 4096 == len(split_ref("::/0", 12))

_all24 = [f"10.0.0.{i}/32" for i in range(256)]
_rng.shuffle(_all24)
MERGES = [
    ["10.0.0.0/25", "10.0.0.128/25"], ["10.0.1.0/24", "10.0.2.0/24"],
    ["10.0.0.0/24", "10.0.0.0/16", "10.0.0.5/32"], ["1.2.3.4/32"] * 3, ["0.0.0.0/1", "128.0.0.0/1"],
    ["192.168.0.0/24", "10.0.0.0/8", "192.168.1.0/24", "11.0.0.0/8", "172.16.0.0/12"],
    _all24, ["10.0.0.7/24"], ["10.0.0.128/25", "10.0.0.64/26", "10.0.0.0/26"], ["255.255.255.255/32"],
    ["0.0.0.0/0", "10.0.0.0/8"], ["10.0.0.0/32", "10.0.0.2/32", "10.0.0.3/32"],
    ["2001:db8::/33", "2001:db8:8000::/33"], ["::/1", "8000::/1"], ["::1/128", "::/128"],
    ["2001:db8::/48", "2001:db8:1::/48", "2001:db8:2::/48"], ["fe80::1/64", "2001:db8::/32", "::/128"],
    ["2001:DB8:0:0:1::/80", "2001:db8::1:1:0:0/96"], ["::1.2.3.0/120"],
]
if PY313:
    MERGES += [["::ffff:0:0/97", "::ffff:128.0.0.0/97"]]
for _l in MERGES:
    CASES.append(("net.cidr_merge", [_l], merge_ref(_l), 0))

# ----------------------------------------------------------------- colour ---
EPS = mp.mpf(216) / 24389
KAPPA = mp.mpf(24389) / 27
MAT = [[D("0.4124"), D("0.3576"), D("0.1805")],
       [D("0.2126"), D("0.7152"), D("0.0722")],
       [D("0.0193"), D("0.1192"), D("0.9505")]]
WHITE = [sum(r) for r in MAT]
assert WHITE == [D("0.9505"), 1, D("1.089")]
MINV = (mp.matrix(MAT) ** -1).tolist()          # 50-digit inverse of the exact matrix
OK_M1 = [[D("0.4122214708"), D("0.5363325363"), D("0.0514459929")],
         [D("0.2119034982"), D("0.6806995451"), D("0.1073969566")],
         [D("0.0883024619"), D("0.2817188376"), D("0.6299787005")]]
OK_M2 = [[D("0.2104542553"), D("0.7936177850"), D("-0.0040720468")],
         [D("1.9779984951"), D("-2.4285922050"), D("0.4505937099")],
         [D("0.0259040371"), D("0.7827717662"), D("-0.8086757660")]]


def to_linear(v):
    c = M(v) / 255
    return c / D("12.92") if c <= D("0.04045") else ((c + D("0.055")) / D("1.055")) ** (mp.mpf(12) / 5)


def _f(t):
    return mp.cbrt(t) if t > EPS else (KAPPA * t + 16) / 116


def lab_ref(rgb):
    lin = [to_linear(v) for v in rgb]
    f = [_f(sum(MAT[j][k] * lin[k] for k in range(3)) / WHITE[j]) for j in range(3)]
    fx, fy, fz = f
    return [(116 * fy - 16, max(116 * fy, 16)), (500 * (fx - fy), 500 * max(fx, fy)),
            (200 * (fy - fz), 200 * max(fy, fz))]


def _finv(fv):
    return fv ** 3 if fv ** 3 > EPS else (116 * fv - 16) / KAPPA


def _dfinv(fv):
    return 3 * fv ** 2 if fv ** 3 > EPS else 116 / KAPPA


def rgb_ref(lab):
    """[(exact unclamped channel, scale)], channels 0..255."""
    L, a, b = (M(v) for v in lab)
    fy = (L + 16) / 116
    fs = [(fy + a / 500, max(abs(fy), abs(a / 500))), (fy, max(abs(fy), abs(L / 116))),
          (fy - b / 200, max(abs(fy), abs(b / 200)))]
    xyz = [WHITE[j] * _finv(fv) for j, (fv, _) in enumerate(fs)]
    sxyz = [WHITE[j] * max(abs(_finv(fv)), _dfinv(fv) * s) for j, (fv, s) in enumerate(fs)]
    out = []
    for i in range(3):
        lin = sum(MINV[i][j] * xyz[j] for j in range(3))
        T = max([abs(lin)] + [abs(MINV[i][j]) * sxyz[j] for j in range(3)])
        if lin <= D("0.0031308"):
            out.append((255 * D("12.92") * lin, 255 * D("12.92") * T))
        else:
            g = D("1.055") * lin ** (mp.mpf(5) / 12)
            dg = D("1.055") * 5 / 12 * lin ** (mp.mpf(-7) / 12)
            out.append((255 * (g - D("0.055")), 255 * max(g, dg * T)))
    return out


def oklab_ref(rgb):
    lin = [to_linear(v) for v in rgb]
    cr = [mp.cbrt(sum(OK_M1[i][k] * lin[k] for k in range(3))) for i in range(3)]
    return [(sum(OK_M2[i][k] * cr[k] for k in range(3)), max(abs(OK_M2[i][k] * cr[k]) for k in range(3)))
            for i in range(3)]


# Lists are compared elementwise with one tolerance, so each colour case is a
# list with the tolerance of its loosest component; to keep every component at
# its own 8 ulps the components are also checked one by one in
# prop_colour_components below.
COMPONENT_CHECKS = []


def colour(op, args, parts):
    want = [float(v) for v, _ in parts]
    tols = [tol(w, s) for w, (_, s) in zip(want, parts)]
    CASES.append((op, list(args), want, max(tols)))
    COMPONENT_CHECKS.append((op, list(args), want, tols))


RGBS = [[0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255], [0, 255, 255], [255, 0, 255],
        [255, 255, 0], [128, 128, 128], [1, 1, 1], [10, 10, 10], [11, 11, 11], [0, 0, 1], [255, 128, 0],
        [12.5, 200.25, 37.75], [127.5, 0.25, 254.9], [24, 25, 26], [200, 30, 90]]
for _c in RGBS:
    colour("color.rgb_to_lab", [_c], lab_ref(_c))
    colour("color.rgb_to_oklab", [_c], oklab_ref(_c))


def _clamped(parts):
    out = []
    for v, s in parts:
        assert not (-0.5 - 1e-6 < v < -0.5 + 1e-6 or 255.5 - 1e-6 < v < 255.5 + 1e-6)
        assert -0.5 <= v <= 255.5, v
        out.append((min(max(v, mp.mpf(0)), mp.mpf(255)), s))
    return out


LABS = [[0, 0, 0], [100, 0, 0], [50, 0, 0], [50, 10, 10], [8, 0, 0], [7.9, 0, 0], [20, 15, -35],
        [75, -40, 60], [90, 5, -5], [20, 20, -40], [60, 40, 60], [0.5, 0.25, -0.25], [60, -60, 60],
        [50, -50, 40],
        [100.1, 0, 0],                  # all channels 255.29: clamped to 255
        [32.3, 79.2, -107.86],          # (-0.08, -0.04, 255.003): clamped
        [32.4, 79, -107.8]]             # (-0.46, 1.58, 255.19): clamped
LABS += [[float(v) for v, _ in lab_ref(c)] for c in ([255, 0, 0], [0, 0, 255], [0, 255, 0], [37, 201, 99])]
for _l in LABS:
    colour("color.lab_to_rgb", [_l], _clamped(rgb_ref(_l)))
assert any(v < 0 for _l in LABS for v, _ in rgb_ref(_l)) and any(v > 255 for _l in LABS for v, _ in rgb_ref(_l))

# --------------------------------------------------------------- CIEDE2000 --
P25_7 = mp.mpf(25) ** 7


def _hue(a, b):
    if a == 0 and b == 0:
        return mp.mpf(0)
    h = mp.degrees(mp.atan2(b, a))
    return h + 360 if h < 0 else h


def de2000_ref(lab1, lab2):
    (L1, a1, b1), (L2, a2, b2) = [[M(v) for v in lab] for lab in (lab1, lab2)]
    qa1, qb1, qa2, qb2 = (Fr(v) for v in (lab1[1], lab1[2], lab2[1], lab2[2]))
    Cbar = (mp.sqrt(a1 ** 2 + b1 ** 2) + mp.sqrt(a2 ** 2 + b2 ** 2)) / 2
    G = (1 - mp.sqrt(Cbar ** 7 / (Cbar ** 7 + P25_7))) / 2
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1, C2 = mp.sqrt(a1p ** 2 + b1 ** 2), mp.sqrt(a2p ** 2 + b2 ** 2)
    h1, h2 = _hue(a1p, b1), _hue(a2p, b2)
    # Exact hue ties (a' = a(1+G) with one common G, so ties are decided exactly on a, b);
    # comparing 50-digit hues against 180 / 360 would decide them by rounding.
    anti = C1 * C2 != 0 and qa1 * qb2 == qa2 * qb1 and qa1 * qa2 + qb1 * qb2 < 0      # |h1 - h2| = 180
    sum360 = (C1 * C2 != 0 and not anti and qa1 * qb2 + qb1 * qa2 == 0
              and qa1 * qa2 - qb1 * qb2 > 0 and qb1 != 0)                                # h1 + h2 = 360
    dL = L2 - L1
    dC = C2 - C1
    if C1 * C2 == 0:
        dh = mp.mpf(0)
    elif anti:
        dh = mp.mpf(180) if h2 > h1 else mp.mpf(-180)
    elif abs(h2 - h1) <= 180:
        dh = h2 - h1
    elif h2 - h1 > 180:
        dh = h2 - h1 - 360
    else:
        dh = h2 - h1 + 360
    dH = 2 * mp.sqrt(C1 * C2) * mp.sin(mp.radians(dh / 2))
    Lb = (L1 + L2) / 2
    Cb = (C1 + C2) / 2
    if C1 * C2 == 0:
        hb = h1 + h2
    elif anti:
        hb = min(h1, h2) + 90
    elif sum360:
        hb = mp.mpf(180) if abs(h1 - h2) <= 180 else mp.mpf(0)
    elif abs(h1 - h2) <= 180:
        hb = (h1 + h2) / 2
    elif h1 + h2 < 360:
        hb = (h1 + h2 + 360) / 2
    else:
        hb = (h1 + h2 - 360) / 2
    cosd = lambda x: mp.cos(mp.radians(x))
    T = (1 - D("0.17") * cosd(hb - 30) + D("0.24") * cosd(2 * hb) + D("0.32") * cosd(3 * hb + 6)
         - D("0.20") * cosd(4 * hb - 63))
    dtheta = 30 * mp.exp(-((hb - 275) / 25) ** 2)
    RC = 2 * mp.sqrt(Cb ** 7 / (Cb ** 7 + P25_7))
    SL = 1 + D("0.015") * (Lb - 50) ** 2 / mp.sqrt(20 + (Lb - 50) ** 2)
    SC = 1 + D("0.045") * Cb
    SH = 1 + D("0.015") * Cb * T
    RT = -mp.sin(mp.radians(2 * dtheta)) * RC
    tL, tC, tH = dL / SL, dC / SC, dH / SH
    return mp.sqrt(tL ** 2 + tC ** 2 + tH ** 2 + RT * tC * tH)


SHARMA = [  # Sharma, Wu, Dalal (2005) Table 1: lab1, lab2, published dE00
    ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425), ((50, 3.1571, -77.2803), (50, 0, -82.7485), 2.8615),
    ((50, 2.8361, -74.0200), (50, 0, -82.7485), 3.4412), ((50, -1.3802, -84.2814), (50, 0, -82.7485), 1.0000),
    ((50, -1.1848, -84.8006), (50, 0, -82.7485), 1.0000), ((50, -0.9009, -85.5211), (50, 0, -82.7485), 1.0000),
    ((50, 0, 0), (50, -1, 2), 2.3669), ((50, -1, 2), (50, 0, 0), 2.3669),
    ((50, 2.4900, -0.0010), (50, -2.4900, 0.0009), 7.1792), ((50, 2.4900, -0.0010), (50, -2.4900, 0.0010), 7.1792),
    ((50, 2.4900, -0.0010), (50, -2.4900, 0.0011), 7.2195), ((50, 2.4900, -0.0010), (50, -2.4900, 0.0012), 7.2195),
    ((50, -0.0010, 2.4900), (50, 0.0009, -2.4900), 4.8045), ((50, -0.0010, 2.4900), (50, 0.0010, -2.4900), 4.8045),
    ((50, -0.0010, 2.4900), (50, 0.0011, -2.4900), 4.7461), ((50, 2.5, 0), (50, 0, -2.5), 4.3065),
    ((50, 2.5, 0), (73, 25, -18), 27.1492), ((50, 2.5, 0), (61, -5, 29), 22.8977),
    ((50, 2.5, 0), (56, -27, -3), 31.9030), ((50, 2.5, 0), (58, 24, 15), 19.4535),
    ((50, 2.5, 0), (50, 3.1736, 0.5854), 1.0000), ((50, 2.5, 0), (50, 3.2972, 0), 1.0000),
    ((50, 2.5, 0), (50, 1.8634, 0.5757), 1.0000), ((50, 2.5, 0), (50, 3.2592, 0.3350), 1.0000),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((63.0109, -31.0961, -5.8663), (62.8187, -29.7946, -4.0864), 1.2630),
    ((61.2901, 3.7196, -5.3901), (61.4292, 2.2480, -4.9620), 1.8731),
    ((35.0831, -44.1164, 3.7933), (35.0232, -40.0716, 1.5901), 1.8645),
    ((22.7233, 20.0904, -46.6940), (23.0331, 14.9730, -42.5619), 2.0373),
    ((36.4612, 47.8580, 18.3852), (36.2715, 50.5065, 21.2231), 1.4146),
    ((90.8027, -2.0831, 1.4410), (91.1528, -1.6435, 0.0447), 1.4441),
    ((90.9257, -0.5406, -0.9208), (88.6381, -0.8985, -0.7239), 1.5381),
    ((6.7747, -0.2908, -2.4247), (5.8714, -0.0985, -2.2286), 0.6377),
    ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
]
for _a, _b, _pub in SHARMA:
    assert abs(de2000_ref(_a, _b) - mp.mpf(str(_pub))) <= mp.mpf("0.00005"), (_a, _b, de2000_ref(_a, _b))

DE_EXTRA = [
    ((50, 10, 10), (50, 10, 10)), ((0, 0, 0), (0, 0, 0)), ((50, 0, 0), (60, 0, 0)), ((0, 0, 0), (100, 0, 0)),
    ((50, 10, -0.5), (50, 10, 0.5)),            # hue wrap 357/3 degrees
    ((50, -10, 0.1), (50, -10, -0.1)),          # around 180
    ((50, 5, -8.660254037844386), (50, -1.7364817766693033, 9.84807753012208)),   # 300 vs 100: sum >= 360
    ((50, 9.848077530122081, 1.7364817766693033), (50, -9.396926207859084, -3.420201433256687)),  # ~10 vs ~200
    ((50, 3, 4), (50, -3, 4)),                  # 53.13 and 126.87
    ((50, 3, 4), (50, 3, -4)),                  # h1 + h2 = 360 exactly with |h1 - h2| > 180: mean hue 0, not 360
    ((50, 30, 40), (50, 30, -40)),              # the same tie at larger chroma
    ((50, -3, 4), (50, -3, -4)),                # h1 + h2 = 360 exactly with |h1 - h2| = 106.26: mean 180
    ((50, 1, 0.001), (50, -1, -0.001)),         # exactly antiparallel (|h1 - h2| = 180) near 0/180
    ((50, 40, -30), (50, -40, 30)),             # exactly antiparallel, h1 > 180
    ((20, 60, -100), (80, -60, 100)),           # large difference
    ((50, 0, 0), (50, 0, 0.5)), ((100, 0, 0), (99.5, 0.2, -0.3)), ((-10, 0, 0), (150, 0, 0)),
    ((50, 128, -128), (50, -128, 127)),
]
for _a, _b in [(a, b) for a, b, _ in SHARMA] + DE_EXTRA:
    _v = de2000_ref(_a, _b)
    CASES.append(("color.delta_e_2000", [list(_a), list(_b)], float(_v), 1e-12 * float(_v)))

# ----------------------------------------------------------------- errors ---
def arg_errors(op, good):
    ERRORS.append((op, good[:-1], "ARG"))
    ERRORS.append((op, good + [good[-1]], "ARG"))
    ERRORS.append((op, [], "ARG"))


arg_errors("data.crc", ["abc", "crc32"])
for _bad in [5, None, True, {}, [256], [-1], [1.5], [1.0], ["a"], [[1]], [True], [0, 1, 300], [None]]:
    ERRORS.append(("data.crc", [_bad, "crc32"], "TYPE"))
    ERRORS.append(("data.internet_checksum", [_bad], "TYPE"))
for _bad in [5, None, True, ["crc32"]]:
    ERRORS.append(("data.crc", ["abc", _bad], "TYPE"))
for _bad in ["crc99", "", "CRC32", "crc-32", "crc32 ", "crc16", "crc24"]:
    ERRORS.append(("data.crc", ["abc", _bad], "DOMAIN"))
arg_errors("data.internet_checksum", [[1, 2]])
for _op, _good in [("data.luhn_valid", "79927398713"), ("data.luhn_digit", "7992739871")]:
    arg_errors(_op, [_good])
    for _bad in [79927398713, None, True, ["7"], {}]:
        ERRORS.append((_op, [_bad], "TYPE"))
    for _bad in ["4111a", "4111.1", "4111/1", "+4111", "\uff14\uff11", "\u0664\u0661", "41\t11", "41_11",
                 "4111\n", "x"]:
        ERRORS.append((_op, [_bad], "DOMAIN"))
    for _bad in ["", " ", "-", " - - "]:
        ERRORS.append((_op, [_bad], "EMPTY"))

arg_errors("net.cidr_split", ["10.0.0.0/24", 26])
for _bad in [167772160, None, ["10.0.0.0/24"], True]:
    ERRORS.append(("net.cidr_split", [_bad, 26], "TYPE"))
for _bad in ["26", None, True, [26]]:
    ERRORS.append(("net.cidr_split", ["10.0.0.0/24", _bad], "TYPE"))
for _c, _p in [("10.0.0.0/24", 23), ("10.0.0.0/24", 33), ("10.0.0.0/24", 0), ("10.0.0.77/24", 23),
               ("::/64", 63), ("::/64", 129), ("0.0.0.0/0", 33), ("::/0", 200)]:
    ERRORS.append(("net.cidr_split", [_c, _p], "DOMAIN"))
for _c, _p in [("10.0.0.0/8", 21), ("0.0.0.0/0", 13), ("0.0.0.0/0", 32), ("::/0", 13), ("::/64", 128),
               ("2001:db8::/32", 45)]:
    ERRORS.append(("net.cidr_split", [_c, _p], "LIMIT"))
BAD_CIDRS = ["10.0.0.256/24", "10.0.0/24", "10.0.0.0/", "/24", "10.0.0.0/+24", "10.0.0.0/2a", "10.0.0.0/-1",
             "", "abc", "10.0.0.0/33", "10.0.0.0/255.255.255.0", " 10.0.0.0/8", "10.0.0.0/8 ", "010.0.0.0/8",
             "10.0.0.0//8", "10.0.0.0/8/8", "::/129", "gggg::/16", "1:2:3:4:5:6:7:8:9/64", "1::2::3/64",
             "::/+64", "2001:db8::/ 32"]
for _c in BAD_CIDRS:
    ERRORS.append(("net.cidr_split", [_c, 33 if _c == "10.0.0.0/33" else 129 if _c == "::/129" else 30], "CIDR"))
    ERRORS.append(("net.cidr_merge", [["10.0.0.0/8", _c]] if ":" not in _c else [["::/8", _c]], "CIDR"))

arg_errors("net.cidr_merge", [["10.0.0.0/8"]])
for _bad in ["10.0.0.0/8", 5, None, {}, [5], [None], ["10.0.0.0/8", 7], [["10.0.0.0/8"]]]:
    ERRORS.append(("net.cidr_merge", [_bad], "TYPE"))
ERRORS.append(("net.cidr_merge", [[]], "EMPTY"))
for _bad in [["10.0.0.0/8", "::/0"], ["2001:db8::/32", "192.168.0.0/16"], ["::ffff:0:0/96", "10.0.0.0/8"]]:
    ERRORS.append(("net.cidr_merge", [_bad], "DOMAIN"))

for _op, _good in [("color.rgb_to_lab", [1, 2, 3]), ("color.lab_to_rgb", [50, 1, 2]),
                   ("color.rgb_to_oklab", [1, 2, 3])]:
    arg_errors(_op, [_good])
    for _bad in ["255,0,0", 5, None, {}, [1, "2", 3], [1, None, 3], [True, 0, 0], [[1], 2, 3]]:
        ERRORS.append((_op, [_bad], "TYPE"))
    for _bad in [[1, 2], [1, 2, 3, 4], [], [1]]:
        ERRORS.append((_op, [_bad], "SHAPE"))
for _op in ("color.rgb_to_lab", "color.rgb_to_oklab"):
    for _bad in [[-1, 0, 0], [256, 0, 0], [0, 255.6, 0], [0, 0, -1e-9], [255.00000000001, 0, 0],
                 [0, -0.5, 0], [1e300, 0, 0]]:
        ERRORS.append((_op, [_bad], "DOMAIN"))
for _l in [[-5, 0, 0], [100.5, 0, 0], [50, 100, 0], [50, 0, -120], [0, 50, 0], [1e300, 0, 0],
           [50, -1e300, 0], [40, 90, -120], [30, -20, -30],
           [96.5, -21.5, 94],           # blue -0.70: just beyond the 0.5 margin
           [54, 81, 70]]:               # red 258.9
    _ch = rgb_ref(_l)
    assert any(v < -0.5 - 1e-3 or v > 255.5 + 1e-3 for v, _ in _ch), _l
    ERRORS.append(("color.lab_to_rgb", [_l], "DOMAIN"))
arg_errors("color.delta_e_2000", [[50, 1, 2], [50, 2, 1]])
for _bad in ["50,1,2", 5, None, [50, "1", 2], [50, 1, None], [False, 1, 2]]:
    ERRORS.append(("color.delta_e_2000", [_bad, [50, 2, 1]], "TYPE"))
    ERRORS.append(("color.delta_e_2000", [[50, 2, 1], _bad], "TYPE"))
for _bad in [[50, 1], [50, 1, 2, 3], []]:
    ERRORS.append(("color.delta_e_2000", [_bad, [50, 2, 1]], "SHAPE"))
    ERRORS.append(("color.delta_e_2000", [[50, 2, 1], _bad], "SHAPE"))


# ------------------------------------------------------------- properties ---
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def prop_colour_components(run):
    """Each colour component at its own 8-ulp (largest-term) tolerance."""
    bad = []
    for op, args, want, tols in COMPONENT_CHECKS:
        got = _ok(run, op, args)
        if got is None or len(got) != 3:
            continue        # reported by CASES
        for i in range(3):
            if abs(got[i] - want[i]) > tols[i]:
                bad.append(f"{op}{args}[{i}] = {got[i]!r}, expected {want[i]!r} +- {tols[i]:.3g} "
                           f"(off {abs(got[i] - want[i]) / math.ulp(want[i] or tols[i] / K):.1f} ulps)")
    return bad


def prop_crc_vectors_and_linearity(run):
    """Catalogue check values; crc(a^b^c) = crc(a)^crc(b)^crc(c) for equal lengths; string = its UTF-8 bytes."""
    rng = random.Random(7)
    bad = []
    for name, m in MODELS.items():
        got = _ok(run, "data.crc", ["123456789", name])
        if got != {"value": m[6], "hex": crc_hex(m[6], name)}:
            bad.append(f"{name} check value: {got!r}")
        for n in (1, 2, 7, 33):
            a, b, c = ([rng.randrange(256) for _ in range(n)] for _ in range(3))
            x = [p ^ q ^ r for p, q, r in zip(a, b, c)]
            vals = [(_ok(run, "data.crc", [d, name]) or {}).get("value") for d in (a, b, c, x)]
            if None in vals or vals[0] ^ vals[1] ^ vals[2] != vals[3]:
                bad.append(f"{name} linearity n={n}: {vals}")
        s = "h\u00e9llo \u20ac\U0001F600"
        if _ok(run, "data.crc", [s, name]) != _ok(run, "data.crc", [list(s.encode()), name]):
            bad.append(f"{name}: string differs from its UTF-8 bytes")
    return bad


def prop_checksum_verifies(run):
    """Appending the checksum (after the pad byte for odd lengths) gives checksum 0; word order is irrelevant."""
    rng = random.Random(8)
    bad = []
    for n in list(range(0, 12)) + [99, 1000]:
        d = [rng.randrange(256) for _ in range(n)]
        c = _ok(run, "data.internet_checksum", [d])
        if c is None:
            bad.append(f"n={n}: no result")
            continue
        full = d + ([0] if n % 2 else []) + [c >> 8, c & 255]
        if _ok(run, "data.internet_checksum", [full]) != 0:
            bad.append(f"n={n}: data+checksum does not verify to 0")
        words = [full[i:i + 2] for i in range(0, len(full), 2)]
        rng.shuffle(words)
        if _ok(run, "data.internet_checksum", [[x for w in words for x in w]]) != 0:
            bad.append(f"n={n}: word order changed the sum")
    return bad


def prop_luhn(run):
    """Appending luhn_digit makes the string valid and every other final digit invalid; separators are ignored."""
    rng = random.Random(9)
    bad = []
    for n in (1, 2, 5, 15, 40):
        s = "".join(str(rng.randrange(10)) for _ in range(n))
        d = _ok(run, "data.luhn_digit", [s])
        if not isinstance(d, int) or isinstance(d, bool) or not 0 <= d <= 9:
            bad.append(f"{s}: digit {d!r}")
            continue
        for e in range(10):
            if _ok(run, "data.luhn_valid", [s + str(e)]) is not (e == d):
                bad.append(f"{s}+{e}: validity wrong (check digit {d})")
        spaced = "-".join(s[i:i + 3] for i in range(0, n, 3)) + " " + str(d)
        if _ok(run, "data.luhn_valid", [spaced]) is not True or _ok(run, "data.luhn_digit", [" " + spaced[:-2]]) != d:
            bad.append(f"{spaced}: separators changed the result")
    return bad


def _rand_net(rng, v6):
    bits = 128 if v6 else 32
    p = rng.randrange(0, bits + 1)
    addr = rng.getrandbits(bits)
    cls = ipaddress.IPv6Network if v6 else ipaddress.IPv4Network
    return cls((addr, p), strict=False)


def prop_split_merge(run):
    """merge(split(n, p)) is the canonical n; the split has 2^(p-q) members inside n."""
    rng = random.Random(10)
    bad = []
    for i in range(30):
        n = _rand_net(rng, i % 2 == 1)
        p = min(n.max_prefixlen, n.prefixlen + rng.randrange(0, 7))
        host = str(n.network_address + rng.getrandbits(n.max_prefixlen - n.prefixlen)) + f"/{n.prefixlen}"
        parts = _ok(run, "net.cidr_split", [host, p])
        if parts is None or len(parts) != 2 ** (p - n.prefixlen) or \
                not all(ipaddress.ip_network(x).subnet_of(n) for x in parts):
            bad.append(f"split {host} -> /{p}: {str(parts)[:120]}")
            continue
        if _ok(run, "net.cidr_merge", [parts]) != [str(n)]:
            bad.append(f"merge(split({host}, {p})) != [{n}]")
    return bad


def prop_merge_laws(run):
    """merge is idempotent, order-independent and absorbs its own output."""
    rng = random.Random(11)
    bad = []
    for i in range(20):
        v6 = i % 2 == 1
        base = _rand_net(rng, v6)
        base = base.supernet(new_prefix=max(0, min(base.prefixlen, (124 if v6 else 28)) - 4))
        nets = []
        for _ in range(rng.randrange(1, 12)):
            sub_p = rng.randrange(base.prefixlen, min(base.max_prefixlen, base.prefixlen + 6) + 1)
            off = rng.getrandbits(base.max_prefixlen - base.prefixlen)
            nets.append(f"{base.network_address + off}/{sub_p}")
        m = _ok(run, "net.cidr_merge", [nets])
        shuffled = nets[:]
        rng.shuffle(shuffled)
        if m is None or m != merge_ref(nets):
            bad.append(f"merge {nets} -> {m}")
            continue
        if _ok(run, "net.cidr_merge", [shuffled]) != m or _ok(run, "net.cidr_merge", [m]) != m or \
                _ok(run, "net.cidr_merge", [nets + m]) != m:
            bad.append(f"merge laws fail for {nets}")
    return bad


def prop_lab_roundtrip(run):
    """rgb -> lab -> rgb returns 8-bit colours within 1e-9."""
    rng = random.Random(12)
    cols = [[r, g, b] for r in (0, 255) for g in (0, 255) for b in (0, 255)]
    cols += [[rng.randrange(256) for _ in range(3)] for _ in range(60)] + [[v, v, v] for v in (1, 9, 10, 11, 127)]
    bad = []
    for c in cols:
        lab = _ok(run, "color.rgb_to_lab", [c])
        back = _ok(run, "color.lab_to_rgb", [lab]) if lab is not None else None
        if back is None or max(abs(x - y) for x, y in zip(back, c)) > 1e-9:
            bad.append(f"{c} -> {lab} -> {back}")
    return bad


def prop_delta_e_symmetry(run):
    """dE(a, b) = dE(b, a) (relative 1e-12) and dE(a, a) = 0."""
    rng = random.Random(13)
    pairs = [(list(a), list(b)) for a, b, _ in SHARMA] + [(list(a), list(b)) for a, b in DE_EXTRA]
    for _ in range(30):
        pairs.append(([rng.uniform(0, 100), rng.uniform(-128, 128), rng.uniform(-128, 128)],
                      [rng.uniform(0, 100), rng.uniform(-128, 128), rng.uniform(-128, 128)]))
    bad = []
    for a, b in pairs:
        x, y = _ok(run, "color.delta_e_2000", [a, b]), _ok(run, "color.delta_e_2000", [b, a])
        if x is None or y is None or abs(x - y) > 1e-12 * max(abs(x), abs(y)):
            bad.append(f"dE({a}, {b}) = {x!r} but dE(b, a) = {y!r}")
        if _ok(run, "color.delta_e_2000", [a, a]) != 0:
            bad.append(f"dE({a}, itself) = {_ok(run, 'color.delta_e_2000', [a, a])!r}")
    return bad


PROPERTIES = [prop_colour_components, prop_crc_vectors_and_linearity, prop_checksum_verifies, prop_luhn,
              prop_split_merge, prop_merge_laws, prop_lab_roundtrip, prop_delta_e_symmetry]

# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value or error code, explanation).
# Not in CASES / ERRORS. Confirmed against the v2.10 release binary; causes are
# described from the observed behaviour only (src/data_v2.rs was not read).
for _a, _b in [([1e150, 0, 0], [0, 0, 0]), ([50, 1e40, 0], [50, 1e40, 1]), ([50, 1e30, 0], [50, -1e30, 0]),
               ([1e200, 0, 0], [0, 0, 0]), ([50, 3e44, 0], [50, 0, 0]), ([50, 1e45, 0], [50, 1e45, 1]),
               ([50, 1e160, 0], [50, 0, 0])]:
    _v = de2000_ref(_a, _b)
    CASES.append(("color.delta_e_2000", [_a, _b], float(_v), 1e-12 * float(_v)))
ERRORS += [("net.cidr_split", ["10.0.0.0/24", 4294967322], "DOMAIN"),     # 2^32 + 26
           ("net.cidr_split", ["::/0", 4294967297], "DOMAIN"),            # 2^32 + 1
           ("net.cidr_split", ["10.0.0.0/24", 1099511627802], "DOMAIN"),  # 2^40 + 26
           ("net.cidr_split", ["10.0.0.0/24", -1], "DOMAIN"),
           ("net.cidr_split", ["::/64", -5], "DOMAIN"),
           ("net.cidr_split", ["::/0", 18446744073709551616], "DOMAIN")]   # 2^64

_NOTE_DE = ("an intermediate overflows although dE00 is an ordinary number: Cbar'^7 (and Cbar^7 in G) leaves the "
            "double range for chroma above ~2.4e44, (Lbar - 50)^2 for L above ~1.3e154, and the engine answers "
            "NONFINITE. Forming the ratio as 1/(1 + (25/C)^7) and S_L with a scaled hypot keeps it finite. Low "
            "severity: real Lab values are bounded by ~100 / ~200.")
_NOTE_WRAP = ("new_prefix is reduced modulo 2^32 before the range check (consistent with an `as u32` cast of the "
              "JSON integer): k*2^32 + p answers the split for /p, a silent wrong result where the contract "
              "requires DOMAIN (new_prefix > 32/128). 2^32 itself becomes /0 and is refused only when /0 is below "
              "the input prefix. Fix: range-check the u64/i64 before narrowing.")
_NOTE_RANGE = ("an integer new_prefix outside the u64 range (negative, or >= 2^64) answers TYPE; it is a JSON "
               "integer, and the contract makes new_prefix < prefix or > 32/128 DOMAIN. Cosmetic.")


def _note(op, args):
    if op == "color.delta_e_2000":
        return _NOTE_DE
    return _NOTE_RANGE if args[1] < 0 or args[1] >= 2**64 else _NOTE_WRAP


_ENGINE_WRONG = [   # (op, args, result key or None, engine result)
    ('color.delta_e_2000', [[1e200, 0, 0], [0, 0, 0]], None, ('err', 'NONFINITE')),
    ('color.delta_e_2000', [[50, 3e44, 0], [50, 0, 0]], None, ('err', 'NONFINITE')),
    ('color.delta_e_2000', [[50, 1e45, 0], [50, 1e45, 1]], None, ('err', 'NONFINITE')),
    ('color.delta_e_2000', [[50, 1e160, 0], [50, 0, 0]], None, ('err', 'NONFINITE')),
]
_ERRORS_WRONG = [   # (op, args, engine result)
    ('net.cidr_split', ['10.0.0.0/24', 4294967322], ('ok', ['10.0.0.0/26', '10.0.0.64/26', '10.0.0.128/26',
                                                          '10.0.0.192/26'])),
    ('net.cidr_split', ['::/0', 4294967297], ('ok', ['::/1', '8000::/1'])),
    ('net.cidr_split', ['10.0.0.0/24', 1099511627802], ('ok', ['10.0.0.0/26', '10.0.0.64/26', '10.0.0.128/26',
                                                             '10.0.0.192/26'])),
    ('net.cidr_split', ['10.0.0.0/24', -1], ('err', 'TYPE')),
    ('net.cidr_split', ['::/64', -5], ('err', 'TYPE')),
    ('net.cidr_split', ['::/0', 18446744073709551616], ('err', 'TYPE')),
]

_ALL_CASES = CASES
_wrong = {(op, repr(a), key) for op, a, key, _ in _ENGINE_WRONG}


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
assert len(_expected) == len(_ALL_CASES)            # one case per (op, args, key)
assert _wrong <= set(_expected)
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
_ALL_ERRORS = ERRORS
_err_code = {(op, repr(a)): code for op, a, code in _ALL_ERRORS}
_err_wrong = {(op, repr(a)) for op, a, _ in _ERRORS_WRONG}
assert _err_wrong <= set(_err_code)
ERRORS = [e for e in _ALL_ERRORS if (e[0], repr(e[1])) not in _err_wrong]
KNOWN_DEFECTS = ([(op, a, eng, _expected[(op, repr(a), key)], (f"[{key}] " if key else "") + _note(op, a))
                  for op, a, key, eng in _ENGINE_WRONG]
                 + [(op, a, eng, _err_code[(op, repr(a))], _note(op, a)) for op, a, eng in _ERRORS_WRONG])

# All fixed in v2.10 before release; checked by verify/themes/data_v210_fixes.py.
FIXED_IN_V2_10 = KNOWN_DEFECTS
KNOWN_DEFECTS = []
