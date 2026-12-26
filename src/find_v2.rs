//! Ranking of `yk.find` for requests in plain English (theme v2.16).
//!
//! Until v2.15 a request was matched against an operation's name, aliases,
//! arguments and one-line summary only; a sentence that used other words found
//! nothing (12.8 % of the tuning sentences found their operation first). This
//! module scores every visible operation over weighted fields, one of which is
//! `find_terms.tsv`: the words people use for each operation, written per
//! operation without sight of any test request.
//!
//! What a request is, besides its words:
//! - a formula in it (`x^3 - 2x - 5`) is taken out, and a request that is only
//!   a formula is one for `expr.eval`;
//! - two units of one quantity (`km` and `miles`) make it a conversion;
//! - a date, a clock time, a UTC offset or an epoch number in it counts as that word;
//! - two dates, or `between ... dates`, make it one about the time between them;
//! - a unit after a number (`5 kg`) says little about the operation wanted.
//!
//! The weights were chosen on the tuning sets only (`docs/THEME_DISCOVERY.md`).

use std::collections::{BTreeMap, HashMap};
use std::sync::OnceLock;

use crate::registry::{OperationSpec, OPERATIONS};

const TERMS: &str = include_str!("find_terms.tsv");

// Field weights, then the saturation (K1, B), the share of the request covered
// and the best single phrase.
const NAME: f64 = 3.5;
const ALIAS: f64 = 2.0;
const SUMMARY: f64 = 2.0;
const PHRASES: f64 = 0.9;
const ARGS: f64 = 0.7;
const REPEAT_CAP: f64 = 2.0;
const K1: f64 = 1.4;
const B: f64 = 0.6;
const COVER: f64 = 1.5;
const PHRASE: f64 = 0.5;
/// An `x_to_y` converter named in the direction asked for, or the reverse.
const DIRECTION: f64 = 0.35;
const CONVERSION: f64 = 2.5;
const FORMULA: f64 = 3.0;
/// A word standing for the form of a value in the request (`hints`).
const HINT: f64 = 0.6;
/// For the operations on a pair of dates, when the request holds one.
const PERIOD: f64 = 0.8;
const PERIODS: &[&str] = &["date.diff", "date.business_days", "date.age", "fin.day_count", "fin.year_fraction"];
const UNIT_AFTER_NUMBER: f64 = 0.35;
/// Results scoring below this share of the best one are left out: they cost
/// the reader tokens and are almost never the answer.
const KEEP: f64 = 0.5;

/// Words that say nothing about the operation wanted.
const STOP: &str = "\
a about actually after all am an and any are around as at be been before between by calculate can \
check compute could d determine did do does each exactly figure find for from get give given go goes \
going got had has have he help here how i i'm if im in into is it its just know let like ll m made \
make makes many may me might much must my need needed no not number of off on one onto or other our \
out per please put re really s she should show so some t take takes taking tell than that the them \
then there these they this those to two up use used using value ve via want wants was we were what \
when where whether which while who whose why will with without work working works worth would you \
your";

/// Unit names per `unit.*` operation; `_` joins the words of one name.
const UNITS: &[(&str, &str)] = &[
    ("unit.length", "millimetre millimeter mm centimetre centimeter cm metre meter m kilometre kilometer km inch inche in foot feet ft yard yd mile mi"),
    ("unit.mass", "milligram mg gram g kilogram kilo kg tonne megagram t pound lb ounce oz"),
    ("unit.data", "byte kilobyte kb megabyte mb gigabyte gb terabyte tb kibibyte kib mebibyte mib gibibyte gib tebibyte tib bit kilobit megabit gigabit terabit"),
    ("unit.time", "second sec s millisecond ms microsecond us nanosecond ns minute min hour hr h day week"),
    ("unit.area", "square_metre square_meter sq_m m2 square_kilometre square_kilometer km2 sq_km square_centimetre square_centimeter cm2 square_millimetre square_millimeter mm2 square_foot square_feet sq_ft sqft ft2 acre hectare ha"),
    ("unit.volume", "cubic_metre cubic_meter m3 litre liter l millilitre milliliter ml cubic_centimetre cubic_centimeter cc cm3 cubic_foot cubic_feet ft3 gallon gal"),
    ("unit.speed", "metre_per_second meter_per_second m/s mps kilometre_per_hour kilometer_per_hour km/h kmh kph mile_per_hour mph knot foot_per_second feet_per_second ft/s fps"),
    ("unit.angle", "radian rad degree deg turn revolution"),
    ("unit.frequency", "hertz hz millihertz kilohertz khz megahertz mhz gigahertz ghz"),
    ("unit.pressure", "pascal pa kilopascal kpa megapascal mpa bar atmosphere atm psi pound_per_square_inch"),
    ("unit.energy", "joule j kilojoule kj megajoule mj watt_hour wh kilowatt_hour kwh calorie cal kilocalorie kcal"),
    ("unit.power", "watt w milliwatt kilowatt kw megawatt mw horsepower hp"),
    ("unit.force", "newton n kilonewton kn meganewton dyne dyn pound_force lbf kilogram_force kgf"),
    ("unit.torque", "newton_metre newton_meter nm n-m kilonewton_metre foot_pound pound_foot pound_feet ft-lb lb-ft lbft inch_pound pound_inch in-lb lb-in"),
    ("unit.density", "kilogram_per_cubic_metre kilogram_per_cubic_meter kg/m3 gram_per_cubic_centimetre gram_per_cubic_centimeter g/cm3 g/cc gram_per_litre gram_per_liter g/l pound_per_cubic_foot lb/ft3 pound_per_cubic_inch lb/in3"),
    ("unit.flow", "cubic_metre_per_second m3/s cubic_metre_per_hour cubic_meter_per_hour m3/h litre_per_second liter_per_second l/s litre_per_minute liter_per_minute lpm l/min gallon_per_minute gpm cubic_feet_per_minute cubic_foot_per_minute cfm"),
    ("unit.acceleration", "metre_per_second_squared meter_per_second_squared m/s2 g feet_per_second_squared foot_per_second_squared ft/s2 gal"),
    ("unit.charge", "coulomb millicoulomb microcoulomb ampere_hour amp_hour amp-hour ah milliamp_hour milliampere_hour mah"),
    ("unit.illuminance", "lux lx phot footcandle foot_candle foot-candle fc nox"),
    ("unit.temp", "celsius centigrade fahrenheit kelvin c f k degree_celsius degree_fahrenheit"),
];

const FUNCTIONS: &[&str] = &[
    "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "exp", "ln", "log", "log10", "log2", "sqrt", "abs",
    "floor", "ceil", "round", "min", "max", "pow",
];

fn is_stop(word: &str) -> bool {
    static SET: OnceLock<std::collections::HashSet<&'static str>> = OnceLock::new();
    SET.get_or_init(|| STOP.split_whitespace().collect()).contains(word)
}

fn ends_any(w: &str, ends: &[&str]) -> bool {
    ends.iter().any(|e| w.ends_with(e))
}

/// A light English stemmer: plural, -ing, -ed, -ly, final e and y.
fn stem(word: &str) -> String {
    let mut w = word.to_owned();
    let n = w.len();
    if n > 4 && w.ends_with("ies") {
        w.truncate(n - 3);
        w.push('y');
    } else if n > 4 && ends_any(&w, &["ches", "shes", "xes", "sses"]) {
        w.truncate(n - 2);
    } else if n > 3 && w.ends_with('s') && !ends_any(&w, &["ss", "us", "is"]) {
        w.truncate(n - 1);
    }
    for suffix in ["ing", "ed"] {
        if !w.ends_with(suffix) {
            continue;
        }
        let root = &w[..w.len() - suffix.len()];
        if root.len() < 3 || !root.contains(['a', 'e', 'i', 'o', 'u', 'y']) {
            continue;
        }
        w.truncate(root.len());
        let b = w.as_bytes();
        if b.len() > 3 && b[b.len() - 1] == b[b.len() - 2] && !b"lsz".contains(&b[b.len() - 1]) {
            w.pop();
        }
        break;
    }
    if w.len() > 4 && w.ends_with("ly") {
        w.truncate(w.len() - 2);
    }
    if w.len() > 3 && w.ends_with('e') {
        w.pop();
    }
    if w.len() > 3 && w.ends_with('y') {
        w.pop();
        w.push('i');
    }
    w
}

/// The content words of lower-case text, stemmed, in order. A digit after a
/// letter starts a new word; numbers are dropped, `2d` and `3d` are kept.
fn words(text: &str) -> Vec<String> {
    /// Names whose digits tell them apart; `sha-256` and `base 64` are read as one.
    const WHOLE: &str = "md5 sha1 sha256 sha384 sha512 sha3 sha3256 sha3512 blake2b fnv1a base16 base32 base58 base64 base64url";
    let mut text = text.replace("'s", "");
    if ["sha", "base", "md", "fnv", "blake"].iter().any(|n| text.contains(n)) {
        for (written, name) in [
            ("sha3-", "sha3"), ("sha3 256", "sha3256"), ("sha3 512", "sha3512"), ("sha-", "sha"), ("sha 1", "sha1"),
            ("sha 256", "sha256"), ("sha 384", "sha384"), ("sha 512", "sha512"), ("md-5", "md5"), ("md 5", "md5"),
            ("fnv-1a", "fnv1a"), ("base-32", "base32"), ("base-58", "base58"), ("base-64", "base64"),
            ("base 32", "base32"), ("base 58", "base58"), ("base 64", "base64"), ("base64 url", "base64url"),
            ("base64-url", "base64url"),
        ] {
            text = text.replace(written, name);
        }
    }
    let mut out = Vec::new();
    let mut word = String::new();
    let mut close = |word: &mut String| {
        if !word.is_empty() {
            let number = word.as_bytes()[0].is_ascii_digit() && word != "2d" && word != "3d";
            if !number && !is_stop(word) {
                out.push(stem(word));
            }
            word.clear();
        }
    };
    for (at, c) in text.char_indices() {
        if !c.is_ascii_alphanumeric() {
            close(&mut word);
            continue;
        }
        if c.is_ascii_digit() && word.ends_with(|p: char| p.is_ascii_alphabetic()) {
            let rest = &text[at..];
            let end = at + rest.find(|c: char| !c.is_ascii_alphanumeric()).unwrap_or(rest.len());
            let whole = &text[at - word.len()..end];
            if !WHOLE.split(' ').any(|w| w == whole || w == word) {
                close(&mut word);
            }
        }
        word.push(c);
    }
    close(&mut word);
    out
}

/// Lower case, `1,250` as one number, `%` as the word, `30/360` as a name.
fn normalise(query: &str) -> String {
    // the names of day-count conventions, not fractions
    let query = query.to_lowercase().replace("30/360", " thirtythreesixty ").replace("30e/360", " thirtythreesixty ");
    let c: Vec<char> = query.chars().collect();
    let mut out = String::with_capacity(c.len() + 8);
    for (i, &ch) in c.iter().enumerate() {
        match ch {
            '\u{2019}' => out.push('\''),
            '\u{b2}' => out.push('2'),
            '\u{b3}' => out.push('3'),
            '%' => out.push_str(" percent "),
            ',' if i > 0
                && c[i - 1].is_ascii_digit()
                && c.len() > i + 3
                && c[i + 1..i + 4].iter().all(char::is_ascii_digit) => {}
            _ => out.push(ch),
        }
    }
    out
}

#[derive(Clone, Copy, PartialEq)]
enum Chunk {
    Word,
    Number,
    Operator,
    Formula,
}

fn classify(chunk: &str) -> Chunk {
    let b = chunk.as_bytes();
    let at = |i: usize| b.get(i).copied().unwrap_or(b' ');
    if is_fraction(chunk) {
        return Chunk::Number;
    }
    let term = |x: u8| x.is_ascii_lowercase() || x.is_ascii_digit();
    let operator = |x: u8| b"-+*/^".contains(&x);
    let formula = (0..b.len()).any(|i| match b[i] {
        b'^' | b'*' => true,
        b'=' => (i > 0 && (term(b[i - 1]) || b[i - 1] == b')')) || term(at(i + 1)) || b"(-".contains(&at(i + 1)),
        b'(' => (i > 0 && operator(b[i - 1])) || is_call(chunk, i),
        b')' => operator(at(i + 1)),
        b'+' | b'/' => {
            let left = i > 0 && (b[i - 1].is_ascii_digit() || (b[i - 1] == b')' && i > 1 && b[i - 2].is_ascii_digit()));
            left && (at(i + 1).is_ascii_digit() || at(i + 1) == b'(')
        }
        _ => false,
    });
    if formula {
        Chunk::Formula
    } else if b.len() == 1 && b"-+*/^=".contains(&b[0]) {
        Chunk::Operator
    } else if is_number(chunk) || is_variable(chunk) {
        Chunk::Number
    } else {
        Chunk::Word
    }
}

/// `sin(` with the bracket at `open`.
fn is_call(chunk: &str, open: usize) -> bool {
    let head = &chunk[..open];
    let start = head.rfind(|c: char| !c.is_ascii_lowercase() && !c.is_ascii_digit()).map_or(0, |i| i + 1);
    head.is_char_boundary(start) && FUNCTIONS.contains(&head[start..].trim_start_matches(|c: char| c.is_ascii_digit()))
}

/// `3/4` or `1-3/8`, perhaps with an inch mark.
fn is_fraction(chunk: &str) -> bool {
    let digits = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit());
    let Some((left, den)) = chunk.trim_end_matches('"').split_once('/') else { return false };
    digits(den) && match left.split_once('-') {
        Some((whole, num)) => digits(whole) && digits(num),
        None => digits(left),
    }
}

/// `5`, `(3`, `-1.5e-3`, `2x`, `7,`.
fn is_number(chunk: &str) -> bool {
    let s = chunk.trim_start_matches(['(', '[']);
    let s = s.strip_prefix(['-', '+']).unwrap_or(s);
    let rest = s.trim_start_matches(|c: char| c.is_ascii_digit() || c == '.');
    if rest.len() == s.len() {
        return false;
    }
    let tail = |t: &str| {
        let t = t.strip_prefix(|c: char| c.is_ascii_lowercase()).unwrap_or(t);
        t.chars().all(|c| ")],;?.".contains(c))
    };
    let exponent = || {
        let e = rest.strip_prefix('e')?;
        let e = e.strip_prefix(['-', '+']).unwrap_or(e);
        let after = e.trim_start_matches(|c: char| c.is_ascii_digit());
        (after.len() < e.len()).then(|| tail(after))
    };
    tail(rest) || exponent().unwrap_or(false)
}

/// One letter, perhaps in brackets, other than the words `a` and `i`.
fn is_variable(chunk: &str) -> bool {
    let b = chunk.as_bytes();
    if matches!(b.first(), Some(b'a' | b'i')) {
        return false;
    }
    let s = chunk.strip_prefix('(').unwrap_or(chunk);
    let Some(s) = s.strip_prefix(|c: char| c.is_ascii_lowercase()) else { return false };
    let s = s.strip_prefix(')').unwrap_or(s);
    s.is_empty() || (s.len() == 1 && ",;?.".contains(s))
}

/// The request without its formulas, and whether there was one.
fn without_formulas(query: &str) -> (String, bool) {
    let chunks: Vec<&str> = query.split_whitespace().collect();
    let kinds: Vec<Chunk> = chunks.iter().map(|c| classify(c)).collect();
    let mut kept: Vec<&str> = Vec::with_capacity(chunks.len());
    let (mut found, mut i) = (false, 0);
    while i < chunks.len() {
        let end = (i..chunks.len()).find(|&j| kinds[j] == Chunk::Word).unwrap_or(chunks.len());
        let run = &kinds[i..end];
        let count = |k: Chunk| run.iter().filter(|x| **x == k).count();
        if count(Chunk::Formula) > 0 || (count(Chunk::Operator) > 0 && count(Chunk::Number) >= 2) {
            found = true;
        } else {
            kept.extend(&chunks[i..end]);
        }
        if end < chunks.len() {
            kept.push(chunks[end]);
        }
        i = end + 1;
    }
    (kept.join(" "), found)
}

/// Tokens for unit names: `km/h`, `ft-lb` and `m/s2` stay whole.
fn unit_tokens(text: &str) -> Vec<String> {
    let b: Vec<char> = text.chars().collect();
    // letters, one digit perhaps
    let name = |mut i: usize| -> usize {
        let start = i;
        while i < b.len() && b[i].is_ascii_lowercase() {
            i += 1;
        }
        if i > start && i < b.len() && b[i].is_ascii_digit() { i + 1 } else { i }
    };
    let mut out = Vec::new();
    let mut i = 0;
    while i < b.len() {
        if !(b[i].is_ascii_lowercase() || b[i].is_ascii_digit() || b[i] == '.') {
            i += 1;
            continue;
        }
        let mut end = name(i);
        let single = end;
        while end > i && end < b.len() && (b[end] == '/' || b[end] == '-') {
            let next = name(end + 1);
            if next == end + 1 {
                break;
            }
            end = next;
        }
        if end == single || end == i {
            end = i;
            while end < b.len() && (b[end].is_ascii_lowercase() || b[end].is_ascii_digit() || b[end] == '.') {
                // `5kg` is a number and a unit
                if end > i && b[end].is_ascii_lowercase() && b[end - 1].is_ascii_digit() {
                    break;
                }
                end += 1;
            }
        }
        let token: String = b[i..end].iter().collect();
        out.push(singular(token.trim_matches('.')));
        i = end;
    }
    out
}

fn singular(w: &str) -> String {
    if w.len() > 3 && w.ends_with('s') && !ends_any(w, &["ss", "us"]) { w[..w.len() - 1].to_owned() } else { w.to_owned() }
}

struct Unit {
    name: Vec<String>,
    quantities: &'static [&'static str],
    after_number: bool,
}

/// The units named in the request, and the other tokens.
fn units_in(text: &str) -> (Vec<Unit>, Vec<String>) {
    static NAMES: OnceLock<HashMap<Vec<String>, &'static [&'static str]>> = OnceLock::new();
    let names = NAMES.get_or_init(|| {
        let mut map: HashMap<Vec<String>, Vec<&'static str>> = HashMap::new();
        for (op, list) in UNITS {
            for unit in list.split_whitespace() {
                map.entry(unit.split('_').map(str::to_owned).collect()).or_default().push(op);
            }
        }
        map.into_iter().map(|(k, v)| (k, &*Vec::leak(v))).collect()
    });
    let tokens = unit_tokens(text);
    let (mut units, mut rest, mut i) = (Vec::new(), Vec::new(), 0);
    while i < tokens.len() {
        let found = (1..=4usize.min(tokens.len() - i)).rev().find_map(|n| names.get(&tokens[i..i + n]).map(|q| (n, *q)));
        match found {
            Some((n, quantities)) => {
                let after_number = i > 0 && tokens[i - 1].bytes().all(|b| b.is_ascii_digit() || b == b'.');
                units.push(Unit { name: tokens[i..i + n].to_vec(), quantities, after_number });
                i += n;
            }
            None => {
                rest.push(tokens[i].clone());
                i += 1;
            }
        }
    }
    (units, rest)
}

struct Entry {
    /// Its place in the table.
    at: usize,
    spec: &'static OperationSpec,
    /// Word ids of the operation's phrases, its name and its aliases, each
    /// with the total weight of its words.
    phrases: Vec<(Vec<u32>, f64)>,
    /// `x_to_y`: the words of x and of y.
    converter: Option<(Vec<u32>, Vec<u32>)>,
    /// The operation named the same but for one word, and that word.
    plain: Option<(usize, String)>,
    length: f64,
}

struct Index {
    entries: Vec<Entry>,
    ids: HashMap<String, u32>,
    idf: Vec<f64>,
    /// Per word: the operations that use it, with the weighted count.
    postings: Vec<Vec<(u32, f64)>>,
    average_length: f64,
    position: HashMap<&'static str, usize>,
}

/// Built on the first search, not at start-up.
fn index() -> &'static Index {
    static INDEX: OnceLock<Index> = OnceLock::new();
    INDEX.get_or_init(build)
}

fn build() -> Index {
    let terms: HashMap<&str, &str> = TERMS.lines().filter(|l| !l.starts_with('#')).filter_map(|l| l.split_once('\t')).collect();
    let mut ids: HashMap<String, u32> = HashMap::new();
    let mut id = |w: &str| -> u32 {
        if let Some(&i) = ids.get(w) {
            return i;
        }
        let i = ids.len() as u32;
        ids.insert(w.to_owned(), i);
        i
    };
    let mut set = |text: &str| -> Vec<u32> {
        let mut v: Vec<u32> = words(text).iter().map(|w| id(w)).collect();
        v.sort_unstable();
        v
    };
    let mut entries = Vec::new();
    // Ordered: adding the same numbers in another order changes the last bit, and
    // that decided between equal operations differently in every process (v2.23).
    let mut counts: Vec<BTreeMap<u32, f64>> = Vec::new();
    for (at, spec) in OPERATIONS.iter().enumerate().filter(|(_, s)| s.hidden.is_none()) {
        let mut tf: BTreeMap<u32, f64> = BTreeMap::new();
        let mut add = |list: &[u32], weight: f64| {
            for run in list.chunk_by(|a, b| a == b) {
                *tf.entry(run[0]).or_default() += weight * (run.len() as f64).min(REPEAT_CAP);
            }
        };
        let unique = |mut v: Vec<u32>| {
            v.dedup();
            v
        };
        let spaced = |s: &str| s.replace(['.', '_'], " ");
        let name = spec.opcode.split_once('.').map_or(spec.opcode, |(_, n)| n);
        // Every `date.*` name holds the word people use for the input of finance
        // and other operations too; it says what is given, as an argument does.
        let named = if spec.opcode.starts_with("date.") { name } else { spec.opcode };
        add(&set(&spaced(named)), NAME);
        add(&set(&spaced(&spec.aliases.join(" "))), ALIAS);
        add(&set(&spec.summary.to_lowercase()), SUMMARY);
        add(&set(&spaced(&spec.args.join(" "))), ARGS);
        let own = terms.get(spec.opcode).copied().unwrap_or("");
        add(&set(own), PHRASES);
        let mut phrases: Vec<(Vec<u32>, f64)> = own.split("; ").map(|p| (unique(set(p)), 0.0)).collect();
        phrases.push((unique(set(&spaced(name))), 0.0));
        phrases.extend(spec.aliases.iter().map(|a| (unique(set(&spaced(a))), 0.0)));
        phrases.retain(|(p, _)| !p.is_empty());
        let converter = name.split_once("_to_").map(|(x, y)| (set(&spaced(x)), set(&spaced(y))));
        entries.push(Entry { at, spec, phrases, converter, plain: None, length: tf.values().sum() });
        counts.push(tf);
    }
    let n = entries.len() as f64;
    let mut postings: Vec<Vec<(u32, f64)>> = vec![Vec::new(); ids.len()];
    for (i, tf) in counts.iter().enumerate() {
        for (&w, &c) in tf {
            postings[w as usize].push((i as u32, c));
        }
    }
    let idf: Vec<f64> = postings.iter().map(|p| (1.0 + (n - p.len() as f64 + 0.5) / (p.len() as f64 + 0.5)).ln()).collect();
    for entry in &mut entries {
        for (phrase, total) in &mut entry.phrases {
            *total = phrase.iter().map(|&w| idf[w as usize]).sum();
        }
    }
    let average_length = entries.iter().map(|e| e.length).sum::<f64>() / n;
    let position: HashMap<&'static str, usize> = entries.iter().enumerate().map(|(i, e)| (e.spec.opcode, i)).collect();
    for entry in &mut entries {
        let Some((family, name)) = entry.spec.opcode.split_once('.') else { continue };
        let parts: Vec<&str> = name.split('_').collect();
        entry.plain = (0..parts.len()).find_map(|k| {
            let rest: Vec<&str> = parts.iter().enumerate().filter(|(j, _)| *j != k).map(|(_, p)| *p).collect();
            let sibling = position.get(format!("{family}.{}", rest.join("_")).as_str())?;
            Some((*sibling, words(parts[k]).pop()?))
        });
    }
    Index { entries, ids, idf, postings, average_length, position }
}

/// Whether a word begins like the pattern, in which `0` stands for a digit.
fn shaped(word: &str, pattern: &str) -> bool {
    word.len() >= pattern.len() && word.bytes().zip(pattern.bytes()).all(|(w, p)| if p == b'0' { w.is_ascii_digit() } else { w == p })
}

fn is_date(word: &str) -> bool {
    const MONTHS: &str = "january february march april june july august september october november december";
    shaped(word, "0000-00-00") || (word.len() > 3 && MONTHS.split(' ').any(|m| m == word))
}

/// What the values in a request are, as words: numbers are not matched, but
/// their form says as much as a word does.
fn hints(query: &str) -> Vec<&'static str> {
    let mut out = Vec::new();
    let mut parts = 0;
    // "SHA-3 with 256 bits": the length is part of the name
    let sha3 = ["sha3", "sha-3", "sha 3", "keccak", "fips 202"].iter().any(|n| query.contains(n));
    let sha = sha3 || query.contains("sha");
    for word in query.split_whitespace() {
        let w = word.trim_matches(|c: char| !c.is_ascii_alphanumeric() && c != '+' && c != '-');
        let digits = w.bytes().all(|b| b.is_ascii_digit());
        if is_date(w) {
            out.push("date");
            if w.as_bytes().get(10) == Some(&b't') {
                out.push("timestamp");
            }
        } else if ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"].contains(&w) {
            out.push("weekday");
        } else if shaped(w, "+00:00") || shaped(w, "-00:00") || shaped(w, "utc+0") || shaped(w, "utc-0") {
            out.push("offset");
        } else if shaped(w, "0:00:00") || shaped(w, "00:00:00") {
            out.push("duration");
        } else if sha && (shaped(w, "256") || shaped(w, "384") || shaped(w, "512")) {
            out.push(match (&w[..3], sha3) {
                ("256", true) => "sha3256",
                ("512", true) => "sha3512",
                ("256", _) => "sha256",
                ("384", _) => "sha384",
                _ => "sha512",
            });
        } else if digits && w.len() == 10 && w.starts_with(['1', '2']) {
            out.push("epoch");
        }
        // `2d 4h 30min`
        let unit = w.trim_start_matches(|c: char| c.is_ascii_digit());
        if unit.len() < w.len() && ["d", "h", "hr", "m", "min", "s", "sec"].contains(&unit) {
            parts += 1;
        }
    }
    if parts >= 2 {
        out.push("duration");
    }
    out
}

/// Whether the request holds two dates, or speaks of the time between dates.
fn two_dates(query: &str) -> bool {
    let words = || query.split(|c: char| !c.is_ascii_alphanumeric() && c != '-');
    if words().filter(|w| is_date(w)).count() >= 2 {
        return true;
    }
    words().skip_while(|w| *w != "between").any(|w| w == "dates")
}

/// The text before and after the first of the words to, into, in, as.
fn split_direction(text: &str) -> Option<(&str, &str)> {
    let mut start = None;
    for (i, c) in text.char_indices().chain([(text.len(), ' ')]) {
        match (start, c.is_alphanumeric()) {
            (None, true) => start = Some(i),
            (Some(s), false) => {
                if matches!(&text[s..i], "to" | "into" | "in" | "as") {
                    return Some((&text[..s], &text[i..]));
                }
                start = None;
            }
            _ => {}
        }
    }
    None
}

/// Places in the table of the visible operations for a request, best first; at
/// most `limit`.
pub fn search(query: &str, limit: usize) -> Vec<usize> {
    let index = index();
    let query = normalise(query);
    let (text, formula) = without_formulas(&query);
    let (units, rest) = units_in(&text);
    let content = words(&text);
    let mut score = vec![0.0f64; index.entries.len()];

    // weight of each request word, by word id
    let mut weight = vec![0.0f64; index.idf.len()];
    let mut asked: Vec<u32> = Vec::new();
    for w in &content {
        let Some(&i) = index.ids.get(w) else { continue };
        if weight[i as usize] > 0.0 {
            continue;
        }
        let measured = units.iter().any(|u| u.after_number && u.name.iter().any(|x| stem(x) == *w));
        weight[i as usize] = index.idf[i as usize] * if measured { UNIT_AFTER_NUMBER } else { 1.0 };
        asked.push(i);
    }
    for hint in hints(&query) {
        let Some(&i) = index.ids.get(&stem(hint)) else { continue };
        if weight[i as usize] == 0.0 {
            weight[i as usize] = index.idf[i as usize] * HINT;
            asked.push(i);
        }
    }
    let total: f64 = asked.iter().map(|&w| weight[w as usize]).sum();
    if total > 0.0 {
        for &w in &asked {
            for &(entry, tf) in &index.postings[w as usize] {
                let e = &index.entries[entry as usize];
                let saturated = tf * (K1 + 1.0) / (tf + K1 * (1.0 - B + B * e.length / index.average_length));
                score[entry as usize] += weight[w as usize] * (saturated + COVER) / total;
            }
        }
        let ids_of = |s: &str| -> Vec<u32> { words(s).iter().filter_map(|w| index.ids.get(w).copied()).collect() };
        let direction = split_direction(&text).map(|(a, b)| (ids_of(a), ids_of(b)));
        let meets = |a: &[u32], b: &[u32]| a.iter().any(|w| b.contains(w));
        for (s, e) in score.iter_mut().zip(&index.entries).filter(|(s, _)| **s > 0.0) {
            let best = e
                .phrases
                .iter()
                .map(|(p, own)| 2.0 * p.iter().map(|&w| weight[w as usize]).sum::<f64>() / (own + total))
                .fold(0.0, f64::max);
            *s += PHRASE * best;
            if let (Some((before, after)), Some((x, y))) = (&direction, &e.converter) {
                if meets(before, x) && meets(after, y) {
                    *s += DIRECTION;
                } else if meets(before, y) && meets(after, x) {
                    *s -= DIRECTION;
                }
            }
        }
    }
    if two_dates(&query) {
        for i in PERIODS.iter().filter_map(|o| index.position.get(o)) {
            if score[*i] > 0.0 {
                score[*i] += PERIOD;
            }
        }
    }
    conversions(index, &text, &units, &rest, &mut score);
    // "1-3/8 inch in mm": a fraction of an inch is not a plain length
    let inch = units.iter().any(|u| u.after_number && matches!(u.name[0].as_str(), "inch" | "in"));
    if inch && units.iter().any(|u| u.quantities.contains(&"unit.length") && !u.after_number) && text.split_whitespace().any(is_fraction) {
        if let Some(&i) = index.position.get("unit.inch_fraction_to_mm") {
            score[i] += 2.0 * CONVERSION;
        }
    }
    if formula && content.iter().all(|w| ["work", "formula", "precision", "full", "evaluat", "result", "answer", "solv"].contains(&w.as_str())) {
        if let Some(&i) = index.position.get("expr.eval") {
            score[i] += FORMULA;
        }
    }

    let mut order: Vec<usize> = (0..score.len()).filter(|&i| score[i] > 0.0).collect();
    order.sort_by(|&a, &b| score[b].total_cmp(&score[a]).then(a.cmp(&b)));
    let Some(&first) = order.first() else { return Vec::new() };
    let floor = KEEP * score[first];
    // `annuity_due_pv` is the special case of `annuity_pv`: without a word in the
    // request that only the special case knows, the plain operation is first.
    let knows = |entry: usize, w: u32| index.postings[w as usize].iter().any(|&(e, _)| e as usize == entry);
    if let Some((plain, word)) = &index.entries[first].plain
        && !content.contains(word)
        && !asked.iter().any(|&w| knows(first, w) && !knows(*plain, w))
        && let Some(at) = order.iter().position(|i| i == plain)
    {
        order[..=at].rotate_right(1);
    }
    order.into_iter().take_while(|&i| score[i] >= floor).take(limit).map(|i| index.entries[i].at).collect()
}

/// Two different units of one quantity and a word such as `to`: the request is
/// a conversion, the more surely the less else it says.
fn conversions(index: &Index, text: &str, units: &[Unit], rest: &[String], score: &mut [f64]) {
    let asks = text.split(|c: char| !c.is_alphanumeric()).any(|w| {
        ["to", "in", "into", "as", "from", "convert", "many", "equal", "equals", "versus", "vs"].contains(&w)
    });
    if !asks || units.len() < 2 {
        return;
    }
    let others = words(&rest.join(" ")).iter().filter(|w| !["convert", "chang", "writ", "express"].contains(&w.as_str())).count();
    let has = |q: &str| units.iter().any(|u| u.quantities.contains(&q));
    for (op, _) in UNITS {
        // minutes and seconds beside degrees are parts of an angle
        if *op == "unit.time" && has("unit.angle") {
            continue;
        }
        // fractional inches have their own converters
        if *op == "unit.length" && rest.iter().any(|w| w.starts_with("fraction")) {
            continue;
        }
        let mut names: Vec<&Vec<String>> = units.iter().filter(|u| u.quantities.contains(op)).map(|u| &u.name).collect();
        names.sort();
        names.dedup();
        if names.len() >= 2 {
            if let Some(&i) = index.position.get(op) {
                score[i] += CONVERSION / (1.0 + 0.5 * others as f64);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn first(query: &str) -> &'static str {
        search(query, 5).first().map_or("", |&i| OPERATIONS[i].opcode)
    }

    #[test]
    fn every_visible_operation_has_terms_and_every_line_an_operation() {
        let listed: Vec<&str> = TERMS.lines().filter(|l| !l.starts_with('#')).map(|l| l.split_once('\t').expect("tab").0).collect();
        let mut visible: Vec<&str> = OPERATIONS.iter().filter(|s| s.hidden.is_none()).map(|s| s.opcode).collect();
        visible.sort_unstable();
        assert_eq!(listed, visible, "find_terms.tsv: one line per visible operation, sorted");
        assert!(TERMS.is_ascii());
    }

    /// Every hash map of a process has its own order, so two builds differ in
    /// whatever depends on one.
    #[test]
    fn the_index_is_the_same_in_every_process() {
        let bits = |index: &Index| {
            let lengths: Vec<u64> = index.entries.iter().map(|e| e.length.to_bits()).collect();
            let weights: Vec<u64> = index.idf.iter().map(|w| w.to_bits()).collect();
            (lengths, weights, index.average_length.to_bits(), index.postings.clone())
        };
        assert!(bits(&build()) == bits(&build()));
    }

    #[test]
    fn words_are_stemmed_the_same_way_on_both_sides() {
        assert_eq!(words("balancing the balanced balances"), ["balanc", "balanc", "balanc"]);
        assert_eq!(words("2 bodies, 3d meshes x1"), ["bodi", "3d", "mesh", "x"]);
        assert_eq!(words("stopped falling"), ["stop", "fall"]);
    }

    #[test]
    fn formulas_units_and_percent_are_read_as_such() {
        let cut = |q: &str| without_formulas(&normalise(q));
        assert_eq!(cut("root of x^3 - 2x - 5 near 2"), ("root of near 2".into(), true));
        assert_eq!(cut("1-3/8 inch in mm"), ("1-3/8 inch in mm".into(), false));
        assert_eq!(cut("60 km/h to mph"), ("60 km/h to mph".into(), false));
        assert_eq!(cut("points (1,2) and (4,6)").1, false);
        assert_eq!(normalise("15% of 1,250"), "15 percent  of 1250");
        assert_eq!(unit_tokens("5kg at 3.5 m/s2, ft-lbs"), ["5", "kg", "at", "3.5", "m/s2", "ft-lb"]);
    }

    #[test]
    fn values_hint_at_what_they_are() {
        for (q, want) in [
            ("due 2026-05-10, a friday", vec!["date", "weekday"]),
            ("2026-05-12t16:00:00-07:00 at +05:30?", vec!["date", "timestamp", "offset"]),
            ("a time of 3:42:18.6", vec!["duration"]),
            ("2d 4h 30min", vec!["duration"]),
            ("exp 1893456000", vec!["epoch"]),
            ("5 m of 2x4 at 20 deg, 12345", vec![]),
            ("sha-3 with 256 bits", vec!["sha3256"]),
            ("512-bit sha2", vec!["sha512"]),
            ("256 levels", vec![]),
            ("\u{e9}t\u{e9} \u{1f600} +0", vec![]),
        ] {
            assert_eq!(hints(q), want, "{q}");
        }
    }

    #[test]
    fn digits_of_a_name_are_kept() {
        assert_eq!(words("sha-256 of a base 64 text"), ["sha256", "base64", "text"]);
        assert_eq!(words("sha3-512, md5, base64url"), ["sha3512", "md5", "base64url"]);
        assert_eq!(words("base10 x2"), ["bas", "x"]);
        assert_eq!(first("sha3-256 of a string"), "hash.sha3_256");
    }

    #[test]
    fn a_pair_of_dates_is_seen() {
        for q in ["days between 2024-01-01 and 2024-03-01", "from january 3 to march 5", "weeks between these dates"] {
            assert!(two_dates(q), "{q}");
        }
        for q in ["30 days after 2024-01-01", "distance between two points", "dates of the project between", "may i march in may"] {
            assert!(!two_dates(q), "{q}");
        }
        assert_eq!(first("how many weeks between two dates"), "date.diff");
        assert_eq!(first("days between two dates under 30/360"), "fin.day_count");
    }

    #[test]
    fn requests_find_their_operation() {
        for (query, op) in [
            ("(2 + 3) * 4 / 5", "expr.eval"),
            ("what is sqrt(16) + 2^5", "expr.eval"),
            ("25 yards in metres", "unit.length"),
            ("how many psi is 2.5 bar", "unit.pressure"),
            ("100 F to celsius", "unit.temp"),
            ("convert 5/16 inch to mm", "unit.inch_fraction_to_mm"),
            ("how long until my savings double at 4%", "fin.rule72"),
        ] {
            assert_eq!(first(query), op, "{query:?}");
        }
    }

    #[test]
    fn odd_requests_are_answered() {
        for query in ["", " ", "%", "^", "((((", "1/", "/1", "=", "\u{1F600}", "é^2", "sin(", "日本語 (", "a.b.c", "...", "-", "x_to_y"] {
            let _ = search(query, 5);
        }
        assert!(search("xyzzy plugh", 5).is_empty());
    }
}
