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

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "data.crc" => crc_op(args),
        "data.internet_checksum" => internet_checksum(args),
        "data.luhn_valid" => luhn_valid(args),
        "data.luhn_digit" => luhn_digit(args),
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
    }
}
