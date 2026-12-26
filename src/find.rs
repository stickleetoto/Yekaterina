//! `yk.find`: which operations a request may mean, best first.
//!
//! In order: the operation the request names, curated phrases, operations whose
//! text holds the whole request, the ranking for plain English (`find_v2`), and
//! operations added since v1.4 whose text holds the whole request. A hidden
//! operation is shown as the one that replaces it.
//!
//! The whole-query part gives what the search functions of v1.2 to v1.4 gave, in
//! their order, but from an index: they read every operation's text on every
//! request. The tests hold it to the frozen functions.

use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;

use crate::find_v2;
use crate::registry::{first_owner, resolve, OperationSpec, OPERATIONS};

/// Where the operations of v1.3, of v1.4 and of later versions begin: each
/// group is searched by its own rule.
const V13: usize = 1410;
const V14: usize = 1425;
const ADDED: usize = 1429;

/// Phrases of CAD requests. A phrase matches when its words appear in the
/// request in the same order (so "inch fraction to mm" and "mm to inch
/// fraction" stay apart).
const PHRASES: &[(&str, &str)] = &[
    ("line intersection", "geo.line_intersection"),
    ("intersection of lines", "geo.line_intersection"),
    ("intersection point", "geo.line_intersection"),
    ("segment intersection point", "geo.segment_intersection"),
    ("line circle intersection", "geo.line_circle_intersection"),
    ("circle circle intersection", "geo.circle_circle_intersection"),
    ("two circles intersect points", "geo.circle_circle_intersection"),
    ("circle through three points", "geo.circle_from_3_points"),
    ("circle from 3 points", "geo.circle_from_3_points"),
    ("tangent points", "geo.tangent_points"),
    ("tangent line circle", "geo.tangent_points"),
    ("fillet", "geo.fillet"),
    ("closest point segment", "geo.closest_point_on_segment"),
    ("nearest point segment", "geo.closest_point_on_segment"),
    ("bulge", "geo.bulge_to_arc"),
    ("dxf arc", "geo.bulge_to_arc"),
    ("rotate points", "geo.rotate_points"),
    ("scale points", "geo.scale_points"),
    ("mirror points", "geo.mirror_points"),
    ("reflect points", "geo.mirror_points"),
    ("translate points", "geo.translate_points"),
    ("move points", "geo.translate_points"),
    ("bolt circle", "geo.bolt_circle"),
    ("pitch circle", "geo.bolt_circle"),
    ("hole pattern circle", "geo.bolt_circle"),
    ("grid pattern", "geo.grid_points"),
    ("rectangular pattern", "geo.grid_points"),
    ("hole grid", "geo.grid_points"),
    ("convex hull", "geo.convex_hull"),
    ("angle at vertex", "geo.vertex_angle"),
    ("angle between three points", "geo.vertex_angle"),
    ("segment arc intersection", "geo.segment_arc_intersection"),
    ("line arc intersection", "geo.segment_arc_intersection"),
    ("arc arc intersection", "geo.arc_arc_intersection"),
    ("two arcs intersect", "geo.arc_arc_intersection"),
    ("arc through three points", "geo.arc_from_3_points"),
    ("arc from 3 points", "geo.arc_from_3_points"),
    ("arc endpoints", "geo.arc_endpoints"),
    ("start end point of arc", "geo.arc_endpoints"),
    ("distance point arc", "geo.point_arc_distance"),
    ("chamfer", "geo.chamfer"),
    ("offset polygon", "geo.offset_polygon"),
    ("polygon offset", "geo.offset_polygon"),
    ("offset polyline", "geo.offset_polyline"),
    ("parallel line offset", "geo.offset_polyline"),
    ("polyline length bulge", "geo.bulge_polyline_length"),
    ("lwpolyline length", "geo.bulge_polyline_length"),
    ("polyline area bulge", "geo.bulge_polyline_area"),
    ("lwpolyline area", "geo.bulge_polyline_area"),
    ("distance point segment", "geo.point_segment_distance"),
    ("distance between segments", "geo.segment_distance"),
    ("clearance between segments", "geo.segment_distance"),
    ("it tolerance", "cad.it_tolerance"),
    ("standard tolerance grade", "cad.it_tolerance"),
    ("shaft tolerance", "cad.shaft_limits"),
    ("shaft limit deviations", "cad.shaft_limits"),
    ("hole tolerance", "cad.hole_limits"),
    ("hole limit deviations", "cad.hole_limits"),
    ("limits and fits", "cad.fit"),
    ("iso fit", "cad.fit"),
    ("fit clearance interference", "cad.fit"),
    ("tolerance stack", "cad.tolerance_stack"),
    ("stack up", "cad.tolerance_stack"),
    ("mm to inch fraction", "unit.mm_to_inch_fraction"),
    ("inch fraction", "unit.mm_to_inch_fraction"),
    ("inch fraction to mm", "unit.inch_fraction_to_mm"),
    ("degrees minutes seconds", "unit.deg_to_dms"),
    ("dms to degrees", "unit.dms_to_deg"),
    ("minutes seconds to decimal", "unit.dms_to_deg"),
    ("bend allowance", "cad.bend_allowance"),
    ("bend deduction", "cad.bend_deduction"),
    ("flat length", "cad.sheet_flat_length"),
    ("flat pattern", "cad.sheet_flat_length"),
    ("sheet metal blank", "cad.sheet_flat_length"),
    ("k factor", "cad.k_factor"),
    ("metric thread", "cad.metric_thread"),
    ("thread pitch", "cad.metric_thread"),
    ("tap drill", "cad.metric_thread"),
    ("tensile stress area", "cad.metric_thread"),
    ("clearance hole", "cad.clearance_hole"),
    ("bolt torque", "cad.bolt_torque"),
    ("tightening torque", "cad.bolt_torque"),
    ("moment of inertia polygon", "geo.polygon_section"),
    ("second moment of area", "geo.polygon_section"),
    ("rectangle section", "geo.rect_section"),
    ("rectangular section", "geo.rect_section"),
    ("tube section", "geo.circle_section"),
    ("round section", "geo.circle_section"),
    ("circular section", "geo.circle_section"),
    ("i beam section", "geo.i_section"),
    ("i section", "geo.i_section"),
    ("section properties", "geo.polygon_section"),
    ("plane through three points", "geo.plane_from_3_points"),
    ("plane from 3 points", "geo.plane_from_3_points"),
    ("distance point plane", "geo.point_plane_distance"),
    ("distance from point to plane", "geo.point_plane_distance"),
    ("project point onto plane", "geo.project_point_plane"),
    ("line plane intersection", "geo.line_plane_intersection"),
    ("line intersects plane", "geo.line_plane_intersection"),
    ("intersection of line and plane", "geo.line_plane_intersection"),
    ("plane plane intersection", "geo.plane_plane_intersection"),
    ("intersection of two planes", "geo.plane_plane_intersection"),
    ("3d segment distance", "geo.segment_distance3d"),
    ("distance between 3d segments", "geo.segment_distance3d"),
    ("skew lines distance", "geo.segment_distance3d"),
    ("rotate about axis", "geo.rotate_points3d"),
    ("rotate points 3d", "geo.rotate_points3d"),
    ("mesh volume", "geo.mesh_properties"),
    ("stl volume", "geo.mesh_properties"),
    ("mesh properties", "geo.mesh_properties"),
    ("mass properties", "geo.mesh_properties"),
    ("volume of mesh", "geo.mesh_properties"),
    ("volume of stl", "geo.mesh_properties"),
    // v2.16: requests the CAD word matcher used to settle
    ("interference fit", "cad.fit"),
    ("angle to dms", "unit.deg_to_dms"),
    ("line segments intersect", "geo.segment_intersection"),
    ("two circles intersect", "geo.circle_circle_intersection"),
];

/// Topics of v1.4: all words of one, in any order.
const TOPICS: &[(&str, &str)] = &[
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
    /// Name, aliases and summary of every operation in lower case; the v1.2
    /// summary where there is one, since the later ones are read by `find_v2`.
    lower: Vec<(String, Vec<String>, String)>,
    /// The operations that have three given bytes in a row in one of those.
    triples: HashMap<[u8; 3], Vec<usize>>,
    /// The operations up to v1.4 that have a word in one of those.
    words: HashMap<String, Vec<usize>>,
    /// Families of v1.2.
    families: HashSet<&'static str>,
    phrases: Vec<(Vec<String>, usize)>,
    topics: Vec<(Vec<String>, usize)>,
}

fn add<K: std::hash::Hash + Eq>(map: &mut HashMap<K, Vec<usize>>, key: K, i: usize) {
    let list = map.entry(key).or_default();
    if list.last() != Some(&i) {
        list.push(i);
    }
}

/// The summary the whole-query search reads.
fn summary(i: usize) -> &'static str {
    OPERATIONS[i].was.unwrap_or(OPERATIONS[i].summary)
}

/// Built on the first search, not at start-up.
fn index() -> &'static Index {
    static INDEX: OnceLock<Index> = OnceLock::new();
    INDEX.get_or_init(|| {
        let mut lower = Vec::with_capacity(OPERATIONS.len());
        let (mut triples, mut words) = (HashMap::new(), HashMap::new());
        for (i, spec) in OPERATIONS.iter().enumerate() {
            let aliases: Vec<String> = spec.aliases.iter().map(|a| a.to_ascii_lowercase()).collect();
            let text = (spec.opcode.to_ascii_lowercase(), aliases, summary(i).to_ascii_lowercase());
            for part in text.1.iter().chain([&text.0, &text.2]) {
                for w in part.as_bytes().windows(3) {
                    add(&mut triples, [w[0], w[1], w[2]], i);
                }
                if i < ADDED {
                    for w in tokens(part) {
                        add(&mut words, w, i);
                    }
                }
            }
            lower.push(text);
        }
        let families = OPERATIONS[..V13].iter().filter_map(|s| s.opcode.split_once('.')).map(|(f, _)| f).collect();
        let targets = |list: &'static [(&'static str, &'static str)]| {
            list.iter().filter_map(|(phrase, target)| Some((tokens(phrase), first_owner(target)?))).collect()
        };
        Index { lower, triples, words, families, phrases: targets(PHRASES), topics: targets(TOPICS) }
    })
}

/// How a text matches: 0 for the name or an alias, 1 for the start of one, 2
/// for a part of any of them.
fn score<'a>(q: &str, names: impl Iterator<Item = &'a str> + Clone, summary: &str, same: fn(&str, &str) -> bool) -> Option<u8> {
    if names.clone().any(|n| same(n, q)) {
        Some(0)
    } else if names.clone().any(|n| n.starts_with(q)) {
        Some(1)
    } else if summary.contains(q) || names.clone().any(|n| n.contains(q)) {
        Some(2)
    } else {
        None
    }
}

impl Index {
    /// Every operation whose text contains the query is among these, in order.
    fn candidates(&self, q: &str) -> Vec<usize> {
        if q.len() < 3 {
            return (0..OPERATIONS.len()).collect();
        }
        let lists = q.as_bytes().windows(3).map(|w| self.triples.get(w).map_or(&[][..], Vec::as_slice));
        lists.min_by_key(|l| l.len()).unwrap_or_default().to_vec()
    }

    /// The operations up to v1.4 that have every one of the words.
    fn with_words(&self, words: &[String]) -> Vec<usize> {
        let mut lists: Vec<&[usize]> = words.iter().map(|w| self.words.get(w).map_or(&[][..], Vec::as_slice)).collect();
        lists.sort_by_key(|l| l.len());
        let Some((first, rest)) = lists.split_first() else { return Vec::new() };
        first.iter().copied().filter(|i| rest.iter().all(|l| l.binary_search(i).is_ok())).collect()
    }

    fn score(&self, i: usize, q: &str) -> Option<u8> {
        let (opcode, aliases, summary) = &self.lower[i];
        score(q, aliases.iter().map(String::as_str).chain([opcode.as_str()]), summary, |a, b| a == b)
    }

    /// Phrases found in the request, the most words first: "line arc
    /// intersection" is not a "line intersection".
    fn phrases(&self, words: &[String]) -> Vec<usize> {
        let in_order = |phrase: &[String]| {
            let mut rest = words.iter();
            phrase.iter().all(|word| rest.any(|w| w == word))
        };
        let mut hits: Vec<(usize, usize)> = self.phrases.iter().filter(|(p, _)| in_order(p)).map(|(p, i)| (p.len(), *i)).collect();
        hits.sort_by(|a, b| b.0.cmp(&a.0));
        hits.into_iter().map(|(_, i)| i).collect()
    }

    /// The operations of v1.2 whose text holds the request: one with the name
    /// of a family looks only there, and only lower-case text matches a part.
    fn first_group(&self, owner: Option<usize>, q: &str, candidates: &[usize], limit: usize) -> Vec<usize> {
        let family = self.families.get(q.split_once('.').map_or(q, |(f, _)| f));
        let mut scored: Vec<(u8, bool, &str, usize)> = candidates
            .iter()
            .copied()
            .take_while(|&i| i < V13)
            .filter(|&i| family.is_none_or(|f| OPERATIONS[i].opcode.split_once('.').is_some_and(|(x, _)| x == *f)))
            .filter_map(|i| Some((i, as_written(i, q)?)))
            .map(|(i, score)| (score, owner != Some(i), OPERATIONS[i].opcode, i))
            .collect();
        scored.sort_unstable();
        scored.into_iter().take(limit).map(|(.., i)| i).collect()
    }

    /// What `registry_v14::search` gave.
    fn whole_query(&self, raw: &str, q: &str, words: &[String], candidates: &[usize], limit: usize) -> Vec<usize> {
        let owner = first_owner(raw).filter(|&i| i < ADDED);
        let mut out = Hits::new(limit);
        out.extend(owner);
        out.extend(self.topics.iter().filter(|(t, _)| t.iter().all(|w| words.contains(w))).map(|(_, i)| *i));

        // the transformer operations of v1.3 come first when asked for by family
        let mut transformer: Vec<(u8, &str, usize)> = candidates
            .iter()
            .filter(|i| (V13..V14).contains(i))
            .filter_map(|&i| Some((self.score(i, q)?, OPERATIONS[i].opcode, i)))
            .collect();
        transformer.sort_unstable();
        let transformer = transformer.into_iter().take(limit).map(|(.., i)| i);
        if q == "xfmr" || q.starts_with("xfmr.") {
            let room = limit - transformer.len();
            out.extend(transformer);
            out.extend(self.first_group(owner, q, candidates, room));
        } else {
            let plain = self.first_group(owner, q, candidates, limit);
            let room = limit - plain.len();
            out.extend(plain);
            out.extend(transformer.take(room));
        }

        let by_words = self.with_words(words);
        let mut v14: Vec<(u8, &str, usize)> = (V14..ADDED)
            .filter_map(|i| Some((self.score(i, q).or(by_words.contains(&i).then_some(3))?, OPERATIONS[i].opcode, i)))
            .collect();
        v14.sort_unstable();
        out.extend(v14.into_iter().map(|(.., i)| i));

        if words.len() >= 2 && !out.full() {
            let mut rest: Vec<usize> = by_words;
            rest.sort_by_key(|&i| OPERATIONS[i].opcode);
            out.extend(rest);
        }
        out.list
    }
}

/// `score` with the text as the table has it, not in lower case.
fn as_written(i: usize, q: &str) -> Option<u8> {
    let spec = &OPERATIONS[i];
    score(q, spec.aliases.iter().copied().chain([spec.opcode]), summary(i), str::eq_ignore_ascii_case)
}

fn tokens(text: &str) -> Vec<String> {
    text.split(|c: char| !c.is_ascii_alphanumeric()).filter(|t| !t.is_empty()).map(str::to_ascii_lowercase).collect()
}

/// Operations in the order found, each once, no more than a limit.
struct Hits {
    list: Vec<usize>,
    limit: usize,
}

impl Hits {
    fn new(limit: usize) -> Self {
        Hits { list: Vec::new(), limit }
    }

    fn full(&self) -> bool {
        self.list.len() >= self.limit
    }

    fn extend(&mut self, more: impl IntoIterator<Item = usize>) {
        for i in more {
            if self.full() {
                return;
            }
            if !self.list.contains(&i) {
                self.list.push(i);
            }
        }
    }
}

/// The best `limit` operations for a request.
///
/// A hidden operation is replaced in place by the one it repeats, unless the
/// request is its full name; so is one found by an alias it owns
/// (`conductance`).
pub fn search(query: &str, limit: usize) -> Vec<&'static OperationSpec> {
    let raw = query.trim();
    let mut out = Hits::new(limit);
    if limit == 0 || raw.is_empty() {
        return Vec::new();
    }
    for i in ranked(raw, limit.saturating_mul(3).saturating_add(8)) {
        let spec = &OPERATIONS[i];
        match spec.hidden {
            Some((canonical, _)) if !spec.opcode.eq_ignore_ascii_case(raw) => out.extend(first_owner(canonical)),
            _ => out.extend([i]),
        }
        if out.full() {
            break;
        }
    }
    out.list.into_iter().map(|i| &OPERATIONS[i]).collect()
}

fn ranked(raw: &str, limit: usize) -> Vec<usize> {
    let index = index();
    let q = raw.to_ascii_lowercase();
    let words = tokens(raw);
    let candidates = index.candidates(&q);
    let mut out = Hits::new(limit);
    out.extend(resolve(raw).and_then(|spec| first_owner(spec.opcode)));
    out.extend(index.phrases(&words));
    out.extend(index.whole_query(raw, &q, &words, &candidates, limit));
    out.extend(find_v2::search(raw, limit));
    // the summary as written: an upper-case word in it does not match
    out.extend(candidates.into_iter().filter(|&i| i >= ADDED).filter(|&i| as_written(i, &q).is_some()));
    out.list
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::registry_v14 as frozen;

    /// Queries made of the registry's own text, whole and in parts. All of them
    /// in a release build; the frozen search is slow in a debug build.
    #[test]
    fn whole_query_gives_what_the_frozen_search_gives() {
        let mut queries: Vec<String> = [
            "", " ", ".", "a", "of", "e.", "xfmr", "XFMR.", "xfmr.c", "xfmr loss", "stat.", "Stat.Mean", " mean ", "nosuch.mean",
            "unit.m", "\u{e9}", "m\u{b2}", "a a", "mean of", "of mean", "3x3", "solve for x", "transformer loss", "x + b",
        ]
        .map(String::from)
        .to_vec();
        queries.extend(TOPICS.iter().map(|(p, _)| format!("please {p}")));
        for (i, spec) in frozen::OPERATIONS.iter().enumerate() {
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
            let raw = q.trim();
            let (lower, words) = (raw.to_ascii_lowercase(), tokens(raw));
            for limit in [1, 5, 23, 5000] {
                let now = if raw.is_empty() { Vec::new() } else { index().whole_query(raw, &lower, &words, &index().candidates(&lower), limit) };
                let now: Vec<&str> = now.into_iter().map(|i| OPERATIONS[i].opcode).collect();
                let then: Vec<&str> = frozen::search(q, limit).iter().map(|s| s.opcode).collect();
                assert_eq!(now, then, "{q:?} {limit}");
            }
        }
    }

    #[test]
    fn groups_begin_where_the_versions_did() {
        assert_eq!((V13, V14, ADDED), (frozen::V13_BUILTIN_COUNT - 15, frozen::V13_BUILTIN_COUNT, frozen::BUILTIN_COUNT));
        assert!(OPERATIONS[V13..V14].iter().all(|s| s.opcode.starts_with("xfmr.")));
        assert_eq!(index().phrases.len(), PHRASES.len());
        assert_eq!(index().topics.len(), TOPICS.len());
    }

    fn first(query: &str) -> &'static str {
        search(query, 5).first().map_or("", |s| s.opcode)
    }

    #[test]
    fn general_sentences_find_operations() {
        // Found by `find_v2` only: the whole-query search returns nothing.
        for (query, expected) in [
            ("volume of a cylinder", "geo.cylinder_volume"),
            // Through the summaries, which v1.2 did not have ("mech spring force").
            ("hooke's law spring force", "mech.spring_force"),
            ("schwarzschild radius of a black hole", "astro.schwarzschild_radius"),
            ("unit conversion length", "unit.length"),
            ("eigenvalues of a symmetric matrix", "linalg.eigenvalues_symmetric"),
        ] {
            assert_eq!(first(query), expected, "{query:?}");
        }
    }

    #[test]
    fn cad_requests_find_cad_operations() {
        for (query, expected) in [
            ("line intersection", "geo.line_intersection"),
            ("intersection point of two lines", "geo.line_intersection"),
            ("circle through three points", "geo.circle_from_3_points"),
            ("dxf bulge to arc", "geo.bulge_to_arc"),
            ("bolt circle hole positions", "geo.bolt_circle"),
            ("pitch circle", "geo.bolt_circle"),
            ("fillet radius corner", "geo.fillet"),
            ("convex hull", "geo.convex_hull"),
            ("mirror points", "geo.mirror_points"),
            ("rectangular pattern", "geo.grid_points"),
            ("line arc intersection", "geo.segment_arc_intersection"),
            ("arc through three points", "geo.arc_from_3_points"),
            ("chamfer corner", "geo.chamfer"),
            ("offset polygon", "geo.offset_polygon"),
            ("lwpolyline area", "geo.bulge_polyline_area"),
            ("distance between segments", "geo.segment_distance"),
            ("iso fit H7 g6", "cad.fit"),
            ("shaft tolerance g6", "cad.shaft_limits"),
            ("tolerance stack up", "cad.tolerance_stack"),
            ("inch fraction to mm", "unit.inch_fraction_to_mm"),
            ("degrees minutes seconds", "unit.deg_to_dms"),
            ("sheet metal bend allowance", "cad.bend_allowance"),
            ("flat pattern length of a bracket", "cad.sheet_flat_length"),
            ("M10 metric thread tap drill", "cad.metric_thread"),
            ("clearance hole for M8 bolt", "cad.clearance_hole"),
            ("bolt tightening torque", "cad.bolt_torque"),
            ("second moment of area of a polygon", "geo.polygon_section"),
            ("i beam section modulus", "geo.i_section"),
            ("tube section moduli", "geo.circle_section"),
            ("plane through three points", "geo.plane_from_3_points"),
            ("intersection of a line and a plane", "geo.line_plane_intersection"),
            ("intersection of two planes", "geo.plane_plane_intersection"),
            ("volume of an stl mesh", "geo.mesh_properties"),
            ("rotate points about an axis", "geo.rotate_points3d"),
            // Phrasings no curated phrase covers.
            ("where do two circles intersect", "geo.circle_circle_intersection"),
            ("convert 1-3/16 inch to mm", "unit.inch_fraction_to_mm"),
            ("how far is a point from a plane", "geo.point_plane_distance"),
            ("moment of inertia of a hollow pipe", "geo.circle_section"),
            // CAD word matches never displace a general result.
            ("distance from point to line", "geo.point_line_distance"),
            ("standard deviation", "stat.std"),
            ("angle between vectors", "vec.angle"),
            ("point in polygon", "predicate.point_in_polygon"),
        ] {
            assert_eq!(first(query), expected, "{query:?}");
        }
    }

    #[test]
    fn hidden_operations_leave_search_results() {
        let hidden: Vec<&OperationSpec> = OPERATIONS.iter().filter(|s| s.hidden.is_some()).collect();
        assert_eq!(hidden.len(), 113);
        for spec in hidden {
            let op = spec.opcode;
            let words = op.split('.').nth(1).unwrap().replace('_', " ");
            let hits: Vec<&str> = search(&words, 20).iter().map(|s| s.opcode).collect();
            assert!(!hits.contains(&op), "{op} still listed for {words:?}: {hits:?}");
            // the exact name still finds the hidden operation itself
            assert_eq!(first(op), op);
        }
        let hits: Vec<&str> = search("variance", 20).iter().map(|s| s.opcode).collect();
        assert!(hits.contains(&"stat.variance") && !hits.contains(&"signal.variance"), "{hits:?}");
        let hits: Vec<&str> = search("ohm", 20).iter().map(|s| s.opcode).collect();
        assert!(!hits.iter().any(|op| op.starts_with("eng.ohm_")), "{hits:?}");
    }

    #[test]
    fn odd_requests_are_answered() {
        for query in ["", " ", ".", "a", "\u{e9}", "\u{1F600}\u{1F600}", "((", "xfmr.", "e."] {
            assert!(search(query, 5).len() <= 5);
            assert!(search(query, 0).is_empty());
        }
    }
}
