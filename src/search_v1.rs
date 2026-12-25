//! The whole-query search of v1.2 to v1.4, answered from an index.
//!
//! `registry_v14::search` and the layers below it are frozen, and read every
//! operation's text on every request. This gives the same operations in the
//! same order; the tests hold it to the frozen functions.

use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;

use crate::registry_v12;
use crate::registry_v13::{V12_BUILTIN_COUNT, V13_TRANSFORMER_COUNT};
use crate::registry_v14::{resolve, OperationSpec, OPERATIONS};

/// Where the operations of v1.4 begin, after those of v1.2 and v1.3.
const V14_START: usize = V12_BUILTIN_COUNT + V13_TRANSFORMER_COUNT;

/// Copied from `registry_v14`, where it is private.
const SEMANTIC_HINTS: &[(&str, &str)] = &[
    ("solve linear equation", "alg.linear_root"),
    ("linear equation", "alg.linear_root"),
    ("ax plus b", "alg.linear_root"),
    ("system of equations", "linalg.solve"),
    ("simultaneous equations", "linalg.solve"),
    ("solve linear system", "linalg.solve"),
    ("matrix solve", "linalg.solve"),
    ("solve proportion", "alg.proportion"),
    ("rule of three", "alg.proportion"),
    ("ratio proportion", "alg.proportion"),
    ("round significant figures", "num.round_sigfig"),
    ("round to significant figures", "num.round_sigfig"),
    ("significant figures", "num.round_sigfig"),
    ("quadratic equation", "alg.quadratic_roots"),
    ("solve quadratic", "alg.quadratic_roots"),
    ("greatest common divisor", "alg.gcd_many"),
    ("least common multiple", "alg.lcm_many"),
    ("prime factorization", "alg.prime_factors"),
    ("matrix inverse", "mat.inverse"),
    ("invert matrix", "mat.inverse"),
    ("matrix determinant", "mat.det"),
    ("calculate average", "stat.mean"),
    ("average of numbers", "stat.mean"),
    ("arithmetic mean", "stat.mean"),
    ("calculate median", "stat.median"),
    ("standard deviation", "stat.std"),
    ("correlation coefficient", "stat.correlation"),
    ("percentage change", "pct.change"),
    ("percent increase", "pct.increase"),
    ("percent decrease", "pct.decrease"),
    ("compound annual growth rate", "fin.cagr"),
    ("loan payment", "fin.loan_payment"),
    ("linear interpolation", "math.lerp"),
    ("matrix multiplication", "mat.mul"),
    ("matrix rank", "mat.rank"),
    ("numerical integration", "num.integrate"),
    ("bisection root", "num.bisect"),
];

struct Index {
    specs: Vec<&'static OperationSpec>,
    /// Name, aliases and summary in lower case.
    lower: Vec<(String, Vec<String>, String)>,
    /// The operations that have three given bytes in a row in one of those.
    triples: HashMap<[u8; 3], Vec<usize>>,
    words: HashMap<String, Vec<usize>>,
    /// Families of v1.2.
    families: HashSet<&'static str>,
    hints: Vec<(Vec<String>, &'static OperationSpec)>,
}

fn add<K: std::hash::Hash + Eq>(map: &mut HashMap<K, Vec<usize>>, key: K, i: usize) {
    let list = map.entry(key).or_default();
    if list.last() != Some(&i) {
        list.push(i);
    }
}

fn index() -> &'static Index {
    static INDEX: OnceLock<Index> = OnceLock::new();
    INDEX.get_or_init(|| {
        let specs: Vec<&'static OperationSpec> = OPERATIONS.iter().collect();
        let mut lower = Vec::with_capacity(specs.len());
        let (mut triples, mut words) = (HashMap::new(), HashMap::new());
        for (i, spec) in specs.iter().enumerate() {
            let aliases: Vec<String> = spec.aliases.iter().map(|a| a.to_ascii_lowercase()).collect();
            let text = (spec.opcode.to_ascii_lowercase(), aliases, spec.summary.to_ascii_lowercase());
            for part in text.1.iter().chain([&text.0, &text.2]) {
                for w in part.as_bytes().windows(3) {
                    add(&mut triples, [w[0], w[1], w[2]], i);
                }
                for w in tokens(part) {
                    add(&mut words, w, i);
                }
            }
            lower.push(text);
        }
        let families = specs[..V12_BUILTIN_COUNT].iter().filter_map(|s| s.opcode.split_once('.')).map(|(f, _)| f).collect();
        let hints = SEMANTIC_HINTS.iter().filter_map(|(phrase, target)| Some((tokens(phrase), resolve(target)?))).collect();
        Index { specs, lower, triples, words, families, hints }
    })
}

impl Index {
    /// Every operation whose text contains the query is among these, in order.
    fn candidates(&self, q: &str) -> Vec<usize> {
        if q.len() < 3 {
            return (0..self.specs.len()).collect();
        }
        let lists = q.as_bytes().windows(3).map(|w| self.triples.get(w).map_or(&[][..], Vec::as_slice));
        lists.min_by_key(|l| l.len()).unwrap_or_default().to_vec()
    }

    /// The operations that have every one of the words.
    fn with_words(&self, words: &[String]) -> Vec<usize> {
        let mut lists: Vec<&[usize]> = words.iter().map(|w| self.words.get(w).map_or(&[][..], Vec::as_slice)).collect();
        lists.sort_by_key(|l| l.len());
        let Some((first, rest)) = lists.split_first() else { return Vec::new() };
        first.iter().copied().filter(|i| rest.iter().all(|l| l.binary_search(i).is_ok())).collect()
    }

    /// 0 for the name or an alias, 1 for the start of one, 2 for a part.
    fn score(&self, i: usize, q: &str) -> Option<u8> {
        let (opcode, aliases, summary) = &self.lower[i];
        let names = || aliases.iter().chain([opcode]);
        if names().any(|n| n == q) {
            Some(0)
        } else if names().any(|n| n.starts_with(q)) {
            Some(1)
        } else if summary.contains(q) || names().any(|n| n.contains(q)) {
            Some(2)
        } else {
            None
        }
    }
}

fn tokens(text: &str) -> Vec<String> {
    text.split(|c: char| !c.is_ascii_alphanumeric()).filter(|t| !t.is_empty()).map(str::to_ascii_lowercase).collect()
}

fn push(out: &mut Vec<&'static OperationSpec>, spec: &'static OperationSpec, limit: usize) {
    if out.len() < limit && !out.iter().any(|s| s.opcode == spec.opcode) {
        out.push(spec);
    }
}

/// `registry_v12::search`: a query with the name of a family looks only there,
/// and only lower-case text of the registry matches a part.
fn v12(index: &Index, query: &str, q: &str, candidates: &[usize], limit: usize) -> Vec<&'static OperationSpec> {
    let family = q.split_once('.').map_or(q, |(f, _)| f);
    let family = index.families.get(family);
    let owner = registry_v12::resolve(query).map(|s| s.opcode);
    let mut scored: Vec<(u8, bool, &'static OperationSpec)> = candidates
        .iter()
        .take_while(|&&i| i < V12_BUILTIN_COUNT)
        .map(|&i| index.specs[i])
        .filter(|s| family.is_none_or(|f| s.opcode.split_once('.').is_some_and(|(x, _)| x == *f)))
        .filter_map(|s| {
            let names = || s.aliases.iter().chain([&s.opcode]);
            let score = if names().any(|n| n.eq_ignore_ascii_case(q)) {
                0
            } else if names().any(|n| n.starts_with(q)) {
                1
            } else if s.summary.contains(q) || names().any(|n| n.contains(q)) {
                2
            } else {
                return None;
            };
            Some((score, owner != Some(s.opcode), s))
        })
        .collect();
    scored.sort_by_key(|(score, other, spec)| (*score, *other, spec.opcode));
    scored.into_iter().take(limit).map(|(_, _, spec)| spec).collect()
}

/// The same answer as `registry_v14::search`.
pub fn search(query: &str, limit: usize) -> Vec<&'static OperationSpec> {
    let raw = query.trim();
    if limit == 0 || raw.is_empty() {
        return Vec::new();
    }
    let index = index();
    let q = raw.to_ascii_lowercase();
    let q_words = tokens(raw);
    let candidates = index.candidates(&q);
    let mut out = Vec::new();

    if let Some(spec) = resolve(raw) { push(&mut out, spec, limit); }

    for (words, spec) in &index.hints {
        if words.iter().all(|w| q_words.contains(w)) { push(&mut out, spec, limit); }
    }

    // v1.3: the transformer operations first when asked for by family
    let mut transformer: Vec<(u8, &'static OperationSpec)> = candidates
        .iter()
        .filter(|&&i| (V12_BUILTIN_COUNT..V14_START).contains(&i))
        .filter_map(|&i| Some((index.score(i, &q)?, index.specs[i])))
        .collect();
    transformer.sort_by_key(|(score, spec)| (*score, spec.opcode));
    let transformer = transformer.into_iter().take(limit).map(|(_, spec)| spec);
    let family = q == "xfmr" || q.starts_with("xfmr.");
    let room = if family { limit - transformer.len() } else { limit };
    let plain = v12(index, raw, &q, &candidates, room);
    let mut v13 = Vec::new();
    if family {
        transformer.chain(plain).for_each(|s| push(&mut v13, s, limit));
    } else {
        plain.into_iter().chain(transformer).for_each(|s| push(&mut v13, s, limit));
    }
    for spec in v13 { push(&mut out, spec, limit); }

    let by_words = index.with_words(&q_words);
    let mut v14: Vec<(u8, &'static OperationSpec)> = (V14_START..index.specs.len())
        .filter_map(|i| Some((index.score(i, &q).or(by_words.contains(&i).then_some(3))?, index.specs[i])))
        .collect();
    v14.sort_by_key(|(score, spec)| (*score, spec.opcode));
    for (_, spec) in v14 { push(&mut out, spec, limit); }

    if q_words.len() >= 2 && out.len() < limit {
        let mut rest: Vec<&'static OperationSpec> = by_words.iter().map(|&i| index.specs[i]).collect();
        rest.sort_by_key(|spec| spec.opcode);
        for spec in rest { push(&mut out, spec, limit); }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::registry_v14 as frozen;

    /// Queries made of the registry's own text, whole and in parts. All of them
    /// in a release build; the frozen search is slow in a debug build.
    #[test]
    fn same_answer_as_the_frozen_search() {
        let mut queries: Vec<String> = [
            "", " ", ".", "a", "of", "e.", "xfmr", "XFMR.", "xfmr.c", "xfmr loss", "stat.", "Stat.Mean", " mean ", "nosuch.mean",
            "unit.m", "\u{e9}", "m\u{b2}", "a a", "mean of", "of mean", "3x3", "solve for x", "transformer loss", "x + b",
        ]
        .map(String::from)
        .to_vec();
        queries.extend(SEMANTIC_HINTS.iter().map(|(p, _)| format!("please {p}")));
        for (i, spec) in OPERATIONS.iter().enumerate() {
            let words = tokens(spec.summary);
            queries.push(spec.opcode.to_string());
            queries.push(spec.opcode[..spec.opcode.len() - 1].to_uppercase());
            queries.push(spec.opcode.replace(['.', '_'], " "));
            queries.push(spec.summary.to_string());
            queries.extend(spec.aliases.iter().map(|a| a.to_string()));
            queries.extend(words.get(i % words.len().max(1)).cloned());
            queries.push(words.iter().rev().step_by(2).take(2).cloned().collect::<Vec<_>>().join(" "));
            queries.extend(spec.summary.get(i % 7..i % 7 + 4).map(String::from));
        }
        let step = if cfg!(debug_assertions) { 29 } else { 1 };
        for q in queries.iter().enumerate().filter(|(i, _)| *i < 70 || i % step == 0).map(|(_, q)| q) {
            for limit in [0, 1, 5, 23, 5000] {
                let names = |v: Vec<&'static OperationSpec>| v.iter().map(|s| s.opcode).collect::<Vec<_>>();
                assert_eq!(names(search(q, limit)), names(frozen::search(q, limit)), "{q:?} {limit}");
            }
        }
    }
}
