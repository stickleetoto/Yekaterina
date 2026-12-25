"""Theme v2.23 Hashes and encodings - digests, HMAC, FNV-1a and six text encodings (22 ops).

Written from CONTRACT.md alone, before the engine code was seen; nothing here comes from the engine.

References. hashlib, hmac, base64 and urllib.parse of CPython; base58 and FNV-1a are written here from their
definitions. blake2b uses digest_size (a parameter of the hash, not a cut of the 64-byte digest). Python's own
decoders are lenient, so `strict` below states the contract's rules once; every decoder case and every ENC case of a
decoder is checked against it at import. Published vectors are typed in and checked at import: RFC 1321 A.5, the
FIPS 180-4 and FIPS 202 example messages, RFC 7693 appendix A, RFC 2202, RFC 4231, RFC 4648 section 10, the FNV
offset bases with the usual "a" / "foobar" values, base58 from draft-msporny-base58, the Bitcoin Core test file and
the genesis block address.

All results are strings, compared exactly (tol 0).

Read from the contract and tested: null is TYPE for an optional argument too; a whole number out of range is DOMAIN
however large and however written (1e300); an unknown form is NAME for decoders as well; the base58 limits count bytes
(encoder) and characters (decoder), so 3000 two-byte characters are ENC, not LIMIT.

Left out on purpose because the contract does not decide them: a base32 text that mixes upper and lower case ("upper
or lower case"), a JSON string with a lone surrogate (it has no UTF-8 bytes), a size limit for operations other than
base58, and every request that breaks two rules with different codes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import random
import re
from urllib.parse import quote_from_bytes, unquote_to_bytes

CASES = []
ERRORS = []
_rng = random.Random(22301)

ALGOS = ("md5", "sha1", "sha256", "sha384", "sha512", "sha3_256", "sha3_512")
BLOCK = {"md5": 64, "sha1": 64, "sha256": 64, "sha384": 128, "sha512": 128, "sha3_256": 136, "sha3_512": 72}
BORDERS = [55, 56, 63, 64, 65, 71, 72, 73, 111, 112, 119, 120, 127, 128, 129, 135, 136, 137, 143, 144, 255, 256, 257]
LENGTHS = list(range(21)) + BORDERS + [1000, 4096, 8191, 20000]
TEXTS = ["é", "e\u0301", "한글 문자열", "Ελληνικά, кириллица, 日本語", "😀👩‍🚀", "\x00", "a\x00b\n\t\r\"\\/", "\ufeffBOM", "\x7f\x80\u07ff\u0800\uffff\U00010000\U0010ffff",
         "100 % sicher + ~ok~ a-b_c.d", "ß" * 32, "가" * 43]
assert {len(c.encode()) for c in "".join(TEXTS)} == {1, 2, 3, 4}


def add(op, args, want):
    CASES.append((op, args, want, 0))


def digest(name, b, size=64):
    return hashlib.blake2b(b, digest_size=size).hexdigest() if name == "blake2b" else hashlib.new(name, b).hexdigest()


def fnv1a(b, bits=64):
    h, prime = (0x811C9DC5, 0x01000193) if bits == 32 else (0xCBF29CE484222325, 0x100000001B3)
    for x in b:
        h = (h ^ x) * prime % 2 ** bits
    return f"{h:0{bits // 4}x}"


B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b):
    n, out = int.from_bytes(b, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out += B58[r]
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + out[::-1]


ENC = {
    "base16": lambda b: base64.b16encode(b).decode(),
    "base32": lambda b: base64.b32encode(b).decode(),
    "base58": b58,
    "base64": lambda b: base64.b64encode(b).decode(),
    "base64url": lambda b: base64.urlsafe_b64encode(b).decode().rstrip("="),
    "percent": lambda b: quote_from_bytes(b, safe=""),
}
UNIT = {"base32": 8, "base64": 4, "base64url": 4}              # characters in a full group
ALPHA = {"base32": "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567",
         "base64": "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"}
ALPHA["base64url"] = ALPHA["base64"][:62] + "-_"


def strict(name, text):
    """The bytes that `text` stands for by the contract, or None where the contract says ENC."""
    if name == "base16":
        return bytes.fromhex(text) if re.fullmatch("(?:[0-9A-Fa-f]{2})*", text) else None
    if name == "percent":
        return unquote_to_bytes(text) if re.fullmatch("(?:[^%]|%[0-9A-Fa-f]{2})*", text, re.S) else None
    if name == "base58":
        if any(c not in B58 for c in text):
            return None
        n = 0
        for c in text:
            n = n * 58 + B58.index(c)
        return bytes(len(text) - len(text.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")
    if name == "base32" and text.isascii():
        text = text.upper()
    body = text.rstrip("=")
    if any(c not in ALPHA[name] for c in body) or len(text) - len(body) not in (0, -len(body) % UNIT[name]):
        return None
    bits = "".join(f"{ALPHA[name].index(c):0{5 if name == 'base32' else 6}b}" for c in body)
    n = len(bits) // 8
    if len(ENC[name](bytes(n)).rstrip("=")) != len(body) or "1" in bits[8 * n:]:
        return None                                             # no byte string has this length, or unused bits are set
    return int(bits[:8 * n] or "0", 2).to_bytes(n, "big")


def is_text(b):
    try:
        return b.decode("utf-8") is not None
    except UnicodeDecodeError:
        return False


def text_of(n):
    """A string of exactly n UTF-8 bytes with characters of 1 to 4 bytes."""
    out = ""
    while n:
        c = _rng.choice("aZ09 ~%+/=-_é߿ࠀ한😀")
        if len(c.encode()) <= n:
            out, n = out + c, n - len(c.encode())
    return out


def hexed(b, i=0):
    """Hexadecimal digits in lower, upper or mixed case."""
    h = b.hex()
    return (h, h.upper(), "".join(c.upper() if k % 3 else c for k, c in enumerate(h)))[i % 3]


def data(n, i):
    """Data of n bytes as (bytes, string, trailing form argument): text by default, text by name, or hex."""
    if i % 3 == 2:
        t = text_of(n)
        return t.encode(), t, ["text"] if i % 2 else []
    b = _rng.randbytes(n)
    return b, hexed(b, i // 3), ["hex"]


# --- published vectors: (bytes, result) ---
FIPS448 = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
FIPS896 = b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmnoijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu"
PUBLISHED = {
    "md5": [
        (b"", "d41d8cd98f00b204e9800998ecf8427e"), (b"a", "0cc175b9c0f1b6a831c399e269772661"),
        (b"abc", "900150983cd24fb0d6963f7d28e17f72"), (b"message digest", "f96b697d7cb7938d525a2f31aaf161d0"),
        (b"abcdefghijklmnopqrstuvwxyz", "c3fcd3d76192e4007dfb496cca67e13b"),
        (b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789", "d174ab98d277d9f5a5611c2c9f419d9f"),
        (b"1234567890" * 8, "57edf4a22be3c955ac49da2e2107b67a")],
    "sha1": [
        (b"", "da39a3ee5e6b4b0d3255bfef95601890afd80709"), (b"abc", "a9993e364706816aba3e25717850c26c9cd0d89d"),
        (FIPS448, "84983e441c3bd26ebaae4aa1f95129e5e54670f1")],
    "sha256": [
        (b"", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
        (b"abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
        (FIPS448, "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1")],
    "sha384": [
        (b"abc", "cb00753f45a35e8bb5a03d699ac65007272c32ab0eded1631a8b605a43ff5bed8086072ba1e7cc2358baeca134c825a7"),
        (FIPS896, "09330c33f71147e83d192fc782cd1b4753111b173b3b05d22fa08086e3b0f712fcc7c71a557e2db966c3e9fa91746039")],
    "sha512": [
        (b"abc", "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f"),
        (FIPS896, "8e959b75dae313da8cf4f72814fc143f8f7779c6eb9f7fa17299aeadb6889018501d289e4900f7e4331b99dec4b5433ac7d329eeb6dd26545e96e55b874be909")],
    "sha3_256": [
        (b"", "a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a"),
        (b"abc", "3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532"),
        (FIPS448, "41c0dba2a9d6240849100376a8235e2c82e1b9998a999e21db32dd97496d3376")],
    "sha3_512": [
        (b"", "a69f73cca23a9ac5c8b567dc185a756e97c982164fe25859e0d1dcc1475c80a615b2123af1f5f94c11e3e9402c3ac558f500199d95b6d3e301758586281dcd26"),
        (b"abc", "b751850b1a57168a5693cd924b6b096e08f621827444f70d884f5d0240d2712e10e116e9192af3c91a7ec57647e3934057340b4cf408d5a56592f8274eec53f0")],
    "blake2b": [
        (b"abc", "ba80a53f981c4d0d6a2797b69f12f6e94c212f14685ac4b74b12bb6fdbffa2d17d87c5392aab792dc252d5de4533cc9518d38aa8dbf1925ab92386edd4009923")],
}
for _name, _vectors in PUBLISHED.items():
    for _b, _want in _vectors:
        assert digest(_name, _b) == _want, (_name, _b)
        add(f"hash.{_name}", [_b.decode()], _want)

_long = b"Test Using Larger Than Block-Size Key"
_k25, _dd, _cd = bytes(range(1, 26)), b"\xdd" * 50, b"\xcd" * 50
_ask, _first, _both = b"what do ya want for nothing?", _long + b" - Hash Key First", _long + b" and Larger Than One Block-Size Data"
_first2 = b"This is a test using a larger than block-size key and a larger than block-size data. The key needs to be hashed before being used by the HMAC algorithm."
HMACS = [                                                       # RFC 2202 and RFC 4231 (without the truncated case 5)
    ("md5", b"\x0b" * 16, b"Hi There", "9294727a3638bb1c13f48ef8158bfc9d"), ("md5", b"Jefe", _ask, "750c783e6ab0b503eaa86e310a5db738"),
    ("md5", b"\xaa" * 16, _dd, "56be34521d144c88dbb8c733f0e8b3f6"), ("md5", _k25, _cd, "697eaf0aca3a3aea3a75164746ffaa79"),
    ("md5", b"\x0c" * 16, b"Test With Truncation", "56461ef2342edc00f9bab995690efd4c"),
    ("md5", b"\xaa" * 80, _first, "6b1ab7fe4bd7bf8f0b62e6ce61b9d0cd"), ("md5", b"\xaa" * 80, _both, "6f630fad67cda0ee1fb1f562db3aa53e"),
    ("sha1", b"\x0b" * 20, b"Hi There", "b617318655057264e28bc0b6fb378c8ef146be00"),
    ("sha1", b"Jefe", _ask, "effcdf6ae5eb2fa2d27416d5f184df9c259a7c79"), ("sha1", b"\xaa" * 20, _dd, "125d7342b9ac11cd91a39af48aa17b4f63f175d3"),
    ("sha1", _k25, _cd, "4c9007f4026250c6bc8414f9bf50c86c2d7235da"),
    ("sha1", b"\x0c" * 20, b"Test With Truncation", "4c1a03424b55e07fe7f27be1d58bb9324a9a5a04"),
    ("sha1", b"\xaa" * 80, _first, "aa4ae5e15272d00e95705637ce8a3b55ed402112"), ("sha1", b"\xaa" * 80, _both, "e8e99d0f45237d786d6bbaa7965c7808bbff1a91"),
    ("sha256", b"\x0b" * 20, b"Hi There", "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"),
    ("sha256", b"Jefe", _ask, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"),
    ("sha256", b"\xaa" * 20, _dd, "773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe"),
    ("sha256", _k25, _cd, "82558a389a443c0ea4cc819899f2083a85f0faa3e578f8077a2e3ff46729665b"),
    ("sha256", b"\xaa" * 131, _first, "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"),
    ("sha256", b"\xaa" * 131, _first2, "9b09ffa71b942fcb27635fbcd5b0e944bfdc63644f0713938a7f51535c3a35e2"),
    ("sha384", b"\x0b" * 20, b"Hi There", "afd03944d84895626b0825f4ab46907f15f9dadbe4101ec682aa034c7cebc59cfaea9ea9076ede7f4af152e8b2fa9cb6"),
    ("sha384", b"Jefe", _ask, "af45d2e376484031617f78d2b58a6b1b9c7ef464f5a01b47e42ec3736322445e8e2240ca5e69e2c78b3239ecfab21649"),
    ("sha512", b"\x0b" * 20, b"Hi There", "87aa7cdea5ef619d4ff0b4241a1d6cb02379f4e2ce4ec2787ad0b30545e17cdedaa833b7d6b8a702038b274eaea3f4e4be9d914eeb61f1702e696c203a126854"),
    ("sha512", b"Jefe", _ask, "164b7a7bfcf819e2e395fbe73b56e0a387bd64222e831fd610270cd7ea2505549758bf75c05a994a6d034f65f8f0e6fdcaeab1a34d4a6b4b636e070a38bce737"),
]
for _alg, _key, _b, _want in HMACS:
    assert hmac.new(_key, _b, _alg).hexdigest() == _want, (_alg, _key, _b)
    if _key == b"Jefe":
        add("hash.hmac", ["Jefe", _b.decode()] + ([] if _alg == "sha256" else [_alg]), _want)
    else:
        add("hash.hmac", [_key.hex(), _b.hex(), _alg, "hex"], _want)

for _b, _w32, _w64 in [(b"", "811c9dc5", "cbf29ce484222325"), (b"a", "e40c292c", "af63dc4c8601ec8c"), (b"foobar", "bf9cf968", "85944171f73967e8")]:
    assert (fnv1a(_b, 32), fnv1a(_b)) == (_w32, _w64)
    CASES += [("hash.fnv1a", [_b.decode(), 32], _w32, 0), ("hash.fnv1a", [_b.decode(), 64], _w64, 0), ("hash.fnv1a", [_b.decode()], _w64, 0)]

KNOWN = {                                                       # encoding -> (bytes, text), used both ways
    "base16": list(zip([b"", b"f", b"fo", b"foo", b"foob", b"fooba", b"foobar"], ["", "66", "666F", "666F6F", "666F6F62", "666F6F6261", "666F6F626172"])),
    "base32": [(b"", ""), (b"f", "MY======"), (b"fo", "MZXQ===="), (b"foo", "MZXW6==="), (b"foob", "MZXW6YQ="), (b"fooba", "MZXW6YTB"),
               (b"foobar", "MZXW6YTBOI======")],
    "base64": [(b"", ""), (b"f", "Zg=="), (b"fo", "Zm8="), (b"foo", "Zm9v"), (b"foob", "Zm9vYg=="), (b"fooba", "Zm9vYmE="), (b"foobar", "Zm9vYmFy")],
    "base64url": [(b"\xfb\xff", "-_8"), (b"\xff\xef\xbe", "_---"), (b"foob", "Zm9vYg")],
    "base58": [
        (b"Hello World!", "2NEpo7TZRRrLZSi2U"), (bytes.fromhex("0000287fb4cd"), "11233QC4"), (b"a", "2g"), (b"bbb", "a3gV"), (b"ccc", "aPEr"),
        (b"The quick brown fox jumps over the lazy dog.", "USm3fpXnKG5EUBx2ndxBDMPVciP5hGey2Jh4NDv6gmeo1LkMeiKrLJUUBk6Z"),
        (b"simply a long string", "2cFupjhnEsSn59qHXstmK2ffpLv2"), (bytes.fromhex("516b6fcd0f"), "ABnLTmg"),
        (bytes.fromhex("bf4f89001e670274dd"), "3SEo3LWLoPntC"), (bytes.fromhex("572e4794"), "3EFU7m"),
        (bytes.fromhex("ecac89cad93923c02321"), "EJDM8drfXA6uyA"), (bytes(10), "1111111111"),
        (bytes.fromhex("0062e907b15cbf27d5425399ebf6f0fb50ebb88f18c29b7d93"), "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")],
    "percent": [(b"a b", "a%20b"), ("ア".encode(), "%E3%82%A2"), (b"-._~", "-._~"), (b"+/?#[]@!$&'()*,;=:%", "%2B%2F%3F%23%5B%5D%40%21%24%26%27%28%29%2A%2C%3B%3D%3A%25")],
}


# --- Digests ---
for _k, _name in enumerate(ALGOS + ("blake2b",)):
    for _i, _n in enumerate(LENGTHS):
        _b, _s, _form = data(_n, _i + _k)
        add(f"hash.{_name}", [_s] + ([64] if _name == "blake2b" and _form else []) + _form, digest(_name, _b))
    for _t in TEXTS:
        add(f"hash.{_name}", [_t], digest(_name, _t.encode()))
for _size in range(1, 65):
    _b, _s, _form = data(LENGTHS[_size * 7 % 44], _size)
    add("hash.blake2b", [_s, float(_size) if _size in (1, 32, 64) else _size] + _form, digest("blake2b", _b, _size))
for _i, _n in enumerate(LENGTHS):
    _b, _s, _form = data(_n, _i)
    _bits = 32 if _i % 2 else 64
    add("hash.fnv1a", [_s, float(_bits) if _i % 10 < 2 else _bits] + _form, fnv1a(_b, _bits))
for _i, _t in enumerate(TEXTS):
    add("hash.fnv1a", [_t] + ([32] if _i % 2 else []), fnv1a(_t.encode(), 32 if _i % 2 else 64))
_i = 0
for _alg in ALGOS:
    _bl = BLOCK[_alg]
    assert hashlib.new(_alg).block_size == _bl
    for _n in (0, 1, hashlib.new(_alg).digest_size, _bl - 1, _bl, _bl + 1, 2 * _bl + 3, 1000):
        _m, _i = LENGTHS[_i * 5 % len(LENGTHS)], _i + 1
        if _i % 3:
            _key, _b = _rng.randbytes(_n), _rng.randbytes(_m)
            add("hash.hmac", [hexed(_key, _i), hexed(_b, _i + 1), _alg, "hex"], hmac.new(_key, _b, _alg).hexdigest())
        else:
            _key, _b = text_of(_n), text_of(_m)
            add("hash.hmac", [_key, _b, _alg] + (["text"] if _i % 2 else []), hmac.new(_key.encode(), _b.encode(), _alg).hexdigest())
for _t, _u in zip(TEXTS, TEXTS[5:] + TEXTS[:5]):
    add("hash.hmac", [_t, _u], hmac.new(_t.encode(), _u.encode(), "sha256").hexdigest())
add("hash.hmac", ["", ""], hmac.new(b"", b"", "sha256").hexdigest())

# --- Encoders and decoders ---
ALL = bytes(range(256))
BLOBS = [bytes(1), bytes(5), bytes(3) + b"\x01", b"\x01" + bytes(3), b"\xff" * 5, b"\xfb\xef\xbe\xff\xff\xff", ALL, ALL[::-1]]


def add_dec(name, text, form=None):
    b = strict(name, text)
    assert b is not None, (name, text)
    assert form == "hex" or is_text(b)
    add(f"enc.{name}_decode", [text] + ([form] if form else []), b.hex() if form == "hex" else b.decode())


for _k, (_name, _enc) in enumerate(ENC.items()):
    for _b, _t in KNOWN[_name]:
        assert _enc(_b) == _t and strict(_name, _t) == _b, (_name, _b, _enc(_b))
        add(f"enc.{_name}_encode", [_b.decode()] if is_text(_b) else [_b.hex(), "hex"], _t)
        add_dec(_name, _t, None if is_text(_b) else "hex")
    for _i, _n in enumerate(list(range(21)) + [55, 63, 64, 65, 128, 1000, 4096 if _name == "base58" else 20000]):
        _b, _s, _form = data(_n, _i + _k)
        _t = _enc(_b)
        assert strict(_name, _t) == _b
        add(f"enc.{_name}_encode", [_s] + _form, _t)
        add_dec(_name, _t, "hex" if _form == ["hex"] else (_form or [None])[0])
        if _name in UNIT and _n <= 20:                          # the other way to pad
            _bare = _t.rstrip("=")
            add_dec(_name, _bare + "=" * (-len(_bare) % UNIT[_name]) if _t == _bare else _bare, "hex")
        if _name in ("base16", "base32", "percent") and 0 < _n <= 20:
            add_dec(_name, _enc(_b).lower(), "hex")
    for _b in BLOBS:
        add(f"enc.{_name}_encode", [_b.hex(), "hex"], _enc(_b))
        add_dec(_name, _enc(_b), "hex")
    for _t in TEXTS:
        add(f"enc.{_name}_encode", [_t], _enc(_t.encode()))
        add_dec(_name, _enc(_t.encode()))
for _t in ("4a4B4c4D", "fFFf", "0aA0"):
    add_dec("base16", _t, "hex")
for _t in ("a+b", "+", "a b", "a\nb", "한%20글", "%ed%95%9c글", "%41%7a%2D%7E", "é%C3%A9", "%2541", "%25%34%31", "a/b?c=d&e", "%00", "%0a", "😀%F0%9F%98%80"):
    add_dec("percent", _t)
    add_dec("percent", _t, "hex")
for _t in ("%ff", "%C3", "x%80y", "%c3é"):
    add_dec("percent", _t, "hex")
for _b in (bytes(4096), b"\xff" * 4096):                        # base58 limits, still allowed
    add("enc.base58_encode", [_b.hex(), "hex"], b58(_b))
    add_dec("base58", b58(_b), "hex")
add("enc.base58_encode", ["é" * 2048], b58("é".encode() * 2048))
add_dec("base58", "1" * 5600, "hex")
add_dec("base58", "z" * 5600, "hex")

# --- ERRORS ---
GOOD = {f"hash.{_n}": (["6162", "hex"], 1) for _n in ALGOS}     # the longest valid request, and how many arguments are required
GOOD |= {"hash.blake2b": (["6162", 32, "hex"], 1), "hash.hmac": (["6b", "6162", "sha1", "hex"], 2), "hash.fnv1a": (["6162", 32, "hex"], 1)}
GOOD |= {f"enc.{_n}_encode": (["6162", "hex"], 1) for _n in ENC}
GOOD |= {f"enc.{_n}_decode": ([_f(b"ab"), "hex"], 1) for _n, _f in ENC.items()}
assert len(GOOD) == 22 and {c[0] for c in CASES} == set(GOOD)
BAD_HEX = ["0", "616", "6g", "zz", "0x61", " 61 ", "61 6", "6 1 ", "+1", "-1", "é1", "\uff11\uff12", "61\n\n", "6\x00", "\u0661\u0662", "61:62:"]


def bad(op, pos, value, code):
    args = list(GOOD[op][0])
    args[pos] = value
    ERRORS.append((op, args, code))


for _op, (_good, _need) in GOOD.items():
    ERRORS += [(_op, _good[:_n], "ARG") for _n in range(_need)] + [(_op, _good + ["hex"], "ARG"), (_op, _good + [None, 1], "ARG")]
    for _i, _v in enumerate(_good):
        for _x in ([None, "32", True, [32], 1.5, 32.5] if isinstance(_v, int) else [None, 61, False, ["hex"], {"form": "hex"}]):
            bad(_op, _i, _x, "TYPE")
    for _x in ("HEX", "Text", "", "hex ", "utf8", "base64", "bytes"):
        bad(_op, len(_good) - 1, _x, "NAME")
    if not _op.endswith("_decode"):
        for _x in BAD_HEX:
            bad(_op, 0, _x, "ENC")
            if _op == "hash.hmac":
                bad(_op, 1, _x, "ENC")
for _x in ("SHA256", "sha-256", "sha224", "sha3-256", "sha3_384", "blake2b", "", "md5 ", "hex", "crc32"):
    bad("hash.hmac", 2, _x, "NAME")
for _x in (0, -1, 65, 128, 512, 2 ** 40, 65.0, 1e300):
    bad("hash.blake2b", 1, _x, "DOMAIN")
for _x in (0, 1, 16, 31, 33, 63, 65, 128, -32, -64, 2 ** 32 + 32, 128.0, 1e300):
    bad("hash.fnv1a", 1, _x, "DOMAIN")


def bad_text(name, *texts):
    for i, t in enumerate(texts):
        assert strict(name, t) is None, (name, t)
        ERRORS.append((f"enc.{name}_decode", [t, "hex"] if i % 2 else [t], "ENC"))


bad_text("base16", *BAD_HEX)
bad_text("percent", "%", "%4", "abc%", "abc%2", "%zz", "%4g", "%g4", "%%41", "%+1", "%-1", "% 1", "% 41", "%é1", "%u0041", "%0x41", "%\uff14\uff11", "100% a", "%4\n1")
bad_text("base58", "0", "O", "I", "l", "2NEpo7TZRRrLZSi2U ", " 2g", "2g\n", "2-g", "2+g", "é", "2g=", "a_b", "\uff12g", "é" * 3000)
bad_text("base32", "M0======", "MZXW1===", "MZXW8===", "MZXW9===", "MZ-W6===", "MZXW6YT\u0131", "MZXW6YT\u017f", "MZXW6YT\u212a", "MZXW6YTé", " MZXW6===", "MZXW6===\n",
         "MZXW\n6===", "MZXW 6YTB", "MY======MY======", "MY=Q====", "=MZXW6==", "MY\u2003")
bad_text("base64", "-_-_", "Zm9-", "Zm9_", "Zm9.", "Zm 9v", "Zm9v\n", "Zm9v\r\n", " Zm9v", "Zg== ", "Zg==\n", "Zm9\u00e9", "Zg==Zg==", "Z=g=", "=Zm9", "Zg=a", "Zm9v,", "\uff3ag==")
bad_text("base64url", "+/+/", "Zm9+", "Zm9/", "Zm9.", "Zm 9v", "Zm9v\n", "Zm9v\r\n", " Zm9v", "Zg== ", "Zg\n", "Zm9\u00e9", "Zg==Zg==", "Z=g=", "=Zm9", "Zg=a", "Zm9v,", "\uff3ag")
for _name, _u in UNIT.items():
    _w = _u == 8 and 5 or 6                                     # bits in a character
    for _n in (0, 1, 2, 3, 4, 5, 6):
        _t = ENC[_name](b"foobar"[:_n]).rstrip("=")
        _need = -len(_t) % _u
        bad_text(_name, *(_t + "=" * _p for _p in sorted({1, _need - 1, _need + 1, _need + _u}) if _p > 0 and _p != _need))
        for _bit in range(len(_t) * _w - 8 * _n):               # each unused bit alone, without and with padding
            _x = _t[:-1] + ALPHA[_name][ALPHA[_name].index(_t[-1]) ^ 1 << _bit]
            bad_text(_name, _x, _x + "=" * _need)
    for _n in ((1, 3, 6, 9, 11, 14) if _u == 8 else (1, 5, 9)):  # lengths that no byte string has
        bad_text(_name, "A" * _n, "A" * _n + "=" * (-_n % _u))
for _name, _enc in ENC.items():
    for _k, _h in enumerate(("ff", "80", "c3", "61c328", "c080", "e282", "eda080", "f4908080", "f09f98", "616263fe")):
        assert not is_text(bytes.fromhex(_h)) and strict(_name, _enc(bytes.fromhex(_h))) is not None
        ERRORS.append((f"enc.{_name}_decode", [_enc(bytes.fromhex(_h))] + (["text"] if _k % 2 else []), "ENC"))
ERRORS += [("enc.base58_encode", _a, "LIMIT") for _a in (["00" * 4097, "hex"], ["ff" * 4097, "hex"], ["a" * 4097], ["é" * 2049], ["b" * 20000, "text"])]
ERRORS += [("enc.base58_decode", _a, "LIMIT") for _a in (["1" * 5601], ["1" * 5601, "hex"], ["z" * 5601, "hex"], ["2" * 20000, "hex"])]


# --- PROPERTIES (fixed seeds) ---
def round_trip(name, seed):
    def prop(run):
        rng, out = random.Random(seed), []
        for i in range(60):
            x = (bytes(rng.randrange(4)) + rng.randbytes(i if i < 40 else rng.randrange(40, 600))).hex()
            kind, text = run(f"enc.{name}_encode", [x, "hex"])
            back = run(f"enc.{name}_decode", [text, "hex"]) if kind == "ok" else None
            if back != ("ok", x):
                out.append(f"{x} -> {kind} {text!r} -> {back}")
        return out
    prop.__name__ = f"prop_{name}_round_trip"
    prop.__doc__ = f"{name}: decode(encode(x)) = x for random bytes, leading zero bytes included."
    return prop


PROPERTIES = [round_trip(_name, 22310 + _i) for _i, _name in enumerate(ENC)]

# The names are put together above; this is the list scripts/value_coverage.py reads.
assert {c[0] for c in CASES} == {
    "hash.md5", "hash.sha1", "hash.sha256", "hash.sha384",
    "hash.sha512", "hash.sha3_256", "hash.sha3_512", "hash.blake2b",
    "hash.hmac", "hash.fnv1a", "enc.base16_encode", "enc.base16_decode",
    "enc.base32_encode", "enc.base32_decode", "enc.base58_encode", "enc.base58_decode",
    "enc.base64_encode", "enc.base64_decode", "enc.base64url_encode", "enc.base64url_decode",
    "enc.percent_encode", "enc.percent_decode",
}
