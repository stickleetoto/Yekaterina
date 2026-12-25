//! Is a request line a JSON value `serde_json::Value` would accept?
//!
//! The transport filter (`main.rs`) must answer a line that is not JSON itself
//! and pass every other line on unchanged. Until v2.15 it parsed the line into a
//! `Value` and dropped it, so a request with large arrays was built in memory
//! twice. `is_value` runs the same parser over the same input and keeps nothing.
//!
//! It goes through `deserialize_any`, as `Value` does: numbers are really parsed,
//! so a number outside f64 (1e400) is refused, which `IgnoredAny` would let pass.
//! Escapes, depth limit and trailing characters are checked by the parser itself.

use serde::de::{Deserialize, Deserializer, Error, MapAccess, SeqAccess, Visitor};
use std::fmt;

/// A JSON value that was parsed and forgotten.
struct Checked;

struct CheckVisitor;

impl<'de> Deserialize<'de> for Checked {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        deserializer.deserialize_any(CheckVisitor)
    }
}

impl<'de> Visitor<'de> for CheckVisitor {
    type Value = Checked;

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("any valid JSON value")
    }
    fn visit_bool<E: Error>(self, _: bool) -> Result<Checked, E> { Ok(Checked) }
    fn visit_i64<E: Error>(self, _: i64) -> Result<Checked, E> { Ok(Checked) }
    fn visit_u64<E: Error>(self, _: u64) -> Result<Checked, E> { Ok(Checked) }
    fn visit_f64<E: Error>(self, _: f64) -> Result<Checked, E> { Ok(Checked) }
    fn visit_str<E: Error>(self, _: &str) -> Result<Checked, E> { Ok(Checked) }
    fn visit_unit<E: Error>(self) -> Result<Checked, E> { Ok(Checked) }
    fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Checked, A::Error> {
        while seq.next_element::<Checked>()?.is_some() {}
        Ok(Checked)
    }
    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Checked, A::Error> {
        while map.next_entry::<Checked, Checked>()?.is_some() {}
        Ok(Checked)
    }
}

/// Exactly `serde_json::from_str::<serde_json::Value>(line).is_ok()`.
pub fn is_value(line: &str) -> bool {
    serde_json::from_str::<Checked>(line).is_ok()
}

#[cfg(test)]
mod tests {
    use super::is_value;

    fn reference(line: &str) -> bool {
        serde_json::from_str::<serde_json::Value>(line).is_ok()
    }

    #[test]
    fn agrees_with_value_on_every_shape() {
        let deep = |n: usize| format!("{}{}", "[".repeat(n), "]".repeat(n));
        let deep_map = |n: usize| format!("{}1{}", "{\"a\":".repeat(n), "}".repeat(n));
        let mut lines: Vec<String> = [
            "", " ", "null", "true", "tru", "nul", "1", "-1", "-", "+1", "01", "1.", ".5", "1e", "1e5", "1E+5", "1e400", "-1e400",
            "1e-400", "0.1e309", "18446744073709551615", "18446744073709551616", "-9223372036854775808", "-9223372036854775809",
            "123456789012345678901234567890", "NaN", "Infinity", "\"a\"", "\"a", "\"\\u00e9\"", "\"\\ud800\"", "\"\\ud83d\\ude00\"",
            "\"\\x\"", "\"\\u12\"", "\"\t\"", "'a'", "[]", "[1,]", "[1 2]", "[1,2", "{}", "{\"a\":1}", "{\"a\":1,}", "{\"a\" 1}", "{a:1}",
            "{1:2}", "{null:1}", "{\"a\":1,\"a\":2}", "{\"a\":[1,{\"b\":null}]}", "1 2", "[] x", "// c\n1", "\u{feff}1", "[1e400]",
            "{\"a\":1e400}", "[\"\\ud800\"]", "{\"\\ud800\":1}", "\u{0}", "[\"평균\"]",
        ].map(str::to_owned).to_vec();
        for n in [1, 2, 126, 127, 128, 129, 200, 5000] {
            lines.push(deep(n));
            lines.push(deep_map(n));
        }
        for line in &lines {
            assert_eq!(is_value(line), reference(line), "{:?}", line.chars().take(60).collect::<String>());
        }
    }

    #[test]
    fn agrees_with_value_on_damaged_requests() {
        // xorshift64*, seeded: every byte-level damage of valid requests
        let mut state = 0x9E37_79B9_7F4A_7C15u64;
        let mut next = move |n: usize| {
            state ^= state >> 12;
            state ^= state << 25;
            state ^= state >> 27;
            (state.wrapping_mul(0x2545_F491_4F6C_DD1D) % n as u64) as usize
        };
        let good = [
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"yk.compute","arguments":{"op":"stat.sum","a":[[1,2.5,-3e10,4E-3]]}}}"#,
            r#"[{"a":"\u00e9\n","b":[true,false,null,0.1,12345678901234567890]},"x"]"#,
        ];
        let alphabet: Vec<char> = "{}[]:,\"\\0123456789.eE+-truefalsn u/x".chars().collect();
        let (mut valid, mut invalid) = (0, 0);
        for _ in 0..20_000 {
            let mut text: Vec<char> = good[next(good.len())].chars().collect();
            for _ in 0..=next(3) {
                let at = next(text.len());
                match next(3) {
                    0 => { text.remove(at); }
                    1 => text.insert(at, alphabet[next(alphabet.len())]),
                    _ => text[at] = alphabet[next(alphabet.len())],
                }
            }
            let line: String = text.into_iter().collect();
            let want = reference(&line);
            if want { valid += 1 } else { invalid += 1 }
            assert_eq!(is_value(&line), want, "{line}");
        }
        assert!(valid > 1_000 && invalid > 1_000, "{valid} valid, {invalid} invalid");
    }
}
