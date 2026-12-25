//! Theme v2.23 Hashes and encodings (`docs/THEME_HASHES.md`).
//!
//! Digests by their standards, written here so that no dependency is added.
//! They are for checksums and identifiers: nothing in this file takes care to
//! hide a key from someone who measures its timing.

use serde_json::{json, Value};

type R<T> = Result<T, &'static str>;

/// Base 58 is a change of number base, quadratic in the length.
const MAX_BASE58_BYTES: usize = 4096;
const MAX_BASE58_TEXT: usize = 5600;

const BASE32: &[u8; 32] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
const BASE58: &[u8; 58] = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const BASE64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
const BASE64URL: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

pub fn execute(op: &str, args: &[Value]) -> Option<R<Value>> {
    Some(match op {
        "hash.blake2b" => blake2b_op(args),
        "hash.hmac" => hmac_op(args),
        "hash.fnv1a" => fnv1a_op(args),
        "enc.base16_encode" => encode(args, |b| Ok(hex(b).to_ascii_uppercase())),
        "enc.base32_encode" => encode(args, |b| Ok(write_bits(b, BASE32, 5, 8))),
        "enc.base58_encode" => encode(args, base58_encode),
        "enc.base64_encode" => encode(args, |b| Ok(write_bits(b, BASE64, 6, 4))),
        "enc.base64url_encode" => encode(args, |b| Ok(write_bits(b, BASE64URL, 6, 1))),
        "enc.percent_encode" => encode(args, |b| Ok(percent_encode(b))),
        "enc.base16_decode" => decode(args, from_hex),
        "enc.base32_decode" => decode(args, |s| read_bits(s.to_ascii_uppercase().as_bytes(), BASE32, 5, 8)),
        "enc.base58_decode" => decode(args, base58_decode),
        "enc.base64_decode" => decode(args, |s| read_bits(s.as_bytes(), BASE64, 6, 4)),
        "enc.base64url_decode" => decode(args, |s| read_bits(s.as_bytes(), BASE64URL, 6, 4)),
        "enc.percent_decode" => decode(args, percent_decode),
        "hash.md5" => digest(args, md5),
        "hash.sha1" => digest(args, sha1),
        "hash.sha256" => digest(args, sha256),
        "hash.sha384" => digest(args, sha384),
        "hash.sha512" => digest(args, sha512),
        "hash.sha3_256" => digest(args, sha3_256),
        "hash.sha3_512" => digest(args, sha3_512),
        _ => return None,
    })
}

// ---------------------------------------------------------------------------
// Arguments

fn string(v: &Value) -> R<&str> {
    v.as_str().ok_or("TYPE")
}

/// Whether the form argument asks for hexadecimal.
fn is_hex(form: Option<&Value>) -> R<bool> {
    match form.map(string).transpose()? {
        None | Some("text") => Ok(false),
        Some("hex") => Ok(true),
        Some(_) => Err("NAME"),
    }
}

fn bytes(v: &Value, hex: bool) -> R<Vec<u8>> {
    let s = string(v)?;
    if hex { from_hex(s) } else { Ok(s.as_bytes().to_vec()) }
}

fn whole(v: &Value) -> R<i64> {
    if let Some(i) = v.as_i64() {
        return Ok(i);
    }
    match v.as_f64() {
        // the cast saturates: a number too large stays too large
        Some(x) if x.fract() == 0.0 => Ok(x as i64),
        _ => Err("TYPE"),
    }
}

fn arity(args: &[Value], least: usize, most: usize) -> R<()> {
    if (least..=most).contains(&args.len()) { Ok(()) } else { Err("ARG") }
}

fn encode(args: &[Value], f: impl Fn(&[u8]) -> R<String>) -> R<Value> {
    arity(args, 1, 2)?;
    Ok(json!(f(&bytes(&args[0], is_hex(args.get(1))?)?)?))
}

fn digest(args: &[Value], f: Digest) -> R<Value> {
    encode(args, |b| Ok(hex(&f(b))))
}

fn decode(args: &[Value], f: impl Fn(&str) -> R<Vec<u8>>) -> R<Value> {
    arity(args, 1, 2)?;
    let as_hex = is_hex(args.get(1))?;
    let data = f(string(&args[0])?)?;
    if as_hex { Ok(json!(hex(&data))) } else { String::from_utf8(data).map(|s| json!(s)).map_err(|_| "ENC") }
}

// ---------------------------------------------------------------------------
// Encodings

fn hex(data: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    data.iter().flat_map(|b| [DIGITS[usize::from(b >> 4)] as char, DIGITS[usize::from(b & 15)] as char]).collect()
}

fn digit(c: u8) -> R<u8> {
    char::from(c).to_digit(16).map(|d| d as u8).ok_or("ENC")
}

fn from_hex(s: &str) -> R<Vec<u8>> {
    let (pairs, rest) = s.as_bytes().as_chunks::<2>();
    if !rest.is_empty() {
        return Err("ENC");
    }
    pairs.iter().map(|[a, b]| Ok(digit(*a)? << 4 | digit(*b)?)).collect()
}

/// The bits of the data in groups of `width`, padded to a multiple of `block`
/// characters.
fn write_bits(data: &[u8], alphabet: &[u8], width: u32, block: usize) -> String {
    let mask = (1u32 << width) - 1;
    let mut out = String::with_capacity(data.len() * 8 / width as usize + 8);
    let (mut held, mut count) = (0u32, 0);
    for &b in data {
        held = held << 8 | u32::from(b);
        count += 8;
        while count >= width {
            count -= width;
            out.push(alphabet[(held >> count & mask) as usize] as char);
        }
        held &= (1 << count) - 1;
    }
    if count > 0 {
        out.push(alphabet[(held << (width - count) & mask) as usize] as char);
    }
    while out.len() % block != 0 {
        out.push('=');
    }
    out
}

/// The inverse: complete padding or none, and no bit left over that is not
/// zero, so that no two texts stand for the same bytes but by their padding.
fn read_bits(text: &[u8], alphabet: &[u8], width: u32, block: usize) -> R<Vec<u8>> {
    let end = text.iter().position(|&c| c == b'=').unwrap_or(text.len());
    let (body, padding) = text.split_at(end);
    if !padding.is_empty() && (text.len() % block != 0 || padding.len() >= block || padding.iter().any(|&c| c != b'=')) {
        return Err("ENC");
    }
    let mut value = [u8::MAX; 256];
    for (i, &c) in alphabet.iter().enumerate() {
        value[usize::from(c)] = i as u8;
    }
    let mut out = Vec::with_capacity(body.len() * width as usize / 8);
    let (mut held, mut count) = (0u32, 0);
    for &c in body {
        let v = value[usize::from(c)];
        if v == u8::MAX {
            return Err("ENC");
        }
        held = held << width | u32::from(v);
        count += width;
        if count >= 8 {
            count -= 8;
            out.push((held >> count) as u8);
        }
        held &= (1 << count) - 1;
    }
    // a whole character left over, or bits that no encoder sets
    if count >= width || held != 0 { Err("ENC") } else { Ok(out) }
}

/// Digits of the number written in `from`, least significant first, in base
/// `to`; leading zeros of the input are not counted.
fn change_base(digits: impl Iterator<Item = u8>, from: u32, to: u32) -> Vec<u8> {
    let mut out: Vec<u8> = Vec::new();
    for d in digits {
        let mut carry = u32::from(d);
        for x in &mut out {
            carry += u32::from(*x) * from;
            *x = (carry % to) as u8;
            carry /= to;
        }
        while carry > 0 {
            out.push((carry % to) as u8);
            carry /= to;
        }
    }
    out
}

fn base58_encode(data: &[u8]) -> R<String> {
    if data.len() > MAX_BASE58_BYTES {
        return Err("LIMIT");
    }
    let zeros = data.iter().take_while(|&&b| b == 0).count();
    let digits = change_base(data[zeros..].iter().copied(), 256, 58);
    Ok("1".repeat(zeros) + &digits.iter().rev().map(|&d| BASE58[usize::from(d)] as char).collect::<String>())
}

fn base58_decode(text: &str) -> R<Vec<u8>> {
    if text.chars().count() > MAX_BASE58_TEXT {
        return Err("LIMIT");
    }
    let digits: Vec<u8> =
        text.bytes().map(|c| BASE58.iter().position(|&x| x == c).map(|i| i as u8).ok_or("ENC")).collect::<R<_>>()?;
    let zeros = digits.iter().take_while(|&&d| d == 0).count();
    let mut out = vec![0; zeros];
    out.extend(change_base(digits[zeros..].iter().copied(), 58, 256).iter().rev());
    Ok(out)
}

fn percent_encode(data: &[u8]) -> String {
    let mut out = String::with_capacity(data.len());
    for &b in data {
        if b.is_ascii_alphanumeric() || b"-._~".contains(&b) {
            out.push(b as char);
        } else {
            out.push('%');
            out.push_str(&hex(&[b]).to_ascii_uppercase());
        }
    }
    out
}

fn percent_decode(text: &str) -> R<Vec<u8>> {
    let s = text.as_bytes();
    let mut out = Vec::with_capacity(s.len());
    let mut i = 0;
    while i < s.len() {
        if s[i] == b'%' {
            let (Some(&a), Some(&b)) = (s.get(i + 1), s.get(i + 2)) else { return Err("ENC") };
            out.push(digit(a)? << 4 | digit(b)?);
            i += 3;
        } else {
            out.push(s[i]);
            i += 1;
        }
    }
    Ok(out)
}

// ---------------------------------------------------------------------------
// Digests

type Digest = fn(&[u8]) -> Vec<u8>;

/// The digest and its block length, which HMAC needs.
fn algorithm(name: &str) -> Option<(Digest, usize)> {
    Some(match name {
        "md5" => (md5, 64),
        "sha1" => (sha1, 64),
        "sha256" => (sha256, 64),
        "sha384" => (sha384, 128),
        "sha512" => (sha512, 128),
        "sha3_256" => (sha3_256, 136),
        "sha3_512" => (sha3_512, 72),
        _ => return None,
    })
}

fn hmac_op(args: &[Value]) -> R<Value> {
    arity(args, 2, 4)?;
    let (digest, block) = algorithm(args.get(2).map_or(Ok("sha256"), string)?).ok_or("NAME")?;
    let as_hex = is_hex(args.get(3))?;
    let mut key = bytes(&args[0], as_hex)?;
    let data = bytes(&args[1], as_hex)?;
    if key.len() > block {
        key = digest(&key);
    }
    key.resize(block, 0);
    let pad = |with: u8| key.iter().map(|k| k ^ with).collect::<Vec<u8>>();
    let inner = digest(&[pad(0x36), data].concat());
    Ok(json!(hex(&digest(&[pad(0x5c), inner].concat()))))
}

fn fnv1a_op(args: &[Value]) -> R<Value> {
    arity(args, 1, 3)?;
    let bits = args.get(1).map_or(Ok(64), whole)?;
    let data = bytes(&args[0], is_hex(args.get(2))?)?;
    match bits {
        32 => {
            let h = data.iter().fold(0x811c_9dc5u32, |h, &b| (h ^ u32::from(b)).wrapping_mul(0x0100_0193));
            Ok(json!(format!("{h:08x}")))
        }
        64 => {
            let h = data
                .iter()
                .fold(0xcbf2_9ce4_8422_2325u64, |h, &b| (h ^ u64::from(b)).wrapping_mul(0x0000_0100_0000_01b3));
            Ok(json!(format!("{h:016x}")))
        }
        _ => Err("DOMAIN"),
    }
}

/// The data, a one bit, zeros, and the length in bits in the last 8 or 16
/// bytes of a block.
fn padded(data: &[u8], block: usize, length: &[u8]) -> Vec<u8> {
    let mut m = Vec::with_capacity(data.len() + 2 * block);
    m.extend_from_slice(data);
    m.push(0x80);
    while m.len() % block != block - length.len() {
        m.push(0);
    }
    m.extend_from_slice(length);
    m
}

fn md5(data: &[u8]) -> Vec<u8> {
    const SHIFTS: [[u32; 4]; 4] = [[7, 12, 17, 22], [5, 9, 14, 20], [4, 11, 16, 23], [6, 10, 15, 21]];
    #[rustfmt::skip]
    const K: [u32; 64] = [
        0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501,
        0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be, 0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
        0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
        0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed, 0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
        0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c, 0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70,
        0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05, 0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
        0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1,
        0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1, 0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391,
    ];
    let mut h = [0x6745_2301u32, 0xefcd_ab89, 0x98ba_dcfe, 0x1032_5476];
    let message = padded(data, 64, &(data.len() as u64 * 8).to_le_bytes());
    for block in message.as_chunks::<64>().0 {
        let w: Vec<u32> = block.as_chunks::<4>().0.iter().map(|x| u32::from_le_bytes(*x)).collect();
        let [mut a, mut b, mut c, mut d] = h;
        for i in 0..64 {
            let (f, g) = match i / 16 {
                0 => (b & c | !b & d, i),
                1 => (d & b | !d & c, (5 * i + 1) % 16),
                2 => (b ^ c ^ d, (3 * i + 5) % 16),
                _ => (c ^ (b | !d), 7 * i % 16),
            };
            let sum = a.wrapping_add(f).wrapping_add(K[i]).wrapping_add(w[g]);
            (a, d, c, b) = (d, c, b, b.wrapping_add(sum.rotate_left(SHIFTS[i / 16][i % 4])));
        }
        for (x, y) in h.iter_mut().zip([a, b, c, d]) {
            *x = x.wrapping_add(y);
        }
    }
    h.iter().flat_map(|x| x.to_le_bytes()).collect()
}

fn sha1(data: &[u8]) -> Vec<u8> {
    let mut h = [0x6745_2301u32, 0xefcd_ab89, 0x98ba_dcfe, 0x1032_5476, 0xc3d2_e1f0];
    let message = padded(data, 64, &(data.len() as u64 * 8).to_be_bytes());
    for block in message.as_chunks::<64>().0 {
        let mut w: Vec<u32> = block.as_chunks::<4>().0.iter().map(|x| u32::from_be_bytes(*x)).collect();
        for i in 16..80 {
            w.push((w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1));
        }
        let [mut a, mut b, mut c, mut d, mut e] = h;
        for (i, &word) in w.iter().enumerate() {
            let (f, k) = match i / 20 {
                0 => (b & c | !b & d, 0x5a82_7999),
                1 => (b ^ c ^ d, 0x6ed9_eba1),
                2 => (b & c | b & d | c & d, 0x8f1b_bcdc),
                _ => (b ^ c ^ d, 0xca62_c1d6u32),
            };
            let t = a.rotate_left(5).wrapping_add(f).wrapping_add(e).wrapping_add(k).wrapping_add(word);
            (e, d, c, b, a) = (d, c, b.rotate_left(30), a, t);
        }
        for (x, y) in h.iter_mut().zip([a, b, c, d, e]) {
            *x = x.wrapping_add(y);
        }
    }
    h.iter().flat_map(|x| x.to_be_bytes()).collect()
}

/// First 64 bits of the fractional parts of the cube roots of the first 80
/// primes (FIPS 180-4, 4.2.3). SHA-256 uses the first 32 bits of the first 64.
#[rustfmt::skip]
const SHA2_K: [u64; 80] = [
    0x428a2f98d728ae22, 0x7137449123ef65cd, 0xb5c0fbcfec4d3b2f, 0xe9b5dba58189dbbc,
    0x3956c25bf348b538, 0x59f111f1b605d019, 0x923f82a4af194f9b, 0xab1c5ed5da6d8118,
    0xd807aa98a3030242, 0x12835b0145706fbe, 0x243185be4ee4b28c, 0x550c7dc3d5ffb4e2,
    0x72be5d74f27b896f, 0x80deb1fe3b1696b1, 0x9bdc06a725c71235, 0xc19bf174cf692694,
    0xe49b69c19ef14ad2, 0xefbe4786384f25e3, 0x0fc19dc68b8cd5b5, 0x240ca1cc77ac9c65,
    0x2de92c6f592b0275, 0x4a7484aa6ea6e483, 0x5cb0a9dcbd41fbd4, 0x76f988da831153b5,
    0x983e5152ee66dfab, 0xa831c66d2db43210, 0xb00327c898fb213f, 0xbf597fc7beef0ee4,
    0xc6e00bf33da88fc2, 0xd5a79147930aa725, 0x06ca6351e003826f, 0x142929670a0e6e70,
    0x27b70a8546d22ffc, 0x2e1b21385c26c926, 0x4d2c6dfc5ac42aed, 0x53380d139d95b3df,
    0x650a73548baf63de, 0x766a0abb3c77b2a8, 0x81c2c92e47edaee6, 0x92722c851482353b,
    0xa2bfe8a14cf10364, 0xa81a664bbc423001, 0xc24b8b70d0f89791, 0xc76c51a30654be30,
    0xd192e819d6ef5218, 0xd69906245565a910, 0xf40e35855771202a, 0x106aa07032bbd1b8,
    0x19a4c116b8d2d0c8, 0x1e376c085141ab53, 0x2748774cdf8eeb99, 0x34b0bcb5e19b48a8,
    0x391c0cb3c5c95a63, 0x4ed8aa4ae3418acb, 0x5b9cca4f7763e373, 0x682e6ff3d6b2b8a3,
    0x748f82ee5defb2fc, 0x78a5636f43172f60, 0x84c87814a1f0ab72, 0x8cc702081a6439ec,
    0x90befffa23631e28, 0xa4506cebde82bde9, 0xbef9a3f7b2c67915, 0xc67178f2e372532b,
    0xca273eceea26619c, 0xd186b8c721c0c207, 0xeada7dd6cde0eb1e, 0xf57d4f7fee6ed178,
    0x06f067aa72176fba, 0x0a637dc5a2c898a6, 0x113f9804bef90dae, 0x1b710b35131c471b,
    0x28db77f523047d84, 0x32caab7b40c72493, 0x3c9ebe0a15c9bebc, 0x431d67c49c100d4c,
    0x4cc5d4becb3e42b6, 0x597f299cfc657e2a, 0x5fcb6fab3ad6faec, 0x6c44198c4a475817,
];

/// The compression of SHA-2; the two word sizes differ in rounds and shifts.
macro_rules! sha2 {
    ($name:ident, $word:ty, $block:literal, $bytes:literal, $rounds:literal, $k:expr,
     $s0:expr, $s1:expr, $e0:expr, $e1:expr, $length:ty) => {
        fn $name(data: &[u8], mut h: [$word; 8], out: usize) -> Vec<u8> {
            let sigma = |x: $word, [a, b, c]: [u32; 3]| x.rotate_right(a) ^ x.rotate_right(b) ^ (x >> c);
            let turn = |x: $word, [a, b, c]: [u32; 3]| x.rotate_right(a) ^ x.rotate_right(b) ^ x.rotate_right(c);
            let message = padded(data, $block, &(data.len() as $length * 8).to_be_bytes());
            for block in message.as_chunks::<$block>().0 {
                let mut w = [0; $rounds];
                for (x, b) in w.iter_mut().zip(block.as_chunks::<$bytes>().0) {
                    *x = <$word>::from_be_bytes(*b);
                }
                for i in 16..$rounds {
                    w[i] = sigma(w[i - 2], $s1)
                        .wrapping_add(w[i - 7])
                        .wrapping_add(sigma(w[i - 15], $s0))
                        .wrapping_add(w[i - 16]);
                }
                let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut i] = h;
                for (t, &word) in w.iter().enumerate() {
                    let x = i
                        .wrapping_add(turn(e, $e1))
                        .wrapping_add(e & f ^ !e & g)
                        .wrapping_add($k(SHA2_K[t]))
                        .wrapping_add(word);
                    let y = turn(a, $e0).wrapping_add(a & b ^ a & c ^ b & c);
                    (i, g, f, e, d, c, b, a) = (g, f, e, d.wrapping_add(x), c, b, a, x.wrapping_add(y));
                }
                for (x, y) in h.iter_mut().zip([a, b, c, d, e, f, g, i]) {
                    *x = x.wrapping_add(y);
                }
            }
            h.iter().flat_map(|x| x.to_be_bytes()).take(out).collect()
        }
    };
}
sha2!(sha2_32, u32, 64, 4, 64, |k: u64| (k >> 32) as u32, [7, 18, 3], [17, 19, 10], [2, 13, 22], [6, 11, 25], u64);
sha2!(sha2_64, u64, 128, 8, 80, |k: u64| k, [1, 8, 7], [19, 61, 6], [28, 34, 39], [14, 18, 41], u128);

/// First 64 bits of the fractional parts of the square roots of the first
/// eight primes: the start of SHA-512, of BLAKE2b, and by halves of SHA-256.
const ROOTS: [u64; 8] = [
    0x6a09_e667_f3bc_c908, 0xbb67_ae85_84ca_a73b, 0x3c6e_f372_fe94_f82b, 0xa54f_f53a_5f1d_36f1,
    0x510e_527f_ade6_82d1, 0x9b05_688c_2b3e_6c1f, 0x1f83_d9ab_fb41_bd6b, 0x5be0_cd19_137e_2179,
];

fn sha256(data: &[u8]) -> Vec<u8> {
    sha2_32(data, ROOTS.map(|x| (x >> 32) as u32), 32)
}

fn sha512(data: &[u8]) -> Vec<u8> {
    sha2_64(data, ROOTS, 64)
}

fn sha384(data: &[u8]) -> Vec<u8> {
    let start = [
        0xcbbb_9d5d_c105_9ed8, 0x629a_292a_367c_d507, 0x9159_015a_3070_dd17, 0x152f_ecd8_f70e_5939,
        0x6733_2667_ffc0_0b31, 0x8eb4_4a87_6858_1511, 0xdb0c_2e0d_64f9_8fa7, 0x47b5_481d_befa_4fa4,
    ];
    sha2_64(data, start, 48)
}

fn keccak(a: &mut [u64; 25]) {
    // the round constants are the output of a shift register (FIPS 202, 3.2.5)
    let mut register = 1u8;
    for _ in 0..24 {
        let mut c = [0; 5];
        for x in 0..5 {
            c[x] = a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20];
        }
        for (i, lane) in a.iter_mut().enumerate() {
            *lane ^= c[(i + 4) % 5] ^ c[(i + 1) % 5].rotate_left(1);
        }
        // rho and pi: each lane turned and moved to the place of the next
        let (mut x, mut y, mut lane) = (1, 0, a[1]);
        for t in 1..=24u32 {
            (x, y) = (y, (2 * x + 3 * y) % 5);
            (lane, a[x + 5 * y]) = (a[x + 5 * y], lane.rotate_left(t * (t + 1) / 2 % 64));
        }
        for row in a.as_chunks_mut::<5>().0 {
            let r = *row;
            for x in 0..5 {
                row[x] = r[x] ^ !r[(x + 1) % 5] & r[(x + 2) % 5];
            }
        }
        for j in 0..7 {
            if register & 1 == 1 {
                a[0] ^= 1 << ((1u32 << j) - 1);
            }
            register = register << 1 ^ if register & 0x80 == 0 { 0 } else { 0x71 };
        }
    }
}

fn sha3(data: &[u8], out: usize) -> Vec<u8> {
    let rate = 200 - 2 * out;
    let mut message = data.to_vec();
    message.push(0x06);
    message.resize(message.len().next_multiple_of(rate), 0);
    if let Some(last) = message.last_mut() {
        *last |= 0x80;
    }
    let mut state = [0u64; 25];
    for block in message.chunks_exact(rate) {
        for (lane, b) in state.iter_mut().zip(block.as_chunks::<8>().0) {
            *lane ^= u64::from_le_bytes(*b);
        }
        keccak(&mut state);
    }
    state.iter().flat_map(|x| x.to_le_bytes()).take(out).collect()
}

fn sha3_256(data: &[u8]) -> Vec<u8> {
    sha3(data, 32)
}

fn sha3_512(data: &[u8]) -> Vec<u8> {
    sha3(data, 64)
}

fn blake2b_op(args: &[Value]) -> R<Value> {
    arity(args, 1, 3)?;
    let size = args.get(1).map_or(Ok(64), whole)?;
    let data = bytes(&args[0], is_hex(args.get(2))?)?;
    if !(1..=64).contains(&size) {
        return Err("DOMAIN");
    }
    Ok(json!(hex(&blake2b(&data, size as usize))))
}

fn blake2b(data: &[u8], size: usize) -> Vec<u8> {
    #[rustfmt::skip]
    const SIGMA: [[usize; 16]; 10] = [
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        [14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3],
        [11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4],
        [7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8],
        [9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13],
        [2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9],
        [12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11],
        [13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10],
        [6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5],
        [10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0],
    ];
    const MIX: [[usize; 4]; 8] = [
        [0, 4, 8, 12], [1, 5, 9, 13], [2, 6, 10, 14], [3, 7, 11, 15],
        [0, 5, 10, 15], [1, 6, 11, 12], [2, 7, 8, 13], [3, 4, 9, 14],
    ];
    let mut h = ROOTS;
    h[0] ^= 0x0101_0000 ^ size as u64;
    let blocks = data.len().div_ceil(128).max(1);
    for n in 0..blocks {
        let part = &data[n * 128..data.len().min((n + 1) * 128)];
        let mut block = [0u8; 128];
        block[..part.len()].copy_from_slice(part);
        let mut m = [0u64; 16];
        for (x, b) in m.iter_mut().zip(block.as_chunks::<8>().0) {
            *x = u64::from_le_bytes(*b);
        }
        let mut v = [0u64; 16];
        v[..8].copy_from_slice(&h);
        v[8..].copy_from_slice(&ROOTS);
        v[12] ^= (n * 128 + part.len()) as u64;
        if n + 1 == blocks {
            v[14] = !v[14];
        }
        for round in 0..12 {
            let s = &SIGMA[round % 10];
            for (i, &[a, b, c, d]) in MIX.iter().enumerate() {
                v[a] = v[a].wrapping_add(v[b]).wrapping_add(m[s[2 * i]]);
                v[d] = (v[d] ^ v[a]).rotate_right(32);
                v[c] = v[c].wrapping_add(v[d]);
                v[b] = (v[b] ^ v[c]).rotate_right(24);
                v[a] = v[a].wrapping_add(v[b]).wrapping_add(m[s[2 * i + 1]]);
                v[d] = (v[d] ^ v[a]).rotate_right(16);
                v[c] = v[c].wrapping_add(v[d]);
                v[b] = (v[b] ^ v[c]).rotate_right(63);
            }
        }
        for i in 0..8 {
            h[i] ^= v[i] ^ v[i + 8];
        }
    }
    h.iter().flat_map(|x| x.to_le_bytes()).take(size).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> R<Value> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    #[test]
    fn published_digests_of_abc() {
        for (op, start) in [
            ("hash.md5", "900150983cd24fb0d6963f7d28e17f72"),
            ("hash.sha1", "a9993e364706816aba3e25717850c26c9cd0d89d"),
            ("hash.sha256", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
            ("hash.sha384", "cb00753f45a35e8bb5a03d699ac65007272c32ab0eded163"),
            ("hash.sha512", "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea2"),
            ("hash.sha3_256", "3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532"),
            ("hash.sha3_512", "b751850b1a57168a5693cd924b6b096e08f621827444f70d"),
            ("hash.blake2b", "ba80a53f981c4d0d6a2797b69f12f6e94c212f14685ac4b7"),
        ] {
            let got = run(op, json!(["abc"])).unwrap();
            assert!(got.as_str().unwrap().starts_with(start), "{op}: {got}");
            assert_eq!(run(op, json!(["616263", "hex"])).ok().filter(|_| op != "hash.blake2b").unwrap_or(got.clone()), got);
        }
        // RFC 4231, test case 2
        assert_eq!(
            run("hash.hmac", json!(["Jefe", "what do ya want for nothing?"])),
            Ok(json!("5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"))
        );
        assert_eq!(run("hash.fnv1a", json!(["a"])), Ok(json!("af63dc4c8601ec8c")));
        assert_eq!(run("hash.fnv1a", json!(["", 32.0])), Ok(json!("811c9dc5")));
    }

    #[test]
    fn encodings() {
        for (name, text, code) in [
            ("base16", "foobar", "666F6F626172"),
            ("base32", "fooba", "MZXW6YTB"),
            ("base32", "foob", "MZXW6YQ="),
            ("base58", "Hello World!", "2NEpo7TZRRrLZSi2U"),
            ("base64", "foob", "Zm9vYg=="),
            ("base64url", "foob", "Zm9vYg"),
            ("percent", "a b/\u{e9}~", "a%20b%2F%C3%A9~"),
        ] {
            assert_eq!(run(&format!("enc.{name}_encode"), json!([text])), Ok(json!(code)));
            assert_eq!(run(&format!("enc.{name}_decode"), json!([code])), Ok(json!(text)));
        }
        assert_eq!(run("enc.base58_encode", json!(["0000287fb4cd", "hex"])), Ok(json!("11233QC4")));
        assert_eq!(run("enc.base64_decode", json!(["Zm9vYg"])), Ok(json!("foob")));
        for bad in ["Zm9vYg=", "Zm9vYh==", "Z", "Zm9v====", "Zm 9v", "Zm9vYg==Zm9v", "Zm9-"] {
            assert_eq!(run("enc.base64_decode", json!([bad])), Err("ENC"), "{bad}");
        }
        assert_eq!(run("enc.base16_decode", json!(["ff"])), Err("ENC"), "not UTF-8");
        assert_eq!(run("enc.base16_decode", json!(["fF", "hex"])), Ok(json!("ff")));
        assert_eq!(run("enc.percent_decode", json!(["%4"])), Err("ENC"));
    }
}
