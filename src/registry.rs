//! Looks operations up by name in the one table of them, `operations.rs`.
//!
//! Until v2.23 this was three frozen layers (v1.2, v1.3, v1.4; now in
//! `src/legacy/`, compiled for the tests here) under a fourth with overlays.

use std::collections::HashMap;
use std::hash::BuildHasherDefault;
use std::sync::OnceLock;

use serde_json::Value;

pub use crate::operations::OPERATIONS;

/// The answer of a module to an opcode: `None` when it leaves it to the next.
pub type Module = fn(&str, &[Value]) -> Option<Result<Value, &'static str>>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OperationSource {
    BuiltIn,
    Formula,
    Composite,
    Wasm,
}

/// One row of the table.
#[derive(Debug, Clone, Copy)]
pub struct OperationSpec {
    pub opcode: &'static str,
    pub aliases: &'static [&'static str],
    pub args: &'static [&'static str],
    pub returns: &'static str,
    pub summary: &'static str,
    pub source: OperationSource,
    /// `c` and `k` of `yk.spec`; the scheduler estimates work from the cost.
    pub capability: &'static str,
    pub cost: &'static str,
    /// The code that computes it.
    pub run: Module,
    /// Asked before `run`: corrections of a v1 operation.
    pub fixed: &'static [Module],
    /// Positions of arguments that must not be negative.
    pub nonneg: &'static [usize],
    /// The operation `yk.find` shows instead, and the arguments that make it
    /// give the same result. A hidden operation still resolves and runs.
    pub hidden: Option<(&'static str, &'static [&'static str])>,
    /// The v1.2 summary, which the whole-query search still matches.
    pub was: Option<&'static str>,
}

#[allow(clippy::too_many_arguments)] // the columns of the table
pub(crate) const fn op(
    opcode: &'static str,
    aliases: &'static [&'static str],
    args: &'static [&'static str],
    returns: &'static str,
    capability: &'static str,
    cost: &'static str,
    run: Module,
    summary: &'static str,
) -> OperationSpec {
    OperationSpec {
        opcode,
        aliases,
        args,
        returns,
        summary,
        source: OperationSource::BuiltIn,
        capability,
        cost,
        run,
        fixed: &[],
        nonneg: &[],
        hidden: None,
        was: None,
    }
}

impl OperationSpec {
    pub(crate) const fn fixed(mut self, modules: &'static [Module]) -> Self {
        self.fixed = modules;
        self
    }

    pub(crate) const fn nonneg(mut self, positions: &'static [usize]) -> Self {
        self.nonneg = positions;
        self
    }

    pub(crate) const fn hidden(mut self, canonical: &'static str, extra: &'static [&'static str]) -> Self {
        self.hidden = Some((canonical, extra));
        self
    }

    pub(crate) const fn was(mut self, summary: &'static str) -> Self {
        self.was = Some(summary);
        self
    }
}

/// Names that two operations declare and that mean the second one: the error
/// between two lists, not the statistic of a fitted line (v2.3). Until then
/// `mae([1,2,3,4],[2,4,5,8])` gave 0.35 instead of 2.25. The `reg.*`
/// operations keep their full names.
pub const SHARED_NAMES: &[(&str, &str)] = &[
    ("mae", "stat.mae"),
    ("mse", "stat.mse"),
    ("rmse", "stat.rmse"),
    ("sse", "stat.sse"),
    ("residuals", "stat.residuals"),
];

/// Hash of an operation name, eight bytes at a time. The standard hash resists
/// input chosen to collide in a growing table; here the table is fixed when the
/// program is built, so no input can fill it.
#[derive(Default)]
struct NameHasher(u64);

impl NameHasher {
    fn mix(&mut self, word: u64) {
        let product = u128::from(self.0 ^ word) * 0x9e37_79b9_7f4a_7c15;
        self.0 = (product as u64) ^ ((product >> 64) as u64);
    }
}

impl std::hash::Hasher for NameHasher {
    fn write(&mut self, bytes: &[u8]) {
        let (words, rest) = bytes.as_chunks::<8>();
        for word in words {
            self.mix(u64::from_le_bytes(*word));
        }
        let mut last = [0u8; 8];
        last[..rest.len()].copy_from_slice(rest);
        // the length tells apart names that differ in trailing zero bytes only
        self.mix(u64::from_le_bytes(last) ^ (bytes.len() as u64).rotate_left(56));
    }

    /// The end mark of `str`; the length is in the hash already.
    fn write_u8(&mut self, _: u8) {}

    fn finish(&self) -> u64 {
        self.0
    }
}

type Names<K> = HashMap<K, usize, BuildHasherDefault<NameHasher>>;

/// Name or alias -> position in the table; the first operation to declare a
/// name owns it.
fn names() -> &'static Names<&'static str> {
    static NAMES: OnceLock<Names<&'static str>> = OnceLock::new();
    NAMES.get_or_init(|| {
        let mut map = Names::default();
        for (i, spec) in OPERATIONS.iter().enumerate() {
            for name in std::iter::once(&spec.opcode).chain(spec.aliases) {
                map.entry(*name).or_insert(i);
            }
        }
        map
    })
}

/// The same in lower case, for a name written in another case.
fn lower_names() -> &'static Names<String> {
    static NAMES: OnceLock<Names<String>> = OnceLock::new();
    NAMES.get_or_init(|| {
        let mut map = Names::default();
        for (i, spec) in OPERATIONS.iter().enumerate() {
            for name in std::iter::once(&spec.opcode).chain(spec.aliases) {
                map.entry(name.to_ascii_lowercase()).or_insert(i);
            }
        }
        map
    })
}

/// Position of the operation that first declared the name, in any case and
/// with spaces around it.
pub(crate) fn first_owner(name: &str) -> Option<usize> {
    let raw = name.trim();
    names().get(raw).or_else(|| lower_names().get(&raw.to_ascii_lowercase())).copied()
}

/// `resolve` for the names as they are written in the table, `SHARED_NAMES`
/// applied: what nearly every request uses.
fn exact() -> &'static Names<&'static str> {
    static NAMES: OnceLock<Names<&'static str>> = OnceLock::new();
    NAMES.get_or_init(|| {
        let mut map = names().clone();
        for (name, target) in SHARED_NAMES {
            map.insert(name, names()[target]);
        }
        map
    })
}

/// The operation a name, alias or other spelling of one means.
pub fn resolve(name: &str) -> Option<&'static OperationSpec> {
    let i = match exact().get(name) {
        Some(i) => *i,
        None => {
            let raw = name.trim();
            match SHARED_NAMES.iter().find(|(shared, _)| shared.eq_ignore_ascii_case(raw)) {
                Some((_, target)) => names()[target],
                None => first_owner(raw)?,
            }
        }
    };
    OPERATIONS.get(i)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::registry_v14 as frozen;
    use std::collections::HashSet;

    /// `resolve` of v2.23: the shared names as written, then v1.4, then the
    /// operations added since, in any case.
    /// The one difference is meant: v2.3 to v2.23 read `MAE` as `reg.mae`.
    fn layered(name: &str) -> Option<&'static str> {
        if let Some((_, target)) = SHARED_NAMES.iter().find(|(shared, _)| *shared == name.trim().to_ascii_lowercase()) {
            return Some(target);
        }
        let raw = name.trim();
        let added = &OPERATIONS[frozen::BUILTIN_COUNT..];
        let named = |same: fn(&str, &str) -> bool| {
            added.iter().find(|s| same(s.opcode, raw) || s.aliases.iter().any(|a| same(a, raw))).map(|s| s.opcode)
        };
        frozen::resolve(name).map(|s| s.opcode).or_else(|| named(|a, b| a == b)).or_else(|| named(str::eq_ignore_ascii_case))
    }

    #[test]
    fn every_spelling_means_what_it_did_in_the_layers() {
        let mut spellings: Vec<String> = ["", " ", "nope.nothing", "MATH.ADD", "Fillet", ".", "mae ", "\u{e9}"].map(String::from).to_vec();
        for spec in OPERATIONS {
            for name in std::iter::once(&spec.opcode).chain(spec.aliases) {
                spellings.extend([name.to_string(), name.to_ascii_uppercase(), name.to_ascii_lowercase(), format!(" {name} "), format!("{name}x")]);
            }
        }
        for name in &spellings {
            assert_eq!(resolve(name).map(|s| s.opcode), layered(name), "{name:?}");
        }
    }

    /// The rows of v1 keep their v1 columns; only argument names that v1.2 left
    /// as `args...` and the summaries changed.
    #[test]
    fn rows_of_v1_are_the_frozen_ones() {
        for (row, old) in OPERATIONS.iter().zip(frozen::OPERATIONS.iter()) {
            assert_eq!((row.opcode, row.aliases, row.returns), (old.opcode, old.aliases, old.returns));
            assert_eq!(row.was.unwrap_or(row.summary), old.summary, "{}", row.opcode);
            assert!(row.args == old.args || old.args == ["args..."], "{}", row.opcode);
            assert_eq!(row.capability, frozen::capability_code(row.opcode), "{}", row.opcode);
            assert_eq!(row.cost, frozen::cost_code(row.opcode), "{}", row.opcode);
        }
    }

    #[test]
    fn rows_are_well_formed() {
        assert_eq!(OPERATIONS.len(), 1691);
        let opcodes: HashSet<&str> = OPERATIONS.iter().map(|s| s.opcode).collect();
        assert_eq!(opcodes.len(), OPERATIONS.len(), "an opcode twice");
        let is_name = |s: &str| {
            // `?` marks an argument that may be left out; {e,v?} is an expression
            let s = s.strip_suffix('?').unwrap_or(s);
            s == "{e,v?}" || s.len() <= 24 && s.starts_with(|c: char| c.is_ascii_alphabetic())
                && s.chars().all(|c| c.is_ascii_alphanumeric() || c == '_')
        };
        for (i, spec) in OPERATIONS.iter().enumerate() {
            let op = spec.opcode;
            assert_eq!(resolve(op).map(|s| s.opcode), Some(op));
            assert!(spec.args.iter().all(|a| !a.contains("...")), "{op}: arguments without names");
            assert!(["1", "n", "h", "n3", "c"].contains(&spec.cost) && ["d", "dv", "ed", "dc"].contains(&spec.capability), "{op}");
            assert!(spec.nonneg.iter().all(|&p| p < spec.args.len()), "{op}: guarded position");
            assert!(!spec.summary.is_empty() && spec.summary.len() <= 160 && spec.summary.is_ascii(), "{op}: summary");
            if let Some((canonical, _)) = spec.hidden {
                let shown = resolve(canonical).expect(canonical);
                assert!(shown.opcode == canonical && shown.hidden.is_none(), "{op} -> {canonical}");
            }
            if i >= frozen::BUILTIN_COUNT {
                assert!(spec.args.iter().all(|a| is_name(a)), "{op}: argument names");
                assert!(spec.was.is_none() && spec.hidden.is_none(), "{op}: only v1 left these");
                // the check of digits is shared by all of `int.*` and `net.*`
                assert!(spec.fixed.is_empty() || op.starts_with("int.") || op.starts_with("net."), "{op}: correct the code itself");
            }
        }
    }

    #[test]
    fn shared_names_mean_the_error_between_two_lists() {
        for (name, target) in SHARED_NAMES {
            for spelling in [name.to_string(), name.to_uppercase(), format!(" {name} ")] {
                assert_eq!(resolve(&spelling).expect("name").opcode, *target, "{spelling:?}");
            }
            // the regression versions keep their full names
            let reg = target.replace("stat.", "reg.");
            assert_eq!(resolve(&reg).expect("reg").opcode, reg);
        }
    }

    #[test]
    fn names_hash_apart() {
        use std::hash::BuildHasher;
        let hash = |s: &str| BuildHasherDefault::<NameHasher>::default().hash_one(s);
        let names: Vec<&str> = names().keys().copied().collect();
        let full: HashSet<u64> = names.iter().map(|n| hash(n)).collect();
        assert_eq!(full.len(), names.len());
        // the table picks a slot by the low bits and tells names apart in it by the top seven
        let slots: HashSet<u64> = names.iter().map(|n| hash(n) % 8192).collect();
        assert!(slots.len() * 10 > names.len() * 7, "{} of {}", slots.len(), names.len());
        let tags: HashSet<u64> = names.iter().map(|n| hash(n) >> 57).collect();
        assert_eq!(tags.len(), 128);
        assert_ne!(hash("a"), hash("a\0"));
    }
}
