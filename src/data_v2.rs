//! Theme v2.10 Data, networks, colour and time: a CRC catalogue, the Internet
//! checksum, Luhn, CIDR split / merge for IPv4 and IPv6, CIE Lab, OKLab and
//! CIEDE2000 (`docs/THEME_DATA.md`).
//!
//! Conventions, stated once:
//! - Byte input is a UTF-8 string or an array of integers 0-255.
//! - CRCs follow the Rocksoft model parameters of the CRC catalogue (Greg
//!   Cook, "Catalogue of parametrised CRC algorithms"); each algorithm's check
//!   value over "123456789" is a unit test.
//! - CIDR results are network addresses in canonical text, IPv4 or IPv6 (no
//!   mixing within one call); split results are limited to 4096 networks.
//! - Colour: RGB channels 0-255 in sRGB (IEC 61966-2-1 transfer); XYZ through
//!   the IEC 61966-2-1 matrix (4 decimals) and its exact inverse; the Lab
//!   white is that matrix's image of RGB white (0.9505, 1, 1.089), so white is
//!   exactly L = 100, a = b = 0. OKLab after Ottosson (2020). CIEDE2000 after

use serde_json::{json, Value};
use std::net::{Ipv4Addr, Ipv6Addr};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "data.crc" => crc_op(args),
        "data.internet_checksum" => internet_checksum(args),
        "data.luhn_valid" => luhn_valid(args),
        "data.luhn_digit" => luhn_digit(args),
        "net.cidr_split" => cidr_split(args),
        "net.cidr_merge" => cidr_merge(args),
        _ => return None,
    };
    Some(result)
}

fn arity(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn bytes(v: &Value) -> Result<Vec<u8>, &'static str> {
    if let Some(s) = v.as_str() {
        if s.len() > 1_000_000 {
            return Err("LIMIT");
        }
        return Ok(s.as_bytes().to_vec());
    }
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > 1_000_000 {
        return Err("LIMIT");
    }
    a.iter().map(|x| x.as_u64().filter(|b| *b <= 255).map(|b| b as u8).ok_or("TYPE")).collect()
}

// ---------------------------------------------------------------- CRC

struct Crc {
    width: u32,
    poly: u64,
    init: u64,
    refin: bool,
    refout: bool,
    xorout: u64,
}

fn crc_params(name: &str) -> Option<Crc> {
    let c = |width, poly, init, refin, refout, xorout| Crc { width, poly, init, refin, refout, xorout };
    Some(match name {
        "crc8" | "crc8_smbus" => c(8, 0x07, 0x00, false, false, 0x00),
        "crc8_maxim" => c(8, 0x31, 0x00, true, true, 0x00),
        "crc16_arc" => c(16, 0x8005, 0x0000, true, true, 0x0000),
        "crc16_ccitt_false" | "crc16_ibm_3740" => c(16, 0x1021, 0xFFFF, false, false, 0x0000),
        "crc16_xmodem" => c(16, 0x1021, 0x0000, false, false, 0x0000),
        "crc16_kermit" => c(16, 0x1021, 0x0000, true, true, 0x0000),
        "crc16_modbus" => c(16, 0x8005, 0xFFFF, true, true, 0x0000),
        "crc32" | "crc32_iso_hdlc" => c(32, 0x04C1_1DB7, 0xFFFF_FFFF, true, true, 0xFFFF_FFFF),
        "crc32c" | "crc32_iscsi" => c(32, 0x1EDC_6F41, 0xFFFF_FFFF, true, true, 0xFFFF_FFFF),
        "crc32_bzip2" => c(32, 0x04C1_1DB7, 0xFFFF_FFFF, false, false, 0xFFFF_FFFF),
        "crc32_mpeg2" => c(32, 0x04C1_1DB7, 0xFFFF_FFFF, false, false, 0x0000_0000),
        "crc64_ecma182" => c(64, 0x42F0_E1EB_A9EA_3693, 0, false, false, 0),
        "crc64_xz" => c(64, 0x42F0_E1EB_A9EA_3693, u64::MAX, true, true, u64::MAX),
        _ => return None,
    })
}

fn reflect(mut x: u64, width: u32) -> u64 {
    let mut r = 0u64;
    for _ in 0..width {
        r = (r << 1) | (x & 1);
        x >>= 1;
    }
    r
}

fn crc(p: &Crc, data: &[u8]) -> u64 {
    let top = 1u64 << (p.width - 1);
    let mask = if p.width == 64 { u64::MAX } else { (1u64 << p.width) - 1 };
    let mut reg = p.init & mask;
    for &byte in data {
        let b = if p.refin { reflect(byte as u64, 8) } else { byte as u64 };
        reg ^= b << (p.width - 8);
        for _ in 0..8 {
            reg = if reg & top != 0 { (reg << 1) ^ p.poly } else { reg << 1 };
            reg &= mask;
        }
    }
    if p.refout {
        reg = reflect(reg, p.width);
    }
    (reg ^ p.xorout) & mask
}

/// {value, hex} of a catalogue CRC over the bytes.
fn crc_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let data = bytes(&args[0])?;
    let p = crc_params(args[1].as_str().ok_or("TYPE")?).ok_or("DOMAIN")?;
    let v = crc(&p, &data);
    let digits = (p.width / 4) as usize;
    Ok(json!({"value": v, "hex": format!("{v:0digits$x}")}))
}

/// RFC 1071 one's-complement sum of 16-bit big-endian words (odd length padded
/// with a zero byte), complemented.
fn internet_checksum(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let data = bytes(&args[0])?;
    let mut sum: u64 = 0;
    for chunk in data.chunks(2) {
        let word = ((chunk[0] as u64) << 8) | chunk.get(1).copied().unwrap_or(0) as u64;
        sum += word;
    }
    while sum >> 16 != 0 {
        sum = (sum & 0xFFFF) + (sum >> 16);
    }
    Ok(json!(!sum & 0xFFFF))
}

fn digits(v: &Value) -> Result<Vec<u32>, &'static str> {
    let s = v.as_str().ok_or("TYPE")?;
    let d: Vec<u32> = s.chars().filter(|c| *c != ' ' && *c != '-').map(|c| c.to_digit(10).ok_or("DOMAIN")).collect::<Result<_, _>>()?;
    if d.is_empty() {
        return Err("EMPTY");
    }
    if d.len() > 10_000 {
        return Err("LIMIT");
    }
    Ok(d)
}

fn luhn_sum(d: &[u32], double_last: bool) -> u32 {
    d.iter().rev().enumerate().map(|(i, &x)| {
        if (i % 2 == 0) == double_last {
            let y = 2 * x;
            if y > 9 { y - 9 } else { y }
        } else {
            x
        }
    }).sum()
}

/// Whether a digit string (spaces and hyphens ignored) passes the Luhn check.
fn luhn_valid(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let d = digits(&args[0])?;
    Ok(json!(luhn_sum(&d, false) % 10 == 0))
}

/// The Luhn check digit to append to a digit string.
fn luhn_digit(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let d = digits(&args[0])?;
    Ok(json!((10 - luhn_sum(&d, true) % 10) % 10))
}

// ---------------------------------------------------------------- CIDR

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct Net {
    v6: bool,
    addr: u128,
    prefix: u32,
}

impl Net {
    fn bits(&self) -> u32 {
        if self.v6 { 128 } else { 32 }
    }
    fn mask(&self, p: u32) -> u128 {
        let full = if self.v6 { u128::MAX } else { u32::MAX as u128 };
        if p == 0 { 0 } else { full & (full << (self.bits() - p)) }
    }
    fn text(&self) -> String {
        if self.v6 {
            format!("{}/{}", Ipv6Addr::from(self.addr), self.prefix)
        } else {
            format!("{}/{}", Ipv4Addr::from(self.addr as u32), self.prefix)
        }
    }
}

fn parse_net(v: &Value) -> Result<Net, &'static str> {
    let s = v.as_str().ok_or("TYPE")?;
    let (a, p) = s.split_once('/').ok_or("CIDR")?;
    if p.is_empty() || !p.bytes().all(|b| b.is_ascii_digit()) || p.len() > 3 {
        return Err("CIDR");
    }
    let prefix: u32 = p.parse().map_err(|_| "CIDR")?;
    let (v6, addr) = if a.contains(':') {
        (true, u128::from(a.parse::<Ipv6Addr>().map_err(|_| "CIDR")?))
    } else {
        (false, u32::from(a.parse::<Ipv4Addr>().map_err(|_| "CIDR")?) as u128)
    };
    let mut n = Net { v6, addr, prefix };
    if prefix > n.bits() {
        return Err("CIDR");
    }
    n.addr &= n.mask(prefix);
    Ok(n)
}

/// The subnets of a network at a longer prefix, in address order (at most 4096).
fn cidr_split(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let n = parse_net(&args[0])?;
    let np = args[1].as_u64().ok_or("TYPE")? as u32;
    if np < n.prefix || np > n.bits() {
        return Err("DOMAIN");
    }
    if np - n.prefix > 12 {
        return Err("LIMIT");
    }
    let count = 1u128 << (np - n.prefix);
    let step = 1u128 << (n.bits() - np);
    let out: Vec<String> = (0..count).map(|i| Net { v6: n.v6, addr: n.addr + i * step, prefix: np }.text()).collect();
    Ok(json!(out))
}

/// The smallest set of networks covering exactly the union of the inputs
/// (overlaps removed, adjacent halves joined), sorted.
fn cidr_merge(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let list = args[0].as_array().ok_or("TYPE")?;
    if list.is_empty() {
        return Err("EMPTY");
    }
    if list.len() > 100_000 {
        return Err("LIMIT");
    }
    let mut nets: Vec<Net> = list.iter().map(parse_net).collect::<Result<_, _>>()?;
    if nets.iter().any(|n| n.v6 != nets[0].v6) {
        return Err("DOMAIN"); // IPv4 and IPv6 do not merge
    }
    nets.sort();
    // drop networks inside an earlier one
    let mut kept: Vec<Net> = Vec::new();
    for n in nets {
        if let Some(last) = kept.last() {
            if last.prefix <= n.prefix && (n.addr & last.mask(last.prefix)) == last.addr {
                continue;
            }
        }
        kept.push(n);
    }
    // join sibling halves until nothing changes
    loop {
        let mut joined = false;
        let mut out: Vec<Net> = Vec::new();
        for n in kept {
            if let Some(last) = out.last().copied() {
                if last.prefix == n.prefix && last.prefix > 0 {
                    let parent = last.mask(last.prefix - 1);
                    if (last.addr & parent) == (n.addr & parent) && last.addr != n.addr {
                        out.pop();
                        out.push(Net { v6: n.v6, addr: last.addr & parent, prefix: last.prefix - 1 });
                        joined = true;
                        continue;
                    }
                }
            }
            out.push(n);
        }
        kept = out;
        if !joined {
            break;
        }
    }
    Ok(json!(kept.iter().map(Net::text).collect::<Vec<_>>()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn catalogue_check_values() {
        for (name, check) in [
            ("crc8", 0xF4u64), ("crc8_maxim", 0xA1), ("crc16_arc", 0xBB3D), ("crc16_ccitt_false", 0x29B1),
            ("crc16_xmodem", 0x31C3), ("crc16_kermit", 0x2189), ("crc16_modbus", 0x4B37), ("crc32", 0xCBF4_3926),
            ("crc32c", 0xE306_9283), ("crc32_bzip2", 0xFC89_1918), ("crc32_mpeg2", 0x0376_E6E7),
            ("crc64_ecma182", 0x6C40_DF5F_0B49_7347), ("crc64_xz", 0x995D_C9BB_DF19_39FA),
        ] {
            assert_eq!(crc(&crc_params(name).unwrap(), b"123456789"), check, "{name}");
        }
        assert_eq!(run("data.luhn_valid", json!(["4539 1488 0343 6467"])).unwrap(), json!(true));
        assert_eq!(run("data.luhn_digit", json!(["7992739871"])).unwrap(), json!(3));
        assert_eq!(run("net.cidr_merge", json!([["10.0.0.0/25", "10.0.0.128/25", "10.0.0.5/32"]])).unwrap(), json!(["10.0.0.0/24"]));
        assert_eq!(run("net.cidr_split", json!(["2001:db8::/32", 34])).unwrap().as_array().unwrap().len(), 4);
    }
}
