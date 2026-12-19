"""Theme v2.10 Data, networking and bits - data.* (21 visible ops), net.* (33 ops) and bit.* (11 ops).

Declared in src/registry.rs (data.transfer_seconds .. data.entropy_uniform, net.address_count ..
net.wildcard_from_prefix, bit.and .. bit.toggle; argument names there, no V15_SIGNATURES
overrides), summaries in V15_SUMMARIES of src/registry_v15.rs. Hidden (V15_HIDDEN) and not
covered: data.hamming_weight (alias of bit.popcount) and the 20 size conversions
data.bits_to_bytes .. data.bytes_to_tib (aliases of unit.data, outside these families; there
"KB" = 1000, "KiB" = 1024). data.convert is an alias name of unit.data, not a data.* op.
Implemented in src/data_ops.rs, src/networking.rs and src/radix.rs (bit.*), reached through
engine_v15 -> ... -> engine::dispatch_module; no fixes_* module touches these families. The only
v1.5 guard (src/guards_v15.rs) is data.compression_savings argument 1 (compressed) negative ->
DOMAIN, and it runs BEFORE the arity check ([10, -1, 5] is DOMAIN, not ARG).

References, never copied from the engine: Python ipaddress (IPv4Address / IPv4Network with
strict=False, num_addresses, netmask, hostmask, supernet, indexing) for every address result;
exact integer arithmetic modulo 2^64 for bit.*; Fraction for every rate / percent (converted
with a single correct rounding); mpmath at 50 digits for log2; zlib.adler32 and catalogue check
values for the checksums (Adler-32("Wikipedia") = 0x11E60398 and Fletcher-16 "abcde" = 0xC8F0,
"abcdef" = 0x2057, "abcdefgh" = 0x0627, the values of the Wikipedia Fletcher article; the
reference functions are asserted against them at import). Background: RFC 791 / RFC 815 (IPv4
fragmentation, offsets in 8-byte units), RFC 4632 (CIDR), RFC 3021 (/31 point-to-point),
RFC 1950 (Adler-32), J. G. Fletcher 1982 / RFC 1146 (Fletcher-16), IEC 80000-13 (bit, byte,
SI vs binary prefixes).

Conventions found in the code:
- Integer arguments (u64 bit operands, prefixes, offsets, byte counts of packets_needed /
  blocks_needed / ceil_div / fragment_count, address_space bits, parity / hamming / bit_length)
  go through serde_json as_u64: only a JSON integer 0 .. 2^64-1 is accepted. 5.0, -1, 2^64
  (parsed as a float), strings, bools and null are all TYPE, never DOMAIN. Byte arrays
  ("bytes[]", one array argument) take integers 0..255 only: 256, -1, 1.5 are TYPE.
- Real arguments (rates, sizes, times, percents) take any JSON number; results are doubles,
  NONFINITE on overflow.
- bit.*: unsigned 64-bit, bit 0 = least significant. shl is a logical shift that drops the bits
  shifted out (wrap modulo 2^64, no error), shr a logical zero-fill shift (no sign extension);
  shift or bit index >= 64 is DOMAIN. not is the 64-bit one's complement.
- Addresses are IPv4 ONLY, dotted quad as std::net::Ipv4Addr parses it: exactly four decimal
  octets 0..255, no leading zeros ("010.0.0.1" refused, as Python ipaddress does since 3.9.5),
  no whitespace, no IPv6 and no IPv4-mapped IPv6 ("::ffff:192.0.2.1"). A malformed address is
  the error code IP, a malformed CIDR string is CIDR, a non-contiguous netmask is MASK, a
  non-string is TYPE. CIDR strings are "a.b.c.d/p" with p 0..32 parsed as u8 (leading zeros
  "/024" accepted as Python does; a leading '+' is also accepted: KNOWN_DEFECT). Host bits set
  in a CIDR argument are ignored (strict=False semantics), e.g. contains("192.168.1.130/25", ..).
- /31 and /32 (RFC 3021): usable_host_count = 2 and 1; first_host / last_host return the
  network / broadcast address (for /32 both are the address itself); for p <= 30 they are
  network + 1 and broadcast - 1, usable = 2^(32-p) - 2. address_count includes network and
  broadcast (2^32 for /0). Prefix /0 gives mask 0.0.0.0 (no shift by 32).
- subnet_index = address >> (32 - p), counted from 0.0.0.0. nth_host is zero-based from the
  network address (offset 0 is the network address itself), DOMAIN if offset >= block size;
  host_offset is its inverse, DOMAIN if the address is outside the block. supernet allows
  new_prefix == prefix (returns the normalized block), DOMAIN if longer. subnet_count(a, b) =
  2^(b - a), DOMAIN if b < a.
- Byte order: ipv4_to_u32 / u32_to_ipv4 are big-endian (network order): "1.2.3.4" = 0x01020304.
- Rates: every *_per_sec / bits_per_second argument is BITS per second; sizes are BYTES (x 8).
  data.transfer_seconds = net.transfer_time = net.serialization_delay = bytes * 8 / bps;
  data.throughput_bps = bytes * 8 / s, data.throughput_Bps = bytes / s;
  net.bandwidth_delay_product = net.tcp_window_bytes = bps * rtt / 8 (bytes);
  net.packet_rate = bps / (bytes * 8); goodput = raw * payload / total.
- Percent argument ORDER differs between the twins: data.overhead_percent(payload, total) but
  net.overhead_percent(total, payload); both are (total - payload) / total x 100. The data.*
  percent / rate ops validate only the divisor (> 0): negative sizes and payload > total are
  accepted (KNOWN_DEFECTS); the net.* twins refuse them with DOMAIN.
- compression_savings may be negative (compressed > original = expansion); compression_ratio
  of an empty original is 0. utilization may exceed 100 (used > capacity is accepted).
- fragment_count: per-fragment data = floor((mtu - header) / 8) * 8 (fragment offsets are in
  8-byte units, RFC 791), count = ceil(payload / that); payload 0 gives 0; DOMAIN if
  mtu <= header or the per-fragment data rounds to 0. The header size is not range-checked
  (IPv4 20..60 is not enforced).
- bits_per_symbol = log2(levels) for any real levels >= 2 (non-integer levels accepted);
  entropy_uniform = log2(N) for any real N > 0 (N < 1 gives negative bits: KNOWN_DEFECT).
- Checksums over byte arrays: xor = XOR of all bytes (0 for empty); sum8 = sum mod 256; sum16 =
  sum of BYTES (not 16-bit words) mod 65536; fletcher16 = (sum2 << 8) | sum1 with both sums mod
  255, sum1 starting at 0 (empty -> 0); adler32 = (B << 16) | A, A starting at 1, mod 65521
  (empty -> 1), identical to zlib.adler32. No CRC, Luhn or Internet-checksum op exists in these
  families.
- address_space(N) = 2^N as an exact decimal string, N <= 4096 else LIMIT. The byte-array LIMIT
  in data_ops.rs (1,000,000 elements) is unreachable: the server's request limit (200,000 JSON
  nodes) answers LIMIT first.

Tolerances (judgement): integer, boolean and string results exact. A rate that is one exact
power-of-two scaling and one division is correctly rounded by the engine: 1 ulp. Formulas with
two or three roundings ((a - b) / c x 100, raw x p / t, u / c x 100): 4 ulps of the result.
log2: 2 ulps.

Error contract: arity first (ARG), then each argument's type in order (TYPE, IP, CIDR), then
DOMAIN / DIV0 / LIMIT / MASK; NONFINITE when the double result overflows. The guard on
data.compression_savings precedes all of these.

KNOWN_DEFECTS at the end (not run): data.* rate / percent ops accept negative sizes and
payload > total that their net.* twins refuse; entropy_uniform below 1 symbol;
net.fragment_count u64 wrap-around for huge payloads; intermediate overflow of bytes x 8 and
bps x rtt / raw x payload before the division (NONFINITE or 0 for finite results);
cidr_normalize / supernet refuse IPv6 CIDR although their summaries are family-neutral; a '+'
sign accepted in a CIDR prefix.
"""
from __future__ import annotations

import ipaddress
import random
import zlib
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50

U = 2.0 ** -52
M64 = 2 ** 64 - 1
V4 = ipaddress.IPv4Address
N4 = ipaddress.IPv4Network

CASES = []
ERRORS = []


def add(op, args, want, tol=0):
    CASES.append((op, args, want, tol))


def addq(op, args, q, ulps=1):
    """Fraction (exact) reference, correctly rounded; tolerance `ulps` ulps of the result."""
    w = float(q)
    add(op, args, w, ulps * U * abs(w))


def F(x):
    return Fr(x)  # exact binary value of a double / int


def log2(x):
    return float(mpmath.log(mpmath.mpf(x), 2))


def net(ip, p):
    return N4(f"{ip}/{p}", strict=False)


def cidr(s):
    return N4(s, strict=False)


def b(s):
    return list(s.encode("ascii"))


# ==========================================================================
# data.* - rates, percents, chunking
# ==========================================================================
for a in ([1e9, 1e9], [1500, 1e6], [0, 1], [1073741824, 100e6], [1, 3], [5e9, 1e10], [2.5, 0.1]):
    addq("data.transfer_seconds", a, F(a[0]) * 8 / F(a[1]))
for a in ([1e6, 1], [1500, 0.012], [0, 5], [125, 1e-3], [1, 3], [1073741824, 7.25]):
    addq("data.throughput_bps", a, F(a[0]) * 8 / F(a[1]))
for a in ([1e6, 2], [0, 1], [10, 3], [1500, 0.012], [1, 1e-300], [4096, 0.5]):
    addq("data.throughput_Bps", a, F(a[0]) / F(a[1]))
for a in ([100, 25], [0, 5], [1, 3], [10, 20], [1e6, 1], [1048576, 393216]):
    addq("data.compression_ratio", a, F(a[0]) / F(a[1]))
for a in ([100, 25], [100, 100], [100, 0], [10, 20], [3, 1], [1048576, 393216], [0.5, 0.1]):
    addq("data.compression_savings", a, (F(a[0]) - F(a[1])) / F(a[0]) * 100, 4)
for a in ([1460, 1500], [100, 100], [0, 100], [1, 3], [1500, 1538], [0.25, 0.5]):
    addq("data.overhead_percent", a, (F(a[1]) - F(a[0])) / F(a[1]) * 100, 4)
for a in ([1460, 1500], [100, 100], [0, 7], [1, 3], [1500, 1538], [0.1, 0.3]):
    addq("data.payload_efficiency", a, F(a[0]) / F(a[1]) * 100, 4)


def cdiv(a, d):
    return -(-a // d)


for op in ("data.packets_needed", "data.blocks_needed", "data.ceil_div"):
    for a in ([0, 1460], [1460, 1460], [1461, 1460], [M64, 1], [M64, 2], [10 ** 6, 1460], [M64, 4096],
              [7, 2], [6, 2], [5, 7], [M64, M64], [M64 - 1, M64], [1, M64]):
        add(op, a, cdiv(*a))

# ==========================================================================
# data.* - checksums
# ==========================================================================
def ref_xor(bs):
    r = 0
    for x in bs:
        r ^= x
    return r


def ref_sum8(bs):
    return sum(bs) % 256


def ref_sum16(bs):
    return sum(bs) % 65536


def ref_fletcher16(bs):
    s1 = s2 = 0
    for x in bs:
        s1 = (s1 + x) % 255
        s2 = (s2 + s1) % 255
    return (s2 << 8) | s1


def ref_adler32(bs):
    a, c = 1, 0
    for x in bs:
        a = (a + x) % 65521
        c = (c + a) % 65521
    return (c << 16) | a


# catalogue check values (Wikipedia "Fletcher's checksum" and "Adler-32")
assert ref_fletcher16(b("abcde")) == 0xC8F0
assert ref_fletcher16(b("abcdef")) == 0x2057
assert ref_fletcher16(b("abcdefgh")) == 0x0627
assert ref_adler32(b("Wikipedia")) == 0x11E60398 == zlib.adler32(b"Wikipedia")

_rng = random.Random(21001)
BYTE_SETS = [[], [0], [255], b("123456789"), b("abcde"), b("abcdef"), b("abcdefgh"), b("Wikipedia"),
             [1, 2, 4, 8, 16, 32, 64, 128], [255] * 300, [255] * 6000, [200, 100], [170],
             [_rng.randrange(256) for _ in range(1000)]]
for bs in BYTE_SETS:
    add("data.xor_checksum", [bs], ref_xor(bs))
    add("data.sum8_checksum", [bs], ref_sum8(bs))
    add("data.sum16_checksum", [bs], ref_sum16(bs))
    add("data.fletcher16", [bs], ref_fletcher16(bs))
    add("data.adler32", [bs], zlib.adler32(bytes(bs)))
# literal catalogue values as separate cases (not only through the reference functions)
add("data.fletcher16", [b("abcde")], 0xC8F0)
add("data.fletcher16", [b("abcdef")], 0x2057)
add("data.fletcher16", [b("abcdefgh")], 0x0627)
add("data.adler32", [b("Wikipedia")], 0x11E60398)
add("data.adler32", [[]], 1)

# ==========================================================================
# data.* - bits, parity, sizes, entropy
# ==========================================================================
INTS = [0, 1, 2, 3, 255, 256, 2 ** 63, 2 ** 63 - 1, M64, 0x5555555555555555, 12345678901234567890]
for x in INTS:
    pc = bin(x).count("1")
    add("data.parity_even", [x], pc % 2 == 0)
    add("data.parity_odd", [x], pc % 2 == 1)
    add("data.bit_length", [x], x.bit_length())
for a in ([0, 0], [0, M64], [0b1011101, 0b1001001], [1, 2], [2 ** 63, 0], [12345678901234567890, 9876543210987654321]):
    add("data.hamming_distance", a, bin(a[0] ^ a[1]).count("1"))
for n in (0, 1, 8, 32, 64, 128, 1000, 4096):
    add("data.address_space", [n], str(2 ** n))
for n in (1, 2, 256, 3, 10, 26, 1e6, 2 ** 64):
    add("data.entropy_uniform", [n], log2(n), 2 * U * abs(log2(n)))

# ==========================================================================
# net.* - addresses
# ==========================================================================
for p in (0, 1, 8, 16, 24, 30, 31, 32):
    add("net.address_count", [p], N4(f"0.0.0.0/{p}").num_addresses)
    add("net.usable_host_count", [p], N4(f"0.0.0.0/{p}").num_addresses - (2 if p <= 30 else 0))
    add("net.mask_from_prefix", [p], str(N4(f"0.0.0.0/{p}").netmask))
    add("net.wildcard_from_prefix", [p], str(N4(f"0.0.0.0/{p}").hostmask))


def ref_prefix_from_mask(s):
    m = int(V4(s))
    p = 32 - ((~m) & 0xFFFFFFFF).bit_length()
    return p if m == int(N4(f"0.0.0.0/{p}").netmask) else None


for s in ("0.0.0.0", "128.0.0.0", "255.0.0.0", "255.255.240.0", "255.255.255.0", "255.255.255.254",
          "255.255.255.255"):
    add("net.prefix_from_mask", [s], ref_prefix_from_mask(s))
for s in ("0.0.0.0", "255.255.255.255", "192.168.1.1", "10.0.0.1", "127.0.0.1", "1.2.3.4", "100.64.0.0"):
    add("net.ipv4_to_u32", [s], int(V4(s)))
for n in (0, 4294967295, 3232235777, 167772161, 16909060, 2 ** 31):
    add("net.u32_to_ipv4", [n], str(V4(n)))

IP_P = [("192.168.1.130", 25), ("10.1.2.3", 0), ("10.1.2.3", 32), ("10.1.2.3", 31), ("10.1.2.2", 31),
        ("10.1.2.3", 30), ("172.16.5.4", 12), ("255.255.255.255", 1), ("0.0.0.0", 24), ("192.0.2.77", 28)]


def first_host(n):
    return n.network_address if n.prefixlen >= 31 else n.network_address + 1


def last_host(n):
    return n.broadcast_address if n.prefixlen >= 31 else n.broadcast_address - 1


for ip, p in IP_P:
    n = net(ip, p)
    add("net.network", [ip, p], str(n.network_address))
    add("net.broadcast", [ip, p], str(n.broadcast_address))
    add("net.first_host", [ip, p], str(first_host(n)))
    add("net.last_host", [ip, p], str(last_host(n)))
    add("net.subnet_index", [ip, p], int(V4(ip)) // n.num_addresses)

for c, ip in (("10.0.0.0/8", "10.255.255.255"), ("10.0.0.0/8", "11.0.0.0"), ("0.0.0.0/0", "1.2.3.4"),
              ("192.168.1.5/32", "192.168.1.5"), ("192.168.1.5/32", "192.168.1.4"),
              ("192.168.1.130/25", "192.168.1.128"), ("10.0.0.0/31", "10.0.0.1"), ("10.0.0.0/31", "10.0.0.2"),
              ("172.16.0.0/12", "172.32.0.0")):
    add("net.contains", [c, ip], V4(ip) in cidr(c))
for a, bb, p in (("10.0.0.1", "10.0.0.254", 24), ("10.0.0.1", "10.0.1.1", 24), ("10.0.0.1", "10.0.1.1", 16),
                 ("1.2.3.4", "250.0.0.1", 0), ("1.1.1.1", "1.1.1.1", 32), ("1.1.1.1", "1.1.1.0", 32),
                 ("1.1.1.0", "1.1.1.1", 31)):
    add("net.same_subnet", [a, bb, p], net(a, p) == net(bb, p))
for s in ("10.1.2.3/24", "0.0.0.0/0", "1.2.3.4/0", "1.2.3.4/32", "192.168.1.131/31", "172.31.255.255/12",
          "10.1.2.3/024", "255.255.255.255/1"):
    add("net.cidr_normalize", [s], str(cidr(s)))
for c, i in (("10.0.0.0/24", 0), ("10.0.0.0/24", 255), ("10.0.0.77/24", 5), ("0.0.0.0/0", 4294967295),
             ("1.2.3.4/32", 0), ("192.168.0.0/16", 300), ("10.0.0.0/31", 1)):
    add("net.nth_host", [c, i], str(cidr(c)[i]))
for c, ip in (("10.0.0.0/24", "10.0.0.5"), ("0.0.0.0/0", "255.255.255.255"), ("1.2.3.4/32", "1.2.3.4"),
              ("192.168.0.0/16", "192.168.1.44"), ("10.0.0.99/24", "10.0.0.1"), ("10.0.0.0/31", "10.0.0.1")):
    add("net.host_offset", [c, ip], int(V4(ip)) - int(cidr(c).network_address))
for c, np_ in (("192.168.1.0/24", 16), ("192.168.1.0/24", 24), ("10.1.2.3/32", 0), ("172.16.5.0/24", 12),
               ("192.168.3.0/24", 23), ("10.1.2.3/32", 31)):
    add("net.supernet", [c, np_], str(cidr(c).supernet(new_prefix=np_)))
for a in ([24, 26], [24, 24], [0, 32], [16, 24], [8, 9], [31, 32]):
    add("net.subnet_count", a, 2 ** (a[1] - a[0]))


def ref_fragments(payload, mtu, header):
    per = (mtu - header) // 8 * 8
    return cdiv(payload, per)


for a in ([1480, 1500, 20], [1481, 1500, 20], [4000, 1500, 20], [0, 1500, 20], [65515, 1500, 20],
          [100, 576, 60], [1000, 30, 20], [1000, 47, 20], [M64 - 2000, 1500, 20], [1, 28, 20]):
    add("net.fragment_count", a, ref_fragments(*a))

# ==========================================================================
# net.* - rates and delays
# ==========================================================================
for a in ([1500, 20], [1500, 40], [1500, 1500], [9000, 52], [576.5, 20.25], [65535, 0]):
    addq("net.mtu_payload", a, F(a[0]) - F(a[1]))
for a in ([1500, 1460], [100, 100], [100, 0], [3, 1], [1538, 1500], [0.5, 0.25]):
    addq("net.overhead_percent", a, (F(a[0]) - F(a[1])) / F(a[0]) * 100, 4)
for op in ("net.serialization_delay", "net.transfer_time"):
    for a in ([1500, 1e9], [0, 1], [1500, 1e6], [64, 10e6], [1, 3], [1e9, 1e9], [1073741824, 1e8], [5e12, 1e10]):
        addq(op, a, F(a[0]) * 8 / F(a[1]))
for a in ([2e6, 2e8], [0, 3e8], [1000, 3], [40075016.686, 299792458], [1, 2e8]):
    addq("net.propagation_delay", a, F(a[0]) / F(a[1]))
for op in ("net.bandwidth_delay_product", "net.tcp_window_bytes"):
    for a in ([1e9, 0.1], [0, 1], [1e6, 0], [100e6, 0.08], [10e9, 0.25], [3, 1], [1e9, 0.035]):
        addq(op, a, F(a[0]) * F(a[1]) / 8, 2)
for a in ([1e9, 1500], [1e9, 64], [0, 100], [1e6, 1], [10e9, 84], [1, 3]):
    addq("net.packet_rate", a, F(a[0]) / (F(a[1]) * 8))
for a in ([1460, 1538, 1e9], [0, 100, 1e9], [100, 100, 5], [1, 3, 3], [1500, 1538, 10e9], [7, 7, 0]):
    addq("net.goodput", a, F(a[2]) * F(a[0]) / F(a[1]), 4)
for a in ([50, 100], [0, 1], [1, 3], [150, 100], [7.5e8, 1e9], [0.1, 0.3]):
    addq("net.utilization", a, F(a[0]) / F(a[1]) * 100, 4)
for a in ([2400, 4], [0, 4], [1e6, 0], [2.5e9, 1.5], [1e3, 6], [0.1, 3]):
    addq("net.bitrate_from_baud", a, F(a[0]) * F(a[1]))
for a in ([9600, 4], [0, 2], [1, 3], [1e9, 6], [100, 0.5]):
    addq("net.baud_from_bitrate", a, F(a[0]) / F(a[1]))
for n in (2, 4, 16, 64, 1024, 3, 2.5, 1e6):
    add("net.bits_per_symbol", [n], log2(n), 2 * U * abs(log2(n)))

# ==========================================================================
# bit.*
# ==========================================================================
PAIRS = [(0, 0), (M64, 0x0F0F), (0xF0F0, 0xFF00), (2 ** 63, 2 ** 63 - 1), (12345678901234567890, 9876543210987654321),
         (M64, M64)]
for x, y in PAIRS:
    add("bit.and", [x, y], x & y)
    add("bit.or", [x, y], x | y)
    add("bit.xor", [x, y], x ^ y)
for x in (0, M64, 1, 2 ** 63, 0x0F0F0F0F0F0F0F0F, 12345678901234567890):
    add("bit.not", [x], M64 ^ x)
    add("bit.popcount", [x], bin(x).count("1"))
for x, n in ((1, 0), (1, 63), (M64, 1), (3, 63), (0, 10), (0xFF, 8), (M64, 63), (12345678901234567890, 7)):
    add("bit.shl", [x, n], (x << n) & M64)
for x, n in ((2 ** 63, 63), (M64, 1), (1, 1), (0xFF00, 8), (12345678901234567890, 0), (M64, 63)):
    add("bit.shr", [x, n], x >> n)
for x, n in ((5, 0), (5, 1), (2 ** 63, 63), (M64, 63), (0, 0), (2 ** 63 - 1, 63)):
    add("bit.test", [x, n], bool((x >> n) & 1))
for x, n in ((0, 0), (0, 63), (5, 0), (5, 1), (M64, 10)):
    add("bit.set", [x, n], x | (1 << n))
for x, n in ((M64, 63), (5, 0), (4, 0), (1, 0), (2 ** 63, 63)):
    add("bit.clear", [x, n], x & ~(1 << n) & M64)
for x, n in ((0, 63), (5, 0), (4, 0), (M64, 0), (0, 5)):
    add("bit.toggle", [x, n], x ^ (1 << n))

# ==========================================================================
# ERRORS
# ==========================================================================
# kinds: f real number, u u64 integer, s IPv4 address string, c CIDR string, y byte array
SAMPLE = {
    "data.transfer_seconds": ([1500, 1e6], "ff"), "data.throughput_bps": ([1500, 1], "ff"),
    "data.throughput_Bps": ([1500, 1], "ff"), "data.compression_ratio": ([100, 25], "ff"),
    "data.compression_savings": ([100, 25], "ff"), "data.overhead_percent": ([1460, 1500], "ff"),
    "data.payload_efficiency": ([1460, 1500], "ff"), "data.packets_needed": ([3000, 1460], "uu"),
    "data.blocks_needed": ([5000, 4096], "uu"), "data.ceil_div": ([7, 2], "uu"),
    "data.xor_checksum": ([[1, 2, 3]], "y"), "data.sum8_checksum": ([[1, 2, 3]], "y"),
    "data.sum16_checksum": ([[1, 2, 3]], "y"), "data.fletcher16": ([[1, 2, 3]], "y"),
    "data.adler32": ([[1, 2, 3]], "y"), "data.parity_even": ([7], "u"), "data.parity_odd": ([7], "u"),
    "data.hamming_distance": ([7, 1], "uu"), "data.bit_length": ([7], "u"), "data.address_space": ([16], "u"),
    "data.entropy_uniform": ([8], "f"),
    "net.address_count": ([24], "u"), "net.bandwidth_delay_product": ([1e9, 0.1], "ff"),
    "net.baud_from_bitrate": ([9600, 4], "ff"), "net.bitrate_from_baud": ([2400, 4], "ff"),
    "net.bits_per_symbol": ([16], "f"), "net.broadcast": (["10.0.0.1", 24], "su"),
    "net.cidr_normalize": (["10.0.0.1/24"], "c"), "net.contains": (["10.0.0.0/8", "10.1.1.1"], "cs"),
    "net.first_host": (["10.0.0.1", 24], "su"), "net.fragment_count": ([4000, 1500, 20], "uuu"),
    "net.goodput": ([1460, 1538, 1e9], "fff"), "net.host_offset": (["10.0.0.0/24", "10.0.0.5"], "cs"),
    "net.ipv4_to_u32": (["10.0.0.1"], "s"), "net.last_host": (["10.0.0.1", 24], "su"),
    "net.mask_from_prefix": ([24], "u"), "net.mtu_payload": ([1500, 20], "ff"),
    "net.network": (["10.0.0.1", 24], "su"), "net.nth_host": (["10.0.0.0/24", 5], "cu"),
    "net.overhead_percent": ([1500, 1460], "ff"), "net.packet_rate": ([1e9, 1500], "ff"),
    "net.prefix_from_mask": (["255.255.255.0"], "s"), "net.propagation_delay": ([2e6, 2e8], "ff"),
    "net.same_subnet": (["10.0.0.1", "10.0.0.2", 24], "ssu"), "net.serialization_delay": ([1500, 1e9], "ff"),
    "net.subnet_count": ([24, 26], "uu"), "net.subnet_index": (["10.0.0.1", 8], "su"),
    "net.supernet": (["192.168.1.0/24", 16], "cu"), "net.tcp_window_bytes": ([1e9, 0.1], "ff"),
    "net.transfer_time": ([1500, 1e9], "ff"), "net.u32_to_ipv4": ([16909060], "u"),
    "net.usable_host_count": ([24], "u"), "net.utilization": ([50, 100], "ff"),
    "net.wildcard_from_prefix": ([24], "u"),
    "bit.and": ([12, 10], "uu"), "bit.or": ([12, 10], "uu"), "bit.xor": ([12, 10], "uu"), "bit.not": ([12], "u"),
    "bit.shl": ([12, 2], "uu"), "bit.shr": ([12, 2], "uu"), "bit.popcount": ([12], "u"), "bit.test": ([12, 2], "uu"),
    "bit.set": ([12, 0], "uu"), "bit.clear": ([12, 2], "uu"), "bit.toggle": ([12, 2], "uu"),
}
WRONG = {
    "f": ["1", True, False, None, [1], {"x": 1}],
    "u": ["1", True, None, [1], 1.5, 5.0, -1, 2 ** 64, 1e3],
    "s": [1, True, None, ["10.0.0.1"], 167772161],
    "c": [1, True, None, ["10.0.0.0/8"]],
    "y": ["abc", 5, True, None, [[1, 2]], [1, "a"], [1.5], [-1], [256], [True], [None], [1, 2.0]],
}
BAD_IP = ["", "1.2.3", "256.1.1.1", "1.2.3.4.5", "01.2.3.4", " 1.2.3.4", "1.2.3.4 ", "1.2.3.4/24", "::1",
          "::ffff:192.0.2.1", "a.b.c.d", "1.2.3.-4", "0x7f.0.0.1"]
BAD_CIDR = ["", "10.0.0.0", "10.0.0.0/", "10.0.0.0/33", "10.0.0.0/256", "10.0.0.0/24/1", "10.0.0/24",
            "10.0.0.0/-1", "10.0.0.0/ 24", "10.0.0.0 /24", "300.0.0.0/8", "10.0.0.0/2a", "010.0.0.0/8"]
BAD_CIDR_V6 = ["::/0", "2001:db8::/32", "::ffff:10.0.0.0/104"]
for op, (a, kinds) in SAMPLE.items():
    n = len(a)
    ERRORS += [(op, [], "ARG"), (op, a + [a[-1]], "ARG")]
    if n > 1:
        ERRORS.append((op, a[:-1], "ARG"))
    for i, k in enumerate(kinds):
        for w in WRONG[k]:
            ERRORS.append((op, a[:i] + [w] + a[i + 1:], "TYPE"))
        if k == "s":
            ERRORS += [(op, a[:i] + [s] + a[i + 1:], "IP") for s in BAD_IP]
        if k == "c":
            bad = BAD_CIDR + ([] if op in ("net.cidr_normalize", "net.supernet") else BAD_CIDR_V6)
            ERRORS += [(op, a[:i] + [s] + a[i + 1:], "CIDR") for s in bad]
    if kinds.endswith("u") and op.startswith("net.") and op not in ("net.nth_host", "net.fragment_count",
                                                                    "net.u32_to_ipv4"):
        ERRORS += [(op, a[:-1] + [33], "DOMAIN"), (op, a[:-1] + [255], "DOMAIN"), (op, a[:-1] + [M64], "DOMAIN")]

ERRORS += [(op, [3, 0], "DIV0") for op in ("data.packets_needed", "data.blocks_needed", "data.ceil_div")]
ERRORS += [(op, [0, 0], "DIV0") for op in ("data.packets_needed", "data.blocks_needed", "data.ceil_div")]
DOMAIN = [
    ("data.transfer_seconds", [[1500, 0], [1500, -1e6], [0, -0.0]]),
    ("data.throughput_bps", [[1500, 0], [1500, -1]]),
    ("data.throughput_Bps", [[1500, 0], [1500, -1]]),
    ("data.compression_ratio", [[100, 0], [100, -25]]),
    ("data.compression_savings", [[0, 25], [-100, 25], [100, -1], [0, -1], [100, -1, 5], [100, -1e-300]]),
    ("data.overhead_percent", [[10, 0], [10, -100]]),
    ("data.payload_efficiency", [[10, 0], [10, -100]]),
    ("data.entropy_uniform", [[0], [-1], [-0.0]]),
    ("net.u32_to_ipv4", [[4294967296], [M64]]),
    ("net.subnet_count", [[26, 24], [32, 0], [24, 33], [33, 33]]),
    ("net.nth_host", [["10.0.0.0/24", 256], ["10.0.0.0/32", 1], ["10.0.0.0/31", 2], ["0.0.0.0/0", 4294967296],
                      ["10.0.0.0/24", M64]]),
    ("net.host_offset", [["10.0.0.0/24", "10.0.1.0"], ["10.0.0.0/24", "9.255.255.255"], ["1.2.3.4/32", "1.2.3.5"]]),
    ("net.supernet", [["192.168.1.0/24", 25], ["10.0.0.0/0", 1], ["10.0.0.0/8", 33]]),
    ("net.fragment_count", [[100, 20, 20], [100, 19, 20], [100, 27, 20], [0, 20, 20], [100, 0, 0]]),
    ("net.serialization_delay", [[1500, 0], [1500, -1], [-1, 1e9]]),
    ("net.transfer_time", [[1500, 0], [1500, -1], [-1, 1e9]]),
    ("net.propagation_delay", [[-1, 2e8], [1, 0], [1, -2e8]]),
    ("net.bandwidth_delay_product", [[-1, 0.1], [1e9, -0.1]]),
    ("net.tcp_window_bytes", [[-1, 0.1], [1e9, -0.1]]),
    ("net.packet_rate", [[-1, 1500], [1e9, 0], [1e9, -1500]]),
    ("net.goodput", [[-1, 1538, 1e9], [1460, 0, 1e9], [1460, -1538, 1e9], [1539, 1538, 1e9], [1460, 1538, -1]]),
    ("net.utilization", [[-1, 100], [50, 0], [50, -100]]),
    ("net.bitrate_from_baud", [[-1, 4], [2400, -4]]),
    ("net.baud_from_bitrate", [[-1, 4], [9600, 0], [9600, -4]]),
    ("net.bits_per_symbol", [[1.999], [1], [0], [-4]]),
    ("net.mtu_payload", [[0, 0], [-1500, 20], [1500, -20], [1500, 1501]]),
    ("net.overhead_percent", [[0, 0], [-1500, 1460], [1500, -1], [1500, 1501]]),
    ("bit.shl", [[1, 64], [1, 65], [1, M64]]),
    ("bit.shr", [[1, 64], [1, 1000]]),
    ("bit.test", [[1, 64], [1, M64]]),
    ("bit.set", [[1, 64]]),
    ("bit.clear", [[1, 64]]),
    ("bit.toggle", [[1, 64], [0, 100]]),
]
for op, lst in DOMAIN:
    ERRORS += [(op, a, "DOMAIN") for a in lst]
ERRORS += [
    # non-contiguous netmasks
    ("net.prefix_from_mask", ["255.0.255.0"], "MASK"),
    ("net.prefix_from_mask", ["0.0.0.255"], "MASK"),          # a wildcard is not a netmask
    ("net.prefix_from_mask", ["255.255.255.253"], "MASK"),
    ("net.prefix_from_mask", ["1.0.0.0"], "MASK"),
    ("net.prefix_from_mask", ["127.255.255.255"], "MASK"),
    # LIMIT
    ("data.address_space", [4097], "LIMIT"),
    ("data.address_space", [10 ** 6], "LIMIT"),
    ("data.address_space", [M64], "LIMIT"),
    ("data.xor_checksum", [[0] * 200_001], "LIMIT"),           # server request limit (200,000 nodes)
    # true overflow of the result
    ("data.transfer_seconds", [1e300, 1e-10], "NONFINITE"),
    ("data.throughput_Bps", [1e308, 0.5], "NONFINITE"),
    ("data.compression_ratio", [1e308, 1e-10], "NONFINITE"),
    ("data.payload_efficiency", [1e308, 1e-300], "DOMAIN"),  # payload > total, DOMAIN since v2.10 (was NONFINITE)
    ("net.bitrate_from_baud", [1e308, 10], "NONFINITE"),
    ("net.baud_from_bitrate", [1e308, 1e-10], "NONFINITE"),
    ("net.propagation_delay", [1e308, 1e-10], "NONFINITE"),
    ("net.utilization", [1e308, 1e-300], "NONFINITE"),
    ("net.transfer_time", [1e300, 1e-10], "NONFINITE"),
]


# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _close(a, b, r=4 * U):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= r * max(abs(a), abs(b))


def _rand_ip(rng):
    return str(V4(rng.getrandbits(32)))


def prop_cidr_consistency(run):
    """For random (address, prefix): network / broadcast / first / last host, address and usable
    counts, subnet_index, cidr_normalize agree with ipaddress; the block contains its network,
    broadcast and the address, not the addresses just outside; host_offset and nth_host are
    inverse; broadcast - network + 1 = address_count; subnet_index * count = network."""
    rng, out = random.Random(21002), []
    for k in range(60):
        ip = _rand_ip(rng)
        p = k % 33 if k < 33 else rng.randint(0, 32)
        n = net(ip, p)
        c = f"{ip}/{p}"
        nw, bc = _ok(run, "net.network", [ip, p]), _ok(run, "net.broadcast", [ip, p])
        if nw != str(n.network_address) or bc != str(n.broadcast_address):
            out.append(f"network/broadcast {c}: {nw}, {bc}")
            continue
        if _ok(run, "net.first_host", [ip, p]) != str(first_host(n)) or \
                _ok(run, "net.last_host", [ip, p]) != str(last_host(n)):
            out.append(f"first/last host {c}")
        cnt = _ok(run, "net.address_count", [p])
        if cnt != n.num_addresses or int(V4(bc)) - int(V4(nw)) + 1 != cnt:
            out.append(f"address_count {p}: {cnt}")
        if _ok(run, "net.subnet_index", [ip, p]) * n.num_addresses != int(n.network_address):
            out.append(f"subnet_index {c}")
        norm = _ok(run, "net.cidr_normalize", [c])
        if norm != str(n):
            out.append(f"cidr_normalize {c}: {norm}")
        for probe in (ip, nw, bc):
            if _ok(run, "net.contains", [c, probe]) is not True:
                out.append(f"{c} does not contain {probe}")
        for outside in (int(n.network_address) - 1, int(n.broadcast_address) + 1):
            if 0 <= outside <= 0xFFFFFFFF:
                o = str(V4(outside))
                if _ok(run, "net.contains", [c, o]) is not False or \
                        _ok(run, "net.same_subnet", [ip, o, p]) is not False:
                    out.append(f"{c} contains outside {o}")
        off = _ok(run, "net.host_offset", [c, ip])
        if off != int(V4(ip)) - int(n.network_address) or _ok(run, "net.nth_host", [c, off]) != ip:
            out.append(f"host_offset / nth_host {c}: {off}")
        if p > 0:
            sp = _ok(run, "net.supernet", [c, p - 1])
            if sp != str(n.supernet()) or _ok(run, "net.contains", [sp, ip]) is not True:
                out.append(f"supernet {c}: {sp}")
    return out


def prop_address_round_trip(run):
    """u32 -> dotted -> u32 is the identity and matches ipaddress (big-endian) for random and edge
    values; dotted -> u32 -> dotted likewise."""
    rng, out = random.Random(21003), []
    vals = [0, 1, 255, 256, 2 ** 24, 2 ** 31, 2 ** 32 - 1] + [rng.getrandbits(32) for _ in range(40)]
    for v in vals:
        s = _ok(run, "net.u32_to_ipv4", [v])
        if s != str(V4(v)) or _ok(run, "net.ipv4_to_u32", [s]) != v:
            out.append(f"round trip {v}: {s}")
    return out


def prop_mask_laws(run):
    """For every prefix 0..32: prefix_from_mask(mask_from_prefix(p)) = p, mask and wildcard are
    bitwise complements, address_count = wildcard + 1, subnet_count(p, 32) = address_count;
    random non-contiguous masks are MASK."""
    rng, out = random.Random(21004), []
    for p in range(33):
        m = _ok(run, "net.mask_from_prefix", [p])
        w = _ok(run, "net.wildcard_from_prefix", [p])
        if not isinstance(m, str) or not isinstance(w, str):
            out.append(f"prefix {p}: {m}, {w}")
            continue
        if _ok(run, "net.prefix_from_mask", [m]) != p:
            out.append(f"prefix_from_mask(mask_from_prefix({p}))")
        if int(V4(m)) ^ int(V4(w)) != 0xFFFFFFFF or _ok(run, "net.address_count", [p]) != int(V4(w)) + 1:
            out.append(f"mask / wildcard / count {p}: {m} {w}")
        if _ok(run, "net.subnet_count", [p, 32]) != 2 ** (32 - p):
            out.append(f"subnet_count({p}, 32)")
    for _ in range(30):
        v = rng.getrandbits(32)
        s = str(V4(v))
        want = ref_prefix_from_mask(s)
        got = _ok(run, "net.prefix_from_mask", [s])
        if got != (want if want is not None else ("ERR", "MASK")):
            out.append(f"prefix_from_mask {s}: {got}")
    return out


def prop_subnet_split(run):
    """subnet_count(a, b) equals the number of ipaddress subnets of an /a at /b (small
    differences), and every such subnet's supernet at /a is the original block."""
    rng, out = random.Random(21005), []
    for _ in range(20):
        a = rng.randint(16, 30)
        bb = min(32, a + rng.randint(0, 4))
        base = net(_rand_ip(rng), a)
        subs = list(base.subnets(new_prefix=bb))
        if _ok(run, "net.subnet_count", [a, bb]) != len(subs):
            out.append(f"subnet_count({a}, {bb})")
        s = rng.choice(subs)
        if _ok(run, "net.supernet", [str(s), a]) != str(base):
            out.append(f"supernet({s}, {a}) != {base}")
    return out


def prop_checksums(run):
    """Random byte arrays: every checksum equals its reference (adler32 = zlib.adler32); XOR
    checksum is linear over concatenation, sum8 / sum16 are additive mod 2^8 / 2^16; appending
    255 (= 0 mod 255) leaves the Fletcher-16 low sum unchanged."""
    rng, out = random.Random(21006), []
    for k in range(25):
        x = [rng.randrange(256) for _ in range(rng.randint(0, 400))]
        y = [rng.randrange(256) for _ in range(rng.randint(0, 400))]
        xs = {op: _ok(run, op, [x]) for op in ("data.xor_checksum", "data.sum8_checksum", "data.sum16_checksum",
                                                  "data.fletcher16", "data.adler32")}
        ys = {op: _ok(run, op, [y]) for op in ("data.xor_checksum", "data.sum8_checksum", "data.sum16_checksum")}
        xy = {op: _ok(run, op, [x + y]) for op in ("data.xor_checksum", "data.sum8_checksum", "data.sum16_checksum")}
        if xs["data.xor_checksum"] != ref_xor(x) or xs["data.sum8_checksum"] != ref_sum8(x) or \
                xs["data.sum16_checksum"] != ref_sum16(x) or xs["data.fletcher16"] != ref_fletcher16(x) or \
                xs["data.adler32"] != zlib.adler32(bytes(x)):
            out.append(f"reference mismatch, case {k}")
        if xy["data.xor_checksum"] != xs["data.xor_checksum"] ^ ys["data.xor_checksum"]:
            out.append(f"xor linearity, case {k}")
        if xy["data.sum8_checksum"] != (xs["data.sum8_checksum"] + ys["data.sum8_checksum"]) % 256:
            out.append(f"sum8 additivity, case {k}")
        if xy["data.sum16_checksum"] != (xs["data.sum16_checksum"] + ys["data.sum16_checksum"]) % 65536:
            out.append(f"sum16 additivity, case {k}")
        f2 = _ok(run, "data.fletcher16", [x + [255]])
        if isinstance(f2, int) and (f2 & 0xFF) != (xs["data.fletcher16"] & 0xFF):
            out.append(f"fletcher16 low sum changed by a 255 byte, case {k}")
    return out


def prop_bits(run):
    """Random u64 pairs: bit.* agree with Python modulo 2^64; De Morgan (not(a and b) = not a or
    not b); popcount(a) + popcount(b) = popcount(a and b) + popcount(a or b); hamming_distance =
    popcount(xor); parity_even = not parity_odd = popcount even; bit_length = int.bit_length;
    toggle twice is the identity; set / clear then test; shl then shr recovers the low bits."""
    rng, out = random.Random(21007), []
    for k in range(40):
        x, y = rng.getrandbits(64), rng.getrandbits(rng.choice((1, 8, 32, 64)))
        n = rng.randrange(64)
        r = {op: _ok(run, op, [x, y]) for op in ("bit.and", "bit.or", "bit.xor", "data.hamming_distance")}
        if (r["bit.and"], r["bit.or"], r["bit.xor"]) != (x & y, x | y, x ^ y):
            out.append(f"and/or/xor {x} {y}")
            continue
        nx, ny = _ok(run, "bit.not", [x]), _ok(run, "bit.not", [y])
        if _ok(run, "bit.not", [r["bit.and"]]) != _ok(run, "bit.or", [nx, ny]):
            out.append(f"De Morgan {x} {y}")
        pc = lambda v: _ok(run, "bit.popcount", [v])
        if pc(x) + pc(y) != pc(r["bit.and"]) + pc(r["bit.or"]) or r["data.hamming_distance"] != pc(r["bit.xor"]):
            out.append(f"popcount laws {x} {y}")
        pe, po = _ok(run, "data.parity_even", [x]), _ok(run, "data.parity_odd", [x])
        if pe is po or pe != (bin(x).count("1") % 2 == 0) or _ok(run, "data.bit_length", [y]) != y.bit_length():
            out.append(f"parity / bit_length {x} {y}")
        t1 = _ok(run, "bit.toggle", [x, n])
        if _ok(run, "bit.toggle", [t1, n]) != x or _ok(run, "bit.test", [_ok(run, "bit.set", [x, n]), n]) is not True \
                or _ok(run, "bit.test", [_ok(run, "bit.clear", [x, n]), n]) is not False:
            out.append(f"toggle/set/clear/test {x} bit {n}")
        sh = _ok(run, "bit.shl", [x, n])
        if sh != (x << n) & M64 or _ok(run, "bit.shr", [sh, n]) != x & (M64 >> n) or \
                _ok(run, "bit.shr", [x, n]) != x >> n:
            out.append(f"shl/shr {x} by {n}")
    return out


def prop_chunking(run):
    """packets_needed = blocks_needed = ceil_div = ceil(a / b) exactly over the whole u64 range;
    (q - 1) b < a <= q b."""
    rng, out = random.Random(21008), []
    for _ in range(40):
        a = rng.getrandbits(rng.choice((8, 32, 64)))
        d = rng.getrandbits(rng.choice((4, 16, 64))) or 1
        got = {op: _ok(run, op, [a, d]) for op in ("data.packets_needed", "data.blocks_needed", "data.ceil_div")}
        q = cdiv(a, d)
        if set(got.values()) != {q} or not ((q - 1) * d < a <= q * d or a == q == 0):
            out.append(f"ceil div {a} / {d}: {got}")
    return out


def prop_rate_consistency(run):
    """Twins agree (data.transfer_seconds = net.transfer_time = net.serialization_delay;
    net.bandwidth_delay_product = net.tcp_window_bytes; data.overhead_percent(p, t) =
    net.overhead_percent(t, p)); throughput_bps(bytes, transfer_seconds(bytes, r)) = r;
    throughput_bps = 8 throughput_Bps; overhead + payload_efficiency = 100;
    baud_from_bitrate(bitrate_from_baud(b, s), s) = b; packet_rate x packet bits = bps; each
    within a few ulps; values compared with the Fraction references."""
    rng, out = random.Random(21009), []
    for _ in range(30):
        size = float(rng.randint(1, 10 ** 12))
        rate = rng.choice((1e6, 1e8, 1e9, 2.5e9, 1e10)) * rng.uniform(0.5, 2)
        rtt = rng.uniform(1e-4, 0.5)
        t = _ok(run, "data.transfer_seconds", [size, rate])
        if t != _ok(run, "net.transfer_time", [size, rate]) or t != _ok(run, "net.serialization_delay", [size, rate]) \
                or t != float(F(size) * 8 / F(rate)):
            out.append(f"transfer time {size} {rate}: {t}")
            continue
        if not _close(_ok(run, "data.throughput_bps", [size, t]), rate):
            out.append(f"throughput_bps inverse {size} {rate}")
        if not _close(_ok(run, "data.throughput_bps", [size, rtt]), 8 * _ok(run, "data.throughput_Bps", [size, rtt]), 2 * U):
            out.append(f"bps = 8 Bps {size} {rtt}")
        bdp = _ok(run, "net.bandwidth_delay_product", [rate, rtt])
        if bdp != _ok(run, "net.tcp_window_bytes", [rate, rtt]) or not _close(bdp, float(F(rate) * F(rtt) / 8), 2 * U):
            out.append(f"bdp {rate} {rtt}: {bdp}")
        total = float(rng.randint(64, 9000))
        pay = float(rng.randint(0, int(total)))
        o1, o2 = _ok(run, "data.overhead_percent", [pay, total]), _ok(run, "net.overhead_percent", [total, pay])
        eff = _ok(run, "data.payload_efficiency", [pay, total])
        if not _close(o1, o2) or not (_close(o1 + eff, 100.0, 8 * U)):
            out.append(f"overhead / efficiency {pay} {total}: {o1} {o2} {eff}")
        bps_sym = float(rng.randint(1, 12))
        baud = rng.uniform(1e3, 1e9)
        br = _ok(run, "net.bitrate_from_baud", [baud, bps_sym])
        if not _close(_ok(run, "net.baud_from_bitrate", [br, bps_sym]), baud, 2 * U):
            out.append(f"baud round trip {baud} {bps_sym}")
        pr = _ok(run, "net.packet_rate", [rate, total])
        if not _close(pr * total * 8, rate):
            out.append(f"packet_rate {rate} {total}")
        if not _close(_ok(run, "net.bits_per_symbol", [2 ** bps_sym]), bps_sym, 0) or \
                _ok(run, "data.entropy_uniform", [2 ** bps_sym]) != bps_sym:
            out.append(f"log2 of a power of two {bps_sym}")
    return out


def prop_fragments(run):
    """Random (payload, mtu, header): fragment_count = ceil(payload / per) with per =
    floor((mtu - header) / 8) * 8; the fragments carry the payload: (n - 1) per < payload <= n per;
    mtu_payload(mtu, header) = mtu - header >= per."""
    rng, out = random.Random(21010), []
    for _ in range(40):
        header = rng.choice((20, 24, 40, 60))
        mtu = rng.randint(header + 8, 9216)
        payload = rng.randint(0, 200000)
        per = (mtu - header) // 8 * 8
        n = _ok(run, "net.fragment_count", [payload, mtu, header])
        if n != cdiv(payload, per) or not ((n - 1) * per < payload <= n * per or payload == n == 0):
            out.append(f"fragment_count({payload}, {mtu}, {header}) = {n}")
        if _ok(run, "net.mtu_payload", [mtu, header]) != mtu - header:
            out.append(f"mtu_payload({mtu}, {header})")
    return out


PROPERTIES = [prop_cidr_consistency, prop_address_round_trip, prop_mask_laws, prop_subnet_split, prop_checksums,
              prop_bits, prop_chunking, prop_rate_consistency, prop_fragments]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================
DOMAIN_ERR = ("err", "DOMAIN")
# Found by this file, fixed in v2.10 and now checked by verify/themes/data_fixes.py.
# Kept as the record.
FIXED_IN_V2_10 = [
    # --- data.* twins validate less than net.* ------------------------------------------------------
    ("data.transfer_seconds", [-100, 8], ("ok", -100.0), DOMAIN_ERR,
     "data_ops.rs checks only positive(bits_per_second); a negative byte count gives a negative time. "
     "Its twin net.transfer_time (and net.serialization_delay) refuses bytes < 0 with DOMAIN. Fix: nonneg(v[0])."),
    ("data.throughput_bps", [-100, 2], ("ok", -400.0), DOMAIN_ERR,
     "data_ops.rs: negative bytes transferred accepted (only seconds > 0 is checked). Fix: nonneg(v[0])."),
    ("data.throughput_Bps", [-100, 2], ("ok", -50.0), DOMAIN_ERR,
     "data_ops.rs: same as throughput_bps."),
    ("data.compression_ratio", [-100, 2], ("ok", -50.0), DOMAIN_ERR,
     "data_ops.rs: only compressed > 0 is checked; a negative original size gives a negative ratio "
     "(compression_savings refuses original <= 0). Fix: nonneg(v[0])."),
    ("data.overhead_percent", [150, 100], ("ok", -50.0), DOMAIN_ERR,
     "data_ops.rs: payload > total accepted (negative overhead); net.overhead_percent(total=100, payload=150) "
     "is DOMAIN. Fix: refuse payload < 0 or payload > total, as net.overhead_percent does."),
    ("data.overhead_percent", [-10, 100], ("ok", 110.00000000000001), DOMAIN_ERR,
     "data_ops.rs: negative payload accepted (overhead above 100 %); net.overhead_percent refuses it."),
    ("data.payload_efficiency", [150, 100], ("ok", 150.0), DOMAIN_ERR,
     "data_ops.rs: payload > total gives an efficiency above 100 %; same missing check as overhead_percent."),
    ("data.payload_efficiency", [-10, 100], ("ok", -10.0), DOMAIN_ERR,
     "data_ops.rs: negative payload accepted."),
    ("data.entropy_uniform", [0.5], ("ok", -1.0), DOMAIN_ERR,
     "data_ops.rs: positive(N) admits 0 < N < 1 symbols, giving negative entropy (log2 0.25 = -2 as well); "
     "Shannon entropy is >= 0 and a uniform distribution needs N >= 1 symbols. net.bits_per_symbol refuses "
     "levels < 2 for the same log2. Fix: refuse N < 1."),
    # --- u64 wrap-around -------------------------------------------------------------------------------
    ("net.fragment_count", [M64, 1500, 20], ("ok", 0), cdiv(M64, 1480),
     "networking.rs fragment_count: (payload + frag_payload - 1) / frag_payload overflows u64 for payload > "
     "2^64 - frag_payload (release build wraps: (2^64 - 1 + 1479) mod 2^64 = 1478, / 1480 = 0), so a huge "
     "payload needs 0 fragments. Fix: payload / per + (payload % per != 0) as data.ceil_div does "
     f"(correct {cdiv(M64, 1480)})."),
    # --- intermediate overflow before the division ----------------------------------------------------
    ("data.transfer_seconds", [1e308, 1e9], ("err", "NONFINITE"), float(F(1e308) * 8 / F(1e9)),
     "data_ops.rs: bytes * 8 overflows to inf before / bps (true 8e299 s). Fix: bytes / bps * 8 "
     "(or bytes * (8 / bps)); same in data.throughput_bps."),
    ("data.throughput_bps", [1e308, 1e9], ("err", "NONFINITE"), float(F(1e308) * 8 / F(1e9)),
     "data_ops.rs: bytes * 8 overflows before / seconds."),
    ("net.transfer_time", [1e308, 1e9], ("err", "NONFINITE"), float(F(1e308) * 8 / F(1e9)),
     "networking.rs: bytes * 8.0 / bps, same intermediate overflow; also net.serialization_delay."),
    ("net.serialization_delay", [1e308, 1e9], ("err", "NONFINITE"), float(F(1e308) * 8 / F(1e9)),
     "networking.rs: same as transfer_time."),
    ("net.bandwidth_delay_product", [1e308, 2], ("err", "NONFINITE"), 2.5e307,
     "networking.rs: bps * rtt overflows before / 8 (true 2.5e307 bytes). Fix: bps / 8 * rtt; same in "
     "net.tcp_window_bytes."),
    ("net.tcp_window_bytes", [1e308, 2], ("err", "NONFINITE"), 2.5e307,
     "networking.rs: same as bandwidth_delay_product."),
    ("net.goodput", [10, 20, 1e308], ("err", "NONFINITE"), 5e307,
     "networking.rs goodput: raw * payload overflows before / total (true 5e307 bit/s). Fix: raw * (payload / "
     "total), payload <= total so the ratio is <= 1."),
    ("net.packet_rate", [1e10, 1e308], ("ok", 0.0), float(F(1e10) / (F(1e308) * 8)),
     "networking.rs: bytes * 8.0 overflows to inf, so bps / inf = 0 for a positive finite true rate "
     "(1.25e-299). Fix: bps / 8 / bytes. Meaningless packet size, low severity."),
    # --- IPv6 ------------------------------------------------------------------------------------------
    ("net.cidr_normalize", ["2001:db8::1/32"], ("err", "CIDR"), str(ipaddress.ip_network("2001:db8::1/32", strict=False)),
     "networking.rs parse_cidr parses only Ipv4Addr. Every other net.* op names IPv4 in its arguments or "
     "summary, but cidr_normalize's summary ('normalize a CIDR string ... host bits cleared') is family-neutral "
     "and the IPv6 operation is identical (2001:db8::/32). ['::/0'] -> CIDR as well (correct '::/0'). "
     "Fix: parse IpAddr and mask 128-bit addresses, or state IPv4-only in the summary."),
    ("net.cidr_normalize", ["::/0"], ("err", "CIDR"), str(ipaddress.ip_network("::/0")),
     "As above: the IPv6 default route."),
    ("net.supernet", ["2001:db8:1::/48", 32], ("err", "CIDR"),
     str(ipaddress.ip_network("2001:db8:1::/48").supernet(new_prefix=32)),
     "networking.rs supernet: IPv4 only, while the summary ('supernet (route summarization) of a CIDR block') "
     "does not restrict the family; route summarization is routine for IPv6 (correct 2001:db8::/32)."),
    # --- lenient CIDR prefix parsing --------------------------------------------------------------------
    ("net.cidr_normalize", ["10.1.2.3/+24"], ("ok", "10.1.2.0/24"), ("err", "CIDR"),
     "networking.rs parse_cidr: the prefix is parsed with str::parse::<u8>, which accepts a leading '+'. "
     "RFC 4632 prefix lengths are decimal digits; Python ipaddress refuses '+24'. Same in net.contains, "
     "nth_host, host_offset, supernet (e.g. contains('10.0.0.0/+8', '10.1.1.1') = true). Low severity. "
     "Fix: require all ASCII digits."),
    ("net.contains", ["10.0.0.0/+8", "10.1.1.1"], ("ok", True), ("err", "CIDR"),
     "As above."),
]
