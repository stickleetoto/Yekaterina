from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from operation_table import Row, rows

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
EXPECTED_DEV_PACKAGE_VERSION = "2.23.0"
EXPECTED_TOOLS = ["yk.compute", "yk.find", "yk.spec"]

# Git blob ids of the registry and engine layers of v1.2, v1.3 and v1.4 as they
# were released. Since v3.0 they are compiled for the tests only, which compare
# the one table and dispatcher with them, so they must stay what was released.
FROZEN_LAYERS = {
    "src/legacy/registry.rs": "cc34498fedd76ee041b66fcd00b75d0f84396b29",
    "src/legacy/engine.rs": "9010141c6d21a12b356c5b098fdba1ec4b5d0abc",
    "src/legacy/registry_v13.rs": "00cec483efa0200cb21b44e58b993df857893a30",
    "src/legacy/engine_v13.rs": "9f58404388cbb99e154a77852485bc0d53c11d06",
    "src/legacy/registry_v14.rs": "902cbfb71e9dd49802f84e8103c3daa576b9e6c3",
    "src/legacy/engine_v14.rs": "64b6ccfa9a73d8ccf73510ff16a4e89c22f80979",
    "src/math_v14.rs": "d9b43fd196d6d91d3017ff06bb8154a162f0dc48",
    "scripts/static_audit_v13.py": "3f136bf898463b3ed48f62ae13725dbcfe51fe61",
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


def check_v15_signatures(table: dict[str, Row], legacy_registry: str) -> None:
    """The operations v1.2 declares as args... have the recorded names."""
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

    compare("argument names", {op: table[op].args for op in signatures if op in table},
            {op: entry.get("args", []) for op, entry in signatures.items()}, "signatures_v15.json")


def compare(what: str, actual: dict, recorded: dict, record: str) -> None:
    """The table says what a record in full_audit/ says."""
    if actual != recorded:
        different = [op for op in {**actual, **recorded} if actual.get(op) != recorded.get(op)]
        fail(f"src/operations.rs {what} differ from full_audit/{record}: {different[:10]}")
    else:
        ok(f"src/operations.rs {what} match full_audit/{record} ({len(recorded)})")


def check_v15_guards(table: dict[str, Row], v14_ops: list[str]) -> None:
    """Non-negative guards name registered operations, are checked before any
    module is asked, and are the ones recorded in full_audit/guards_v15.json."""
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

    compare("sign checks", {op: row.nonneg for op, row in table.items() if row.nonneg},
            {op: e["nonnegative_args"] for op, e in guards.items()}, "guards_v15.json")

    engine = (ROOT / "src" / "engine.rs").read_text(encoding="utf-8")
    answer = engine.split("fn answer(", 1)[1].split("\n}\n", 1)[0] if "fn answer(" in engine else ""
    steps = [answer.find(step) for step in ("signs(spec, args)?;", "for module in spec.fixed", "computed(spec, args)?")]
    if min(steps) < 0 or steps != sorted(steps):
        fail("engine.rs does not check signs, ask the corrections, then the operation's own code")
    else:
        ok("engine.rs checks signs first, then asks the corrections, then the operation's own code")


def check_v15_summaries(table: dict[str, Row], v14_ops: list[str]) -> None:
    """The summaries rewritten in v1.5 are of registered, unhidden v1.4
    operations, short plain ASCII, and the ones in the table."""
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
    compare("rewritten summaries", {op: row.summary for op, row in table.items() if row.was is not None},
            summaries, "summaries_v15.json")


def check_v15_hidden(table: dict[str, Row], v14_ops: list[str]) -> None:
    """Hidden duplicates are registered v1.4 operations with registered,
    unhidden canonicals and a fixture, and the table hides exactly these."""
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

    compare("hidden operations", {op: row.hidden for op, row in table.items() if row.hidden},
            {op: (e["canonical"], e["extra_args"]) for op, e in hidden.items()}, "hidden_v15.json")


def check_arms(what: str, table: dict[str, Row], owners: dict[str, tuple[str, ...]]) -> None:
    """Each operation is computed by a module allowed to, which has an arm for it."""
    bad = []
    for opcode, modules in owners.items():
        row = table.get(opcode)
        if row is None or row.module not in modules:
            bad.append(f"{opcode}: computed by {row and row.module}, not {modules}")
        elif f'"{opcode}" =>' not in (ROOT / "src" / f"{row.module}.rs").read_text(encoding="utf-8"):
            bad.append(f"{opcode}: no arm in {row.module}.rs")
    if bad:
        fail(f"{what}: {bad[:10]}")
    else:
        ok(f"{what}: each of the {len(owners)} operations has an arm in its own module")


def check_modules(table: dict[str, Row]) -> None:
    """The v1.4, CAD and v2 rows name the modules that own them."""
    cad = json.loads((ROOT / "full_audit" / "opcodes_v15_cad.json").read_text(encoding="utf-8"))
    cad_ops = cad.get("opcodes", [])
    if cad.get("count") != V15_CAD_COUNT or len(cad_ops) != V15_CAD_COUNT or cad.get("registry_status") != "registered":
        fail(f"v1.5 CAD manifest is not exactly {V15_CAD_COUNT} registered operations")
    else:
        ok(f"v1.5 CAD manifest is {V15_CAD_COUNT} registered operations")
    check_arms("v1.5 CAD", table, {op: ("cad_v15", "cad_std_v15", "cad_mech_v15", "cad_3d_v15", "cad_std_v2") for op in cad_ops})

    themes = V2_MANIFEST.get("themes", {})
    v2_ops = V2_MANIFEST.get("opcodes", [])
    if (V2_MANIFEST.get("registry_status") != "registered" or len(v2_ops) != V2_COUNT
            or sorted(op for e in themes.values() for op in e["opcodes"]) != sorted(v2_ops)):
        fail("full_audit/opcodes_v2.json: themes and opcodes do not list the same registered operations")
    else:
        ok(f"full_audit/opcodes_v2.json lists {V2_COUNT} operations, each in one theme")
    check_arms("v2 themes", table, {op: (Path(e["module"]).stem,) for e in themes.values() for op in e["opcodes"]})

    fixture_doc = json.loads((ROOT / "full_audit" / "fixtures_v15_cad.json").read_text(encoding="utf-8"))
    fixtures = fixture_doc.get("fixtures", {})
    if fixture_doc.get("count") != V15_CAD_COUNT or list(fixtures) != cad_ops:
        fail(f"v1.5 CAD fixtures do not cover exactly the {V15_CAD_COUNT} CAD operations in order")
    else:
        ok(f"v1.5 CAD fixtures cover all {V15_CAD_COUNT} CAD operations")


def check_v1_columns(table: list[Row], legacy_registry: str) -> None:
    """What v1.2 published of an operation is in its row: names, return type,
    argument names where it had them, and the summary the search still reads."""
    old = re.findall(
        r'^\s*op\("([^"]+)",\s*&\[([^\]]*)\],\s*&\[((?:"[^"]*"(?:, )?)*)\],\s*"([^"]+)",\s*"([^"]*)"\)', legacy_registry, re.M)
    names = lambda text: re.findall(r'"([^"]*)"', text)
    bad = [op for (op, aliases, args, returns, summary), row in zip(old, table)
           if (op, names(aliases), returns, summary) != (row.opcode, row.aliases, row.returns, row.summary if row.was is None else row.was)
           or names(args) not in (["args..."], row.args)]
    if len(old) != V12_COUNT or bad:
        fail(f"rows of v1.2 operations changed ({len(old)} read): {bad[:10]}")
    else:
        ok(f"the {V12_COUNT} v1.2 rows keep their names, return types and searched summaries")


def check_one_engine() -> None:
    """The old layers are for tests: no other file may use them."""
    lib = (ROOT / "src" / "lib.rs").read_text(encoding="utf-8")
    layers = {f"{kind}_{v}": f"legacy/{kind}{'' if v == 'v12' else '_' + v}.rs"
              for kind in ("engine", "registry") for v in ("v12", "v13", "v14")}
    bad = [name for name, path in layers.items()
           if f'#[cfg(test)]\n#[path = "{path}"]\npub mod {name};' not in lib]
    pattern = re.compile(r"\b(" + "|".join(layers) + r")\b")
    for path in sorted((ROOT / "src").glob("*.rs")):
        code = path.read_text(encoding="utf-8").split("#[cfg(test)]\nmod tests", 1)[0]
        if path.name != "lib.rs" and pattern.search(re.sub(r"//.*", "", code)):
            bad.append(path.name)
    for name in ("basic", "engine", "find", "operations", "registry"):
        if f"\npub mod {name};\n" not in lib:
            bad.append(f"{name} not declared plainly in lib.rs")
    if bad:
        fail(f"the frozen layers are not test-only: {bad}")
    else:
        ok("one table and one engine: the frozen layers are compiled for tests only")


def main() -> int:
    integrity = source_integrity_map()
    frozen_v12 = [
        "src/model.rs",
        "src/server.rs",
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

    for rel, expected in FROZEN_LAYERS.items():
        path = ROOT / rel
        if not path.is_file():
            fail(f"frozen layer missing: {rel}")
        elif git_blob_sha1(path) != expected:
            fail(f"frozen layer drifted: {rel}")
        else:
            ok(f"frozen layer preserved: {rel}")

    # Release metadata is pinned to the package version being released (2.23.0).
    cargo_toml = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    package_version = re.search(r'^\s*version\s*=\s*"([^"]+)"', cargo_toml, re.M)
    if package_version is None or package_version.group(1) != EXPECTED_DEV_PACKAGE_VERSION:
        fail("release Cargo.toml metadata is not 2.23.0")
    else:
        ok("release package metadata is pinned to 2.23.0")

    cargo_lock = (ROOT / "Cargo.lock").read_text(encoding="utf-8")
    locked_version = re.search(
        r'\[\[package\]\]\s+name\s*=\s*"yekaterina"\s+version\s*=\s*"([^"]+)"',
        cargo_lock,
        re.M,
    )
    if locked_version is None or locked_version.group(1) != EXPECTED_DEV_PACKAGE_VERSION:
        fail("release Cargo.lock metadata is not 2.23.0")
    else:
        ok("Cargo.lock is synchronized with 2.23.0 package metadata")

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

    v13_manifest = json.loads(
        (ROOT / "full_audit" / "opcodes_v13_transformer_candidate.json").read_text(encoding="utf-8")
    )
    v13_ops = v13_manifest.get("opcodes", [])
    if v13_manifest.get("count") != V13_COUNT or v13_manifest.get("registry_status") != "registered":
        fail("v1.3 transformer manifest is not the frozen 15-op registered layer")
    else:
        ok("v1.3 transformer layer remains 15 registered operations")

    v14_manifest = json.loads(
        (ROOT / "full_audit" / "opcodes_v14_math_agent.json").read_text(encoding="utf-8")
    )
    v14_ops = v14_manifest.get("opcodes", [])
    if v14_manifest.get("count") != V14_COUNT or v14_manifest.get("registry_status") != "registered":
        fail("v1.4 math manifest is not exactly four registered operations")
    else:
        ok("v1.4 math layer is exactly four registered operations")

    all_ops = v12_ops + v13_ops + v14_ops
    cad_ops = json.loads((ROOT / "full_audit" / "opcodes_v15_cad.json").read_text(encoding="utf-8")).get("opcodes", [])
    expected = all_ops + cad_ops + V2_MANIFEST.get("opcodes", [])
    table = rows()
    opcodes = [row.opcode for row in table]
    if opcodes != expected:
        at = next((i for i, (a, b) in enumerate(zip(opcodes, expected)) if a != b), min(len(opcodes), len(expected)))
        fail(f"src/operations.rs differs from the manifests at row {at}: {opcodes[at:at + 1]} against {expected[at:at + 1]}")
    elif len(set(opcodes)) != V2_TOTAL_COUNT or len(opcodes) != V2_TOTAL_COUNT:
        fail(f"src/operations.rs does not hold {V2_TOTAL_COUNT} different operations")
    else:
        ok(f"src/operations.rs is the {V2_TOTAL_COUNT} operations of the manifests, in order")
    by_name = {row.opcode: row for row in table}

    legacy_registry = (ROOT / "src" / "legacy" / "registry.rs").read_text(encoding="utf-8")
    check_v1_columns(table, legacy_registry)
    check_one_engine()
    check_arms("v1.4 math", by_name, {op: ("math_v14",) for op in v14_ops})

    fixture_doc = json.loads(
        (ROOT / "full_audit" / "fixtures_v14_math_agent.json").read_text(encoding="utf-8")
    )
    fixtures = fixture_doc.get("fixtures", {})
    if fixture_doc.get("count") != V14_COUNT or set(fixtures) != set(v14_ops):
        fail("v1.4 runtime fixtures do not cover exactly the four new math operations")
    else:
        ok("v1.4 runtime fixtures cover all four new math operations")

    find = (ROOT / "src" / "find.rs").read_text(encoding="utf-8")
    for phrase in [
        "solve linear equation",
        "system of equations",
        "solve proportion",
        "round to significant figures",
        "quadratic equation",
    ]:
        if phrase not in find:
            fail(f"agent discovery hint missing: {phrase}")
        else:
            ok(f"agent discovery hint present: {phrase}")

    check_integrity_record(integrity)
    check_v15_signatures(by_name, legacy_registry)
    check_modules(by_name)
    check_v15_hidden(by_name, all_ops)
    check_v15_summaries(by_name, all_ops)
    check_v15_guards(by_name, all_ops)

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
