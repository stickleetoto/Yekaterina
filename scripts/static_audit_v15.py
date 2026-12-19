from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V12_COUNT = 1410
V13_COUNT = 15
V14_COUNT = 4
TOTAL_COUNT = V12_COUNT + V13_COUNT + V14_COUNT
V15_SIGNATURE_COUNT = 320
V15_CAD_COUNT = 57
V15_HIDDEN_COUNT = 113
V15_GUARD_COUNT = 18
V15_TOTAL_COUNT = TOTAL_COUNT + V15_CAD_COUNT
V2_MANIFEST = json.loads((ROOT / "full_audit" / "opcodes_v2.json").read_text(encoding="utf-8"))
V2_COUNT = V2_MANIFEST["count"]
V2_TOTAL_COUNT = V15_TOTAL_COUNT + V2_COUNT
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
EXPECTED_DEV_PACKAGE_VERSION = "2.6.0"
EXPECTED_TOOLS = ["yk.compute", "yk.find", "yk.spec"]

# Git blob ids from the final v1.3.0 development release commit. v1.4 is
# additive: these historical layer files are not rewritten in place.
FROZEN_V13_BLOBS = {
    "src/registry_v13.rs": "00cec483efa0200cb21b44e58b993df857893a30",
    "src/engine_v13.rs": "9f58404388cbb99e154a77852485bc0d53c11d06",
    "scripts/static_audit_v13.py": "3f136bf898463b3ed48f62ae13725dbcfe51fe61",
}

# Git blob ids from the v1.4.0 release source (dev/v1.4 at d227177). v1.5 is
# additive: the v1.4 layer files are not rewritten in place.
FROZEN_V14_BLOBS = {
    "src/registry_v14.rs": "902cbfb71e9dd49802f84e8103c3daa576b9e6c3",
    "src/engine_v14.rs": "64b6ccfa9a73d8ccf73510ff16a4e89c22f80979",
    "src/math_v14.rs": "d9b43fd196d6d91d3017ff06bb8154a162f0dc48",
    "scripts/static_audit_v14.py": "259d0aec750551b18bac87956e139546738bac16",
}

failures: list[str] = []
passes: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)


def ok(msg: str) -> None:
    passes.append(msg)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode()
    return hashlib.sha1(header + data).hexdigest()


def source_integrity_map() -> dict[str, str]:
    record = ROOT / "SOURCE_INTEGRITY_V12.txt"
    out: dict[str, str] = {}
    for line in record.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([0-9a-f]{64})\s\s(\S.*)$", line)
        if m:
            out[m.group(2)] = m.group(1)
    return out


def check_integrity_record(integrity: dict[str, str]) -> None:
    """Every file SOURCE_INTEGRITY_V12.txt pins matches the tree.

    static_audit_v12 holds the same check but is not run by CI, so release
    commits from v2.2 to v2.5 bumped Cargo.toml and README without
    regenerating the record (found 2026-12-20). This makes it load-bearing.
    """
    drifted = [rel for rel, digest in integrity.items()
               if not (ROOT / rel).is_file() or hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != digest]
    if drifted:
        fail(f"source integrity drift in {drifted}; regenerate with scripts/gen_source_integrity_v12.py")
    else:
        ok(f"SOURCE_INTEGRITY_V12.txt verifies all {len(integrity)} pinned files")


def check_v15_signatures(legacy_registry: str) -> None:
    """The v1.5 overlay names exactly the operations v1.2 declares as args...,
    and the Rust table is exactly what scripts/gen_signatures_v15.py makes."""
    unnamed = re.findall(
        r'^\s*op\("([^"]+)",\s*&\[[^\]]*\],\s*&\["args\.\.\."\]', legacy_registry, re.M
    )
    doc = json.loads((ROOT / "full_audit" / "signatures_v15.json").read_text(encoding="utf-8"))
    signatures = doc.get("signatures", {})
    if len(unnamed) != V15_SIGNATURE_COUNT or doc.get("count") != V15_SIGNATURE_COUNT:
        fail(f"v1.5 signature count drifted: {len(unnamed)} unnamed, {doc.get('count')} recorded")
    elif list(signatures) != unnamed:
        fail("v1.5 signatures do not cover exactly the unnamed v1.2 operations in order")
    else:
        ok("v1.5 signatures cover all 320 unnamed v1.2 operations in order")

    bad = []
    for opcode, entry in signatures.items():
        names = entry.get("args", [])
        fixture = entry.get("fixture")
        if not names or len(set(names)) != len(names) or not all(NAME_RE.match(n) for n in names):
            bad.append(f"{opcode}: names")
        elif not isinstance(fixture, list) or len(fixture) != len(names):
            bad.append(f"{opcode}: arity")
    if bad:
        fail(f"v1.5 signature entries invalid: {bad[:10]}")
    else:
        ok("every v1.5 signature uses valid names matching its fixture arity")

    rust = (ROOT / "src" / "registry_v15.rs").read_text(encoding="utf-8")
    rows = re.findall(r'^\s*\("([^"]+)", &\[([^\]]*)\]\),$', rust, re.M)
    table = {op: re.findall(r'"([^"]+)"', names) for op, names in rows}
    expected = {op: entry.get("args", []) for op, entry in signatures.items()}
    if list(table) != list(expected) or table != expected:
        fail("src/registry_v15.rs V15_SIGNATURES differs from full_audit/signatures_v15.json")
    else:
        ok("src/registry_v15.rs table matches full_audit/signatures_v15.json")

    if "use crate::registry_v14 as legacy;" not in rust:
        fail("registry_v15 does not layer over registry_v14")
    else:
        ok("registry_v15 layers over registry_v14")


def check_v15_guards(v14_ops: list[str]) -> None:
    """Non-negative guards name registered operations, are wired before
    dispatch, and the Rust table matches full_audit/guards_v15.json."""
    doc = json.loads((ROOT / "full_audit" / "guards_v15.json").read_text(encoding="utf-8"))
    guards = doc.get("guards", {})
    registered = set(v14_ops)
    bad = [op for op, e in guards.items()
           if op not in registered or e.get("strict_partner") not in registered
           or not e.get("nonnegative_args") or not isinstance(e.get("fixture"), list)
           or any(i >= len(e["fixture"]) for i in e["nonnegative_args"])]
    if doc.get("count") != V15_GUARD_COUNT or len(guards) != V15_GUARD_COUNT or bad:
        fail(f"v1.5 guard list invalid ({len(guards)} entries): {bad[:10]}")
    else:
        ok(f"v1.5 guard list: {V15_GUARD_COUNT} registered operations with fixtures")

    rust = (ROOT / "src" / "guards_v15.rs").read_text(encoding="utf-8")
    rows = re.findall(r'^\s*\("([^"]+)", &\[([0-9, ]*)\]\),$', rust, re.M)
    table = {op: [int(i) for i in idx.replace(" ", "").split(",") if i] for op, idx in rows}
    expected = {op: e["nonnegative_args"] for op, e in guards.items()}
    if list(table) != list(expected) or table != expected:
        fail("src/guards_v15.rs V15_NONNEGATIVE differs from full_audit/guards_v15.json")
    else:
        ok("src/guards_v15.rs table matches full_audit/guards_v15.json")

    engine = (ROOT / "src" / "engine_v15.rs").read_text(encoding="utf-8")
    lib = (ROOT / "src" / "lib.rs").read_text(encoding="utf-8")
    if "guards_v15::check(spec.opcode, args)?;" not in engine or "pub mod guards_v15;" not in lib:
        fail("guards_v15 is not wired before dispatch in engine_v15")
    else:
        ok("guards_v15 runs before dispatch in engine_v15")


def check_v15_summaries(v14_ops: list[str]) -> None:
    """Summary overlays cover registered, unhidden v1.4 operations with short
    plain-ASCII text, and the Rust table is exactly what the generator makes."""
    doc = json.loads((ROOT / "full_audit" / "summaries_v15.json").read_text(encoding="utf-8"))
    summaries = doc.get("summaries", {})
    hidden = json.loads((ROOT / "full_audit" / "hidden_v15.json").read_text(encoding="utf-8")).get("hidden", {})
    registered = set(v14_ops)
    bad = [op for op, text in summaries.items()
           if op not in registered or op in hidden or not text or len(text) > 160
           or not text.isascii() or '"' in text or "\\" in text]
    order = [op for op in v14_ops if op in summaries]
    if doc.get("count") != len(summaries) or bad or list(summaries) != order:
        fail(f"v1.5 summaries invalid or out of registry order: {bad[:10]}")
    else:
        ok(f"v1.5 summaries: {len(summaries)} registered, unhidden operations with plain short text")
    rust = (ROOT / "src" / "registry_v15.rs").read_text(encoding="utf-8")
    block = rust.split("// BEGIN GENERATED V15_SUMMARIES", 1)[1].split("// END GENERATED V15_SUMMARIES", 1)[0]
    table = dict(re.findall(r'^\s*\("([^"]+)", "([^"]*)"\),$', block, re.M))
    if table != summaries:
        fail("src/registry_v15.rs V15_SUMMARIES differs from full_audit/summaries_v15.json")
    else:
        ok("src/registry_v15.rs summary table matches full_audit/summaries_v15.json")


def check_v15_hidden(v14_ops: list[str]) -> None:
    """Hidden duplicates are registered v1.4 operations with registered,
    unhidden canonicals and a fixture, and the Rust table matches the JSON."""
    doc = json.loads((ROOT / "full_audit" / "hidden_v15.json").read_text(encoding="utf-8"))
    hidden = doc.get("hidden", {})
    registered = set(v14_ops)
    bad = []
    for opcode, entry in hidden.items():
        canonical = entry.get("canonical")
        if opcode not in registered:
            bad.append(f"{opcode}: not a v1.4 operation")
        elif canonical not in registered or canonical in hidden:
            bad.append(f"{opcode}: canonical {canonical} missing or hidden")
        elif not isinstance(entry.get("fixture"), list) or not isinstance(entry.get("extra_args"), list):
            bad.append(f"{opcode}: fixture or extra_args missing")
    if doc.get("count") != V15_HIDDEN_COUNT or len(hidden) != V15_HIDDEN_COUNT or bad:
        fail(f"v1.5 hidden list invalid ({len(hidden)} entries): {bad[:10]}")
    else:
        ok(f"v1.5 hidden list: {V15_HIDDEN_COUNT} registered duplicates with unhidden canonicals")

    rust = (ROOT / "src" / "registry_v15.rs").read_text(encoding="utf-8")
    rows = re.findall(r'^\s*\("([^"]+)", "([^"]+)", &\[([^\]]*)\]\),$', rust, re.M)
    table = {op: (canonical, re.findall(r'"([^"]+)"', extra)) for op, canonical, extra in rows}
    expected = {op: (e["canonical"], e["extra_args"]) for op, e in hidden.items()}
    if list(table) != list(expected) or table != expected:
        fail("src/registry_v15.rs V15_HIDDEN differs from full_audit/hidden_v15.json")
    else:
        ok("src/registry_v15.rs hidden table matches full_audit/hidden_v15.json")


def check_v15_cad(v14_ops: list[str]) -> None:
    """The 17 v1.5 CAD operations are registered in manifest order, new,
    dispatched by cad_v15.rs, wired through engine_v15.rs and fixtured."""
    manifest = json.loads((ROOT / "full_audit" / "opcodes_v15_cad.json").read_text(encoding="utf-8"))
    cad_ops = manifest.get("opcodes", [])
    rust = (ROOT / "src" / "registry_v15.rs").read_text(encoding="utf-8")
    registered = re.findall(r'^\s*op\("([^"]+)"', rust, re.M)
    v2_ops = V2_MANIFEST.get("opcodes", [])
    if manifest.get("count") != V15_CAD_COUNT or manifest.get("registry_status") != "registered":
        fail(f"v1.5 CAD manifest is not exactly {V15_CAD_COUNT} registered operations")
    elif registered != cad_ops + v2_ops:
        fail(f"v1.5 CAD + v2 registry specs do not match manifest order: {registered}")
    else:
        ok(f"v1.5 CAD layer ({V15_CAD_COUNT}) and v2 themes ({V2_COUNT}) registered in manifest order")

    all_ops = v14_ops + cad_ops + v2_ops
    if len(all_ops) != V2_TOTAL_COUNT or len(set(all_ops)) != V2_TOTAL_COUNT:
        fail(f"aggregate registry names are not {V2_TOTAL_COUNT} unique operations")
    else:
        ok(f"aggregate registry is {V2_TOTAL_COUNT} unique operations")

    v2_bad = []
    for theme, entry in V2_MANIFEST.get("themes", {}).items():
        module = (ROOT / entry["module"]).read_text(encoding="utf-8")
        v2_bad += [op for op in entry["opcodes"] if f'"{op}" =>' not in module]
        call = f"{Path(entry['module']).stem}::execute(spec.opcode, args)"
        if call not in (ROOT / "src" / "engine_v15.rs").read_text(encoding="utf-8"):
            v2_bad.append(f"engine_v15 does not call {call}")
    if V2_MANIFEST.get("registry_status") != "registered" or len(v2_ops) != V2_COUNT or v2_bad:
        fail(f"v2 theme operations not dispatched: {v2_bad[:10]}")
    else:
        ok(f"every v2 theme operation has a dispatch arm in its theme module")

    if "pub const BUILTIN_COUNT: usize = V14_BUILTIN_COUNT + V15_CAD_COUNT + V2_COUNT;" not in rust:
        fail("registry_v15 aggregate count expression missing")
    else:
        ok("registry_v15 count expression is additive")

    cad_impl = "".join((ROOT / "src" / name).read_text(encoding="utf-8")
                       for name in ("cad_v15.rs", "cad_std_v15.rs", "cad_mech_v15.rs", "cad_3d_v15.rs"))
    missing = [op for op in cad_ops if f'"{op}" =>' not in cad_impl]
    if missing:
        fail(f"v1.5 CAD dispatch is missing operations: {missing}")
    else:
        ok("every v1.5 CAD operation has a cad_v15 dispatch arm")

    engine = (ROOT / "src" / "engine_v15.rs").read_text(encoding="utf-8")
    if ("cad_v15::execute(spec.opcode, args)" not in engine or "cad_std_v15::execute(spec.opcode, args)" not in engine
            or "cad_mech_v15::execute(spec.opcode, args)" not in engine
            or "cad_3d_v15::execute(spec.opcode, args)" not in engine
            or "engine_v14::execute(spec.opcode, args)" not in engine):
        fail("engine_v15 does not dispatch CAD first and delegate to engine_v14")
    else:
        ok("engine_v15 dispatches CAD first and delegates to the frozen v1.4 engine")

    fixture_doc = json.loads((ROOT / "full_audit" / "fixtures_v15_cad.json").read_text(encoding="utf-8"))
    fixtures = fixture_doc.get("fixtures", {})
    if fixture_doc.get("count") != V15_CAD_COUNT or list(fixtures) != cad_ops:
        fail(f"v1.5 CAD fixtures do not cover exactly the {V15_CAD_COUNT} CAD operations in order")
    else:
        ok(f"v1.5 CAD fixtures cover all {V15_CAD_COUNT} CAD operations")


def main() -> int:
    integrity = source_integrity_map()
    frozen_v12 = [
        "src/model.rs",
        "src/server.rs",
        "src/registry.rs",
        "src/engine.rs",
        "scripts/static_audit.py",
        "scripts/static_audit_v11.py",
        "scripts/static_audit_v12.py",
    ]
    for rel in frozen_v12:
        expected = integrity.get(rel)
        path = ROOT / rel
        if expected is None:
            fail(f"v1.2 integrity record does not pin {rel}")
        elif not path.is_file():
            fail(f"frozen v1.2 artifact missing: {rel}")
        elif sha256(path) != expected:
            fail(f"frozen v1.2 artifact drifted: {rel}")
        else:
            ok(f"frozen v1.2 artifact preserved: {rel}")

    for rel, expected in FROZEN_V13_BLOBS.items():
        path = ROOT / rel
        if not path.is_file():
            fail(f"frozen v1.3 layer artifact missing: {rel}")
        elif git_blob_sha1(path) != expected:
            fail(f"frozen v1.3 layer artifact drifted: {rel}")
        else:
            ok(f"frozen v1.3 layer artifact preserved: {rel}")

    for rel, expected in FROZEN_V14_BLOBS.items():
        path = ROOT / rel
        if not path.is_file():
            fail(f"frozen v1.4 layer artifact missing: {rel}")
        elif git_blob_sha1(path) != expected:
            fail(f"frozen v1.4 layer artifact drifted: {rel}")
        else:
            ok(f"frozen v1.4 layer artifact preserved: {rel}")

    # Release metadata is pinned to the package version being released (2.6.0).
    cargo_toml = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    package_version = re.search(r'^\s*version\s*=\s*"([^"]+)"', cargo_toml, re.M)
    if package_version is None or package_version.group(1) != EXPECTED_DEV_PACKAGE_VERSION:
        fail("release Cargo.toml metadata is not 2.6.0")
    else:
        ok("release package metadata is pinned to 2.6.0")

    cargo_lock = (ROOT / "Cargo.lock").read_text(encoding="utf-8")
    locked_version = re.search(
        r'\[\[package\]\]\s+name\s*=\s*"yekaterina"\s+version\s*=\s*"([^"]+)"',
        cargo_lock,
        re.M,
    )
    if locked_version is None or locked_version.group(1) != EXPECTED_DEV_PACKAGE_VERSION:
        fail("release Cargo.lock metadata is not 2.6.0")
    else:
        ok("Cargo.lock is synchronized with 2.6.0 package metadata")

    legacy_manifest = json.loads(
        (ROOT / "full_audit" / "opcodes_alpha12.json").read_text(encoding="utf-8-sig")
    )
    v12_ops = legacy_manifest.get("opcodes", [])
    if legacy_manifest.get("count") != V12_COUNT or len(v12_ops) != V12_COUNT:
        fail("v1.2 opcode manifest is not the expected 1410-op baseline")
    elif len(set(v12_ops)) != V12_COUNT:
        fail("v1.2 opcode manifest contains duplicates")
    else:
        ok("v1.2 opcode manifest remains 1410 unique operations")

    legacy_registry = (ROOT / "src" / "registry.rs").read_text(encoding="utf-8")
    registered_v12 = re.findall(r'^\s*op\("([^"]+)"', legacy_registry, re.M)
    if registered_v12 != v12_ops:
        fail("frozen src/registry.rs no longer exactly matches the v1.2 manifest")
    else:
        ok("frozen src/registry.rs exactly matches the v1.2 manifest in order")

    v13_manifest = json.loads(
        (ROOT / "full_audit" / "opcodes_v13_transformer_candidate.json").read_text(encoding="utf-8")
    )
    v13_ops = v13_manifest.get("opcodes", [])
    v13_registry = (ROOT / "src" / "registry_v13.rs").read_text(encoding="utf-8")
    registered_v13 = re.findall(r'^\s*op\("(xfmr\.[^"]+)"', v13_registry, re.M)
    if v13_manifest.get("count") != V13_COUNT or v13_manifest.get("registry_status") != "registered":
        fail("v1.3 transformer manifest is not the frozen 15-op registered layer")
    elif v13_ops != registered_v13:
        fail("v1.3 registry layer no longer matches its manifest in order")
    else:
        ok("v1.3 transformer layer remains 15 registered operations")

    v14_manifest = json.loads(
        (ROOT / "full_audit" / "opcodes_v14_math_agent.json").read_text(encoding="utf-8")
    )
    v14_ops = v14_manifest.get("opcodes", [])
    v14_registry = (ROOT / "src" / "registry_v14.rs").read_text(encoding="utf-8")
    registered_v14 = re.findall(r'^\s*op\(\s*\n?\s*"([^"]+)"', v14_registry, re.M)
    if v14_manifest.get("count") != V14_COUNT or v14_manifest.get("registry_status") != "registered":
        fail("v1.4 math manifest is not exactly four registered operations")
    elif v14_ops != registered_v14:
        fail(f"v1.4 registry specs do not match manifest order: {registered_v14}")
    else:
        ok("v1.4 math layer is exactly four registered operations")

    all_ops = v12_ops + v13_ops + v14_ops
    if len(all_ops) != TOTAL_COUNT or len(set(all_ops)) != TOTAL_COUNT:
        fail("v1.4 aggregate registry names are not 1429 unique operations")
    else:
        ok("v1.4 aggregate registry is 1429 unique operations")

    if "pub const BUILTIN_COUNT: usize = V13_BUILTIN_COUNT + V14_MATH_COUNT;" not in v14_registry:
        fail("registry_v14 aggregate count expression missing")
    else:
        ok("registry_v14 count expression is additive")

    lib = (ROOT / "src" / "lib.rs").read_text(encoding="utf-8")
    required_wiring = [
        '#[path = "registry.rs"]\npub mod registry_v12;',
        '#[path = "registry_v13.rs"]\npub mod registry_v13;',
        '#[path = "registry_v14.rs"]\npub mod registry_v14;',
        '#[path = "registry_v15.rs"]\npub mod registry;',
        '#[path = "engine.rs"]\npub mod engine_v12;',
        '#[path = "engine_v13.rs"]\npub mod engine_v13;',
        '#[path = "engine_v14.rs"]\npub mod engine_v14;',
        '#[path = "engine_v15.rs"]\npub mod engine;',
        "pub mod math_v14;",
        "pub mod cad_v15;",
        "pub mod cad_std_v15;",
        "pub mod cad_mech_v15;",
        "pub mod cad_3d_v15;",
    ]
    missing_wiring = [needle for needle in required_wiring if needle not in lib]
    if missing_wiring:
        fail(f"v1.5 additive module wiring incomplete: {missing_wiring}")
    else:
        ok("v1.5 registry/engine/CAD wiring present over the frozen v1.4 layer")

    dispatch = (ROOT / "src" / "engine_v14.rs").read_text(encoding="utf-8")
    math_impl = (ROOT / "src" / "math_v14.rs").read_text(encoding="utf-8")
    missing_dispatch = [op for op in v14_ops if f'"{op}"' not in dispatch and f'"{op}"' not in math_impl]
    if missing_dispatch:
        fail(f"v1.4 dispatch is missing operations: {missing_dispatch}")
    else:
        ok("all v1.4 operations are represented in the new dispatch layer")

    fixture_doc = json.loads(
        (ROOT / "full_audit" / "fixtures_v14_math_agent.json").read_text(encoding="utf-8")
    )
    fixtures = fixture_doc.get("fixtures", {})
    if fixture_doc.get("count") != V14_COUNT or set(fixtures) != set(v14_ops):
        fail("v1.4 runtime fixtures do not cover exactly the four new math operations")
    else:
        ok("v1.4 runtime fixtures cover all four new math operations")

    for phrase in [
        "solve linear equation",
        "system of equations",
        "solve proportion",
        "round to significant figures",
        "quadratic equation",
    ]:
        if phrase not in v14_registry:
            fail(f"agent discovery hint missing: {phrase}")
        else:
            ok(f"agent discovery hint present: {phrase}")

    check_integrity_record(integrity)
    check_v15_signatures(legacy_registry)
    check_v15_cad(all_ops)
    check_v15_hidden(all_ops)
    check_v15_summaries(all_ops)
    check_v15_guards(all_ops)

    server =(ROOT / "src" / "server.rs").read_text(encoding="utf-8")
    tools = re.findall(r'name\s*=\s*"(yk\.[^"]+)"', server)
    if tools != EXPECTED_TOOLS:
        fail(f"MCP tool surface drifted: {tools}")
    else:
        ok("MCP tool surface remains exactly three tools")

    return finish()


def finish() -> int:
    for msg in passes:
        print("PASS:", msg)
    for msg in failures:
        print("FAIL:", msg)
    print(f"SUMMARY: {len(passes)} pass / {len(failures)} fail")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
