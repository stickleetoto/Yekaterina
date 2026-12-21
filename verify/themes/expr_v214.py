"""Theme v2.14 expressions: expr.eval (the frozen expression grammar).

Independent of src/ (deliberately not read). The contract is taken from the
documentation and from yk.spec; every expected value is computed here, never
copied from the engine.

Contract (sources):
- yk.spec expr.eval: a = [{e, v?}], r = number. `e` is the expression string,
  `v` an optional object of variable values (bench/workloads.py single.expr_eval
  uses {"e": "a*b+1", "v": {"a": 2, "b": 5}}).
- Grammar (docs/THEME_NUMERIC.md "frozen expression operations", KNOWN_ISSUES.md
  "The frozen expression grammar reads -2^2 as 4 and has no functions"):
  numbers, variables, + - * / ^, parentheses; no functions and no constants;
  unary minus binds tighter than ^, so -x^2 is (-x)^2 and -2^2 = 4. That is a
  documented, deliberately kept convention (deferred "with a migration note"),
  so it is asserted here as the contract; MATH_CONVENTION below lists what the
  mathematical convention would give instead.
- ^ is right-associative (2^3^2 = 2^9), the mathematical convention; the docs
  do not state associativity for the frozen grammar (see REPORT.md).
- Arithmetic is IEEE double, round to nearest, evaluated along the parse tree
  (+ - * / left-associative). Python floats are the same IEEE operations, so
  + - * / cases are exact (tol 0). ^ is checked against a correctly rounded
  mpmath value with 1 ulp (libm pow is faithfully, not correctly, rounded);
  ^ cases whose exact result is a double (2^10, 0^0, 2^-1074, ...) are tol 0
  (a faithful pow and C99 return them exactly; 0.0 is never accepted for the
  smallest subnormal).
- Contract decision v2.14 (main agent): a non-finite intermediate result is
  NONFINITE (finiteness is checked after every operation and literal), so
  1/(1e308*10) is NONFINITE, not 0.0. Underflow to 0 is not non-finite:
  1/(1e-200*1e-200) stays DIV0, (1e-200*1e-200)*1e200 is 0.0 (not asserted).
- Errors (docs/ROADMAP.md Q2, docs/V11_PARALLEL_MODEL.md, KNOWN_ISSUES.md
  "Hard request/result ceilings"): ARG wrong arity / missing key, TYPE wrong
  JSON type, DIV0 division by an exact zero, NONFINITE a non-finite result (no
  silent NaN / inf), LIMIT the ceilings MAX_EXPR_LEN 4096 and MAX_PARAMS 32
  (read as the variable count; a formula UDO's parameters are its variables).
  EXPR (malformed expression), VAR (unknown variable) and NAME (invalid
  variable name) are not named in the docs; they are the engine's vocabulary
  and are pinned as such (REPORT.md lists them as vocabulary, not derived).
- MAX_DEPTH 64 has no documented unit. Asserted only where every reading
  agrees: 20 nested parentheses and 60 unary minus evaluate; 65 nested
  parentheses / 65 unary minus / 65 chained ^ are LIMIT. The band in between
  is reported in REPORT.md, not asserted.

Defects (KNOWN_DEFECTS at the end, not in CASES / ERRORS; 11 entries, 2 causes):
a wrong JSON type for e answers ARG (3); an intermediate inf divided away gives
a silent 0.0 / -0.0 instead of NONFINITE (8).
"""
from __future__ import annotations

import math
import random
import re
from fractions import Fraction

import mpmath

mpmath.mp.prec = 300

OP = "expr.eval"


# ---------------------------------------------------------------- reference

class RefError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|(.))")


def _tokens(src):
    out, pos = [], 0
    src = src.rstrip(" ")
    while pos < len(src):
        m = _TOKEN.match(src, pos)
        if not m:
            raise RefError("EXPR")
        pos = m.end()
        num, name, ch = m.groups()
        if num is not None:
            out.append(("num", float(num)))          # Python float(): correctly rounded
        elif name is not None:
            out.append(("name", name))
        elif ch is not None and ch in "+-*/^()":
            out.append((ch, None))
        else:
            raise RefError("EXPR")
    return out


def _to_float(x: mpmath.mpf) -> float:
    """Correctly rounded double of an mpmath value (Fraction -> float is exact rounding)."""
    if x == 0:
        return 0.0
    man, exp = x.man_exp
    fr = Fraction(int(man)) * (Fraction(2) ** int(exp))
    try:
        return float(fr)
    except OverflowError:
        return math.inf if fr > 0 else -math.inf


def ref_pow(a: float, b: float) -> float:
    """IEEE/C99 pow on doubles, correctly rounded (the definition libm approximates)."""
    if b == 0:
        return 1.0                                   # C99 F.9.4.4: pow(x, +-0) = 1
    if a == 1:
        return 1.0
    if a == 0:
        if b < 0:
            return math.inf
        return 0.0 if not (b.is_integer() and int(b) % 2 == 1) else a
    if a < 0:
        if not b.is_integer():
            return math.nan
        mag = ref_pow(-a, b)
        return -mag if int(b) % 2 == 1 else mag
    v = mpmath.power(mpmath.mpf(a), mpmath.mpf(b))
    return _to_float(v)


def _fin(x: float) -> float:
    """Contract decision (v2.14): every operation's result must be finite."""
    if not math.isfinite(x):
        raise RefError("NONFINITE")
    return x


def ref_eval(src: str, env: dict | None = None) -> float:
    """The documented frozen grammar. Raises RefError(DIV0 / NONFINITE / VAR / EXPR)."""
    env = env or {}
    toks = _tokens(src)
    pos = 0

    def peek():
        return toks[pos][0] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def expr():
        v = term()
        while peek() in ("+", "-"):
            op = take()[0]
            w = term()
            v = _fin(v + w if op == "+" else v - w)
        return v

    def term():
        v = power()
        while peek() in ("*", "/"):
            op = take()[0]
            w = power()
            if op == "*":
                v = _fin(v * w)
            else:
                if w == 0:
                    raise RefError("DIV0")
                v = _fin(v / w)
        return v

    def power():
        base = unary()
        if peek() == "^":
            take()
            return _fin(ref_pow(base, power()))    # right-associative
        return base

    def unary():
        if peek() == "-":
            take()
            return -unary()                          # binds tighter than ^
        return primary()

    def primary():
        kind = peek()
        if kind == "num":
            return _fin(take()[1])
        if kind == "name":
            name = take()[1]
            if name not in env:
                raise RefError("VAR")
            return float(env[name])
        if kind == "(":
            take()
            v = expr()
            if peek() != ")":
                raise RefError("EXPR")
            take()
            return v
        raise RefError("EXPR")

    if not toks:
        raise RefError("EXPR")
    value = expr()
    if pos != len(toks):
        raise RefError("EXPR")
    if not math.isfinite(value):
        raise RefError("NONFINITE")
    return value


def _ulp(x: float) -> float:
    return math.ulp(x) if x != 0 else 5e-324


def E(e, v=None):
    a = {"e": e}
    if v is not None:
        a["v"] = v
    return [a]


def case(e, v=None, tol=0.0):
    return (OP, E(e, v), ref_eval(e, v), tol)


def xcase(e, v=None):
    """A ^ case whose exact result is a double: a faithful pow (and C99 for the special cases)
    must return it exactly, so tol 0 (and 0.0 is never accepted for a non-zero result)."""
    want = ref_eval(e, v)
    exact = _exact_pow_value(e)
    assert exact is not None and float(exact) == want and Fraction(want) == exact, (e, want, exact)
    return (OP, E(e, v), want, 0.0)


def _exact_pow_value(e):
    m = re.fullmatch(r"\(?(-?[\d.]+(?:e\d+)?)\)?\^\(?(-?[\d.]+(?:e\d+)?)\)?", e)
    if not m:
        return None
    a, b = Fraction(m.group(1)), Fraction(m.group(2))
    if b.denominator != 1:
        return None
    b = int(b)
    if a == 1 or b == 0:
        return Fraction(1)
    if a == -1:
        return Fraction(1 if b % 2 == 0 else -1)
    if a == 0:
        return Fraction(0) if b > 0 else None
    return a ** b


def pcase(e, v=None):
    """A case whose value goes through ^: 1 ulp of the correctly rounded value."""
    want = ref_eval(e, v)
    return (OP, E(e, v), want, _ulp(want))


# ------------------------------------------------------------------- values

CASES = [
    # precedence and associativity of + - * /
    case("1+2*3"), case("(1+2)*3"), case("1-2-3"), case("1-(2-3)"), case("8/4/2"), case("8/(4/2)"),
    case("2*3+4*5"), case("2+3*4-5/2"), case("1-2+3"), case("2/4*8"), case("(((1+2)*3)-4)/5"),
    case("7-3*2/4+1"), case("100/10/10/10"), case("1-1-1-1-1"),
    # whitespace
    case(" 1 + 2 "), case("\t3*\t4"),
    # unary minus (documented: binds tighter than ^)
    case("-2^2"), case("-(2^2)"), case("0-2^2"), case("(-2)^2"), case("-2^3"), case("-(2)^2"),
    case("2^-2"), case("-2^-2"), case("2*-3"), case("1+-1"), case("1--1"), case("--2"), case("-1"),
    case("-x^2", {"x": 3}), case("-x^3", {"x": 2}), case("2^-x^2", {"x": 2}),
    # ^ right-associative
    case("2^3^2"), case("(2^3)^2"), case("2^2^3"), case("2*3^2"), case("2^3*2"), case("2^3+1"),
    # floating point: exact IEEE results
    case("0.1+0.2"), case("1/3"), case("2/3"), case("0.1*3"), case("1-0.9"), case("1e16+1"), case("1e16+2"),
    case("1/3*3"), case("(0.1+0.2)+0.3"), case("0.1+(0.2+0.3)"),
    # literals
    case("1.5"), case("1.5e3"), case("1E3"), case("2.5e-3"), case("1e+2"), case("0"), case("007"),
    case("1" * 300), case("0." + "0" * 300 + "1"), case("1e-400"), case("1e308"),
    case("4.9e-324"), case("2.2250738585072014e-308"), case("1.7976931348623157e308"),
    case("0" * 4095 + "1"),
    # negative zero
    case("-0"), case("0*-1"), case("-0+0"),
    # variables
    case("x", {"x": 2}), case("x*y+1", {"x": 2, "y": 5}), case("a*b+1", {"a": 2, "b": 5}),
    case("x_1+x2", {"x_1": 5, "x2": 1}), case("e", {"e": 10}), case("pi*2", {"pi": 3}),
    case("x/y", {"x": 1, "y": 3}), case("x", {"x": 1.5e-310}), case("x", {"x": -1e308}),
    case("x*1", {"x": 2 ** 53 + 1}), case("x+1", {"x": 2.5, "unused": 7}),
    case("+".join(f"v{i}" for i in range(32)), {f"v{i}": i + 1 for i in range(32)}),
    # under- and overflow that stay finite
    case("1e-308/1e10"), case("1e-200*1e-200"), case("1e308+1e292"), case("-1e308-1e292"),
    case("1e308*1.5/2"),
    # nesting inside every reading of MAX_DEPTH 64 (see REPORT.md)
    case("(" * 20 + "1" + ")" * 20), case("(" * 10 + "1+2" + ")" * 10 + "*3"),
    case("-" * 60 + "1"), case("-" * 59 + "1"),
    # length: exactly MAX_EXPR_LEN 4096 characters
    case("1" + "+1" * 2047 + " "), case("+".join(["1"] * 2048)[:4095]),
    case("+".join(["1"] * 1000)),
    # ^ (1 ulp of the correctly rounded value)
    # exactly representable results: tol 0 (reviewer B)
    xcase("2^10"), xcase("3^20"), xcase("10^22"), xcase("2^1023"), xcase("(-2)^3"), xcase("(-2)^-3"),
    xcase("0^0"), xcase("0^2"), xcase("1^1e308"), xcase("(-1)^1e300"), xcase("2^-1074"), xcase("0.5^1074"),
    # inexact: 1 ulp of the correctly rounded value
    pcase("2^0.5"), pcase("10^-5"), pcase("3^40"), pcase("2^-1080"), pcase("x^y", {"x": 2, "y": 0.5}),
    pcase("2^0.5^2"), pcase("1.0000001^1e7"), pcase("1e10^30"), pcase("7^-0.25"),
]
assert len(CASES[-1]) == 4
assert len("1" + "+1" * 2047 + " ") == 4096 and len("+".join(["1"] * 2048)[:4095]) == 4095

# What the mathematical convention (unary minus below ^) would give instead of
# the documented frozen convention; not asserted (KNOWN_ISSUES.md defers it).
MATH_CONVENTION = [
    ("-2^2", -4.0), ("-2^3", -8.0), ("-(2)^2", -4.0), ("-2^-2", -0.25), ("-x^2 (x=3)", -9.0),
    ("2^-x^2 (x=2)", 0.0625),
]

# -------------------------------------------------------------------- errors

LONG_4097 = "1" + "+1" * 2047 + "  "
assert len(LONG_4097) == 4097

ERRORS = [
    # arity / shape
    (OP, [], "ARG"), (OP, [{}], "ARG"), (OP, [{"v": {"x": 1}}], "ARG"), (OP, [{"e": "1"}, 2], "ARG"),
    (OP, [{"e": "1"}, {"e": "2"}], "ARG"),
    # wrong JSON type
    (OP, ["1+1"], "TYPE"), (OP, [None], "TYPE"), (OP, [1], "TYPE"), (OP, [[{"e": "1"}]], "TYPE"),
    (OP, [{"e": 1}], "TYPE"), (OP, [{"e": None}], "TYPE"), (OP, [{"e": ["1"]}], "TYPE"),
    (OP, [{"e": "1", "v": []}], "TYPE"), (OP, [{"e": "1", "v": "x=1"}], "TYPE"),
    (OP, E("x*1", {"x": "2"}), "TYPE"), (OP, E("x*1", {"x": True}), "TYPE"),
    (OP, E("x*1", {"x": None}), "TYPE"), (OP, E("x*1", {"x": [1]}), "TYPE"), (OP, E("x*1", {"x": {"y": 1}}), "TYPE"),
    # malformed expressions
    *[(OP, E(e), "EXPR") for e in ["", "   ", "1+", "(1", "1)", "()", "1 2", "1..2", "1e", "2**3", "1,2",
                                   "2(3)", "(2)(3)", "*1", "1/", "^2", "1+*2", "((1)", "1=1", "1;2", "$x",
                                   "1+(2", "#", "1 + ", "[1]", "{1}", "1e+"]],
    (OP, E("x y", {"x": 1, "y": 2}), "EXPR"),
    # unknown variables (no constants exist)
    *[(OP, E(e), "VAR") for e in ["x+1", "pi", "e", "inf", "nan", "NaN", "Infinity", "x"]],
    (OP, E("x+y", {"x": 1}), "VAR"),
    # invalid variable names in v
    (OP, E("1", {"1x": 1}), "NAME"), (OP, E("1", {"a b": 1}), "NAME"), (OP, E("1", {"": 1}), "NAME"),
    # division by an exact zero
    *[(OP, E(e), "DIV0") for e in ["1/0", "0/0", "1/(2-2)", "-1/0", "1/(0*5)", "1/-0"]],
    (OP, E("x/(x-x)", {"x": 3}), "DIV0"), (OP, E("1/x", {"x": 0}), "DIV0"),
    (OP, E("1/(1e-200*1e-200)"), "DIV0"),      # the divisor is an exact double zero
    # non-finite results
    *[(OP, E(e), "NONFINITE") for e in ["1e400", "-1e400", "1e308*10", "-1e308*10", "1e308+1e308",
                                        "2^1024", "2^1023*2", "1e308*10-1e308*10", "1e308*10/10",
                                        "10^309", "(-10)^309", "0.5^-1075", "1e200*1e200*0",
                                        "1" * 310]],
    (OP, E("x*x", {"x": 1e200}), "NONFINITE"),
    # contract decision v2.14: a non-finite intermediate is NONFINITE (per-operation check)
    *[(OP, E(e), "NONFINITE") for e in ["1/(1e308*10)", "-1/(1e308*10)", "1/(2^1024)", "2^1024/2^1000",
                                        "1e-300/(1e308*1e10)", "(1e308*10)*0", "0*1e400", "1/1e400",
                                        "(2^1024)^-1", "1/(1e308+1e308)"]],
    (OP, E("1/(x*x)", {"x": 1e200}), "NONFINITE"),
    # limits
    (OP, E(LONG_4097), "LIMIT"), (OP, E("0" * 4096 + "1"), "LIMIT"), (OP, E(" " * 4097), "LIMIT"),
    (OP, E("(" * 65 + "1" + ")" * 65), "LIMIT"), (OP, E("(" * 200 + "1" + ")" * 200), "LIMIT"),
    (OP, E("-" * 65 + "1"), "LIMIT"), (OP, E("^".join(["1"] * 66)), "LIMIT"),
    (OP, E("+".join(f"v{i}" for i in range(33)), {f"v{i}": 1 for i in range(33)}), "LIMIT"),
    (OP, E("1", {f"v{i}": 1 for i in range(33)}), "LIMIT"),
]
for _op, _a, _code in ERRORS:     # the reference agrees with every value-level error it can model
    if _code in ("DIV0", "NONFINITE", "VAR") and isinstance(_a[0], dict) and isinstance(_a[0].get("e"), str) \
            and len(_a[0]) <= 2 and (_a[0].get("v") is None or isinstance(_a[0]["v"], dict)):
        try:
            ref_eval(_a[0]["e"], _a[0].get("v"))
        except RefError as err:
            assert err.code == _code, (_a, err.code, _code)
        else:
            raise AssertionError(("reference returned a value", _a))


# ---------------------------------------------------------------- properties

def _either(run, e, allowed, v=None):
    kind, got = run(OP, E(e, v))
    ok = any((kind == "err" and got == a) if isinstance(a, str) else
             (kind == "ok" and isinstance(got, (int, float)) and got == a) for a in allowed)
    return [] if ok else [f"{e!r} -> {kind} {got!r}, expected one of {allowed!r}"]


def prop_documented_alternatives(run):
    """Inputs where the docs allow more than one answer; anything else fails."""
    out = []
    # no functions: an identifier followed by '(' is an unknown variable or a syntax error
    for e in ["sin(1)", "sqrt(4)", "abs(-1)", "max(1,2)", "log(10)"]:
        out += _either(run, e, ["VAR", "EXPR"])
    # malformed and naming an unknown variable: which error wins is not documented
    for e in ["x y", "x+", "(x", "x 1"]:
        out += _either(run, e, ["VAR", "EXPR"])
    # negative base to a non-integer power: NaN in IEEE -> NONFINITE or DOMAIN
    for e in ["(-8)^(1/3)", "(-2)^0.5", "-8^(1/3)", "(-1)^0.5"]:
        out += _either(run, e, ["NONFINITE", "DOMAIN"])
    # zero to a negative power: pole -> NONFINITE or DIV0
    for e in ["0^-1", "0^-0.5", "(-0)^-3"]:
        out += _either(run, e, ["NONFINITE", "DIV0"])
    return out


def _rand_expr(rng, depth=0):
    r = rng.random()
    if depth > 4 or r < 0.3:
        k = rng.random()
        if k < 0.4:
            return str(rng.randint(0, 99))
        if k < 0.7:
            return f"{rng.randint(0, 999)}.{rng.randint(0, 999):03d}"
        if k < 0.85:
            return rng.choice(["x", "y", "z"])
        return f"{rng.randint(1, 9)}e{rng.randint(-20, 20)}"
    if r < 0.4:
        return "-" + _rand_expr(rng, depth + 1)
    if r < 0.55:
        return "(" + _rand_expr(rng, depth + 1) + ")"
    return _rand_expr(rng, depth + 1) + rng.choice(["+", "-", "*", "/"]) + _rand_expr(rng, depth + 1)


def prop_random_arithmetic(run):
    """600 random + - * / unary-minus expressions: exact IEEE agreement (tol 0) or the same error."""
    rng = random.Random(214)
    env = {"x": 2.5, "y": -0.125, "z": 3.0e-7}
    out = []
    n = 0
    while n < 600:
        e = _rand_expr(rng)
        if len(e) > 300:
            continue
        n += 1
        try:
            want = ("ok", ref_eval(e, env))
        except RefError as err:
            want = ("err", err.code)
        got = run(OP, E(e, env))
        if want[0] != got[0] or (want[0] == "err" and want[1] != got[1]) or \
                (want[0] == "ok" and not (isinstance(got[1], (int, float)) and got[1] == want[1]
                                          and math.copysign(1, got[1]) == math.copysign(1, want[1]))):
            out.append(f"{e!r} -> {got!r}, expected {want!r}")
    return out


def prop_random_pow(run):
    """300 random a^b (a > 0): within 1 ulp of the correctly rounded value."""
    rng = random.Random(2140)
    out = []
    for _ in range(300):
        a = rng.choice([rng.uniform(0, 4), rng.uniform(0, 1e3), 10 ** rng.uniform(-30, 30)])
        b = rng.choice([rng.uniform(-10, 10), float(rng.randint(-40, 40)), rng.uniform(-200, 200)])
        e = "x^y"
        want = ref_pow(a, b)
        got = run(OP, E(e, {"x": a, "y": b}))
        if not math.isfinite(want):
            if got != ("err", "NONFINITE"):
                out.append(f"{a!r}^{b!r} -> {got!r}, expected NONFINITE")
            continue
        if got[0] != "ok" or abs(got[1] - want) > _ulp(want):
            out.append(f"{a!r}^{b!r} -> {got!r}, expected {want!r} (1 ulp)")
    return out


def prop_variables_equal_literals(run):
    """Substituting a variable by its value as a literal changes nothing (repr round-trips exactly)."""
    rng = random.Random(21401)
    out = []
    for _ in range(100):
        x = rng.choice([rng.uniform(-1e6, 1e6), 10 ** rng.uniform(-300, 300), rng.randint(-10 ** 6, 10 ** 6)])
        tmpl = rng.choice(["{x}*3+1", "({x})/7", "1-({x})", "({x})*({x})"])
        a = run(OP, E(tmpl.format(x="x"), {"x": x}))
        lit = repr(float(x)) if not isinstance(x, int) else str(x)
        b = run(OP, E(tmpl.format(x=lit)))
        if a != b:
            out.append(f"{tmpl} x={x!r}: variable {a!r} vs literal {b!r}")
    return out


def prop_length_boundary(run):
    """MAX_EXPR_LEN 4096: the same expression at 4096 characters evaluates, at 4097 it is LIMIT."""
    out = []
    for n, want in [(4095, ("ok", 1.0)), (4096, ("ok", 1.0)), (4097, ("err", "LIMIT")), (5000, ("err", "LIMIT"))]:
        e = "(1)" + " " * (n - 3)
        got = run(OP, E(e))
        if got != want:
            out.append(f"length {n}: {got!r}, expected {want!r}")
    return out


PROPERTIES = [prop_documented_alternatives, prop_random_arithmetic,
              prop_random_pow, prop_variables_equal_literals, prop_length_boundary]


# ------------------------------------------------------------------- defects

_NOTE_TYPE = ("a required key of the wrong JSON type answers ARG; ROADMAP Q2 makes a wrong type TYPE, and the "
              "engine itself answers TYPE for v of the wrong type ([] / string). Likely cause: the argument "
              "decoder treats 'missing' and 'not a string' as one case. Cosmetic.")

_NOTE_INTER = ("contract decision v2.14: a non-finite intermediate result is NONFINITE (per-operation finiteness "
               "check). v2.12.0 checks only the final value, so an intermediate inf that is divided away gives a "
               "silent 0.0 / -0.0. It already answers NONFINITE where the inf survives to the end (1e308*10/10).")

_ENGINE_WRONG = [   # (op, args, result key or None, engine result)
]
_ERRORS_WRONG = [   # (op, args, engine result, note)
    (OP, [{"e": 1}], ("err", "ARG"), _NOTE_TYPE),
    (OP, [{"e": None}], ("err", "ARG"), _NOTE_TYPE),
    (OP, [{"e": ["1"]}], ("err", "ARG"), _NOTE_TYPE),
    (OP, E("1/(1e308*10)"), ("ok", 0.0), _NOTE_INTER),
    (OP, E("-1/(1e308*10)"), ("ok", -0.0), _NOTE_INTER),
    (OP, E("1/(2^1024)"), ("ok", 0.0), _NOTE_INTER),
    (OP, E("1e-300/(1e308*1e10)"), ("ok", 0.0), _NOTE_INTER),
    (OP, E("1/1e400"), ("ok", 0.0), _NOTE_INTER + " The literal 1e400 is itself non-finite."),
    (OP, E("(2^1024)^-1"), ("ok", 0.0), _NOTE_INTER),
    (OP, E("1/(1e308+1e308)"), ("ok", 0.0), _NOTE_INTER),
    (OP, E("1/(x*x)", {"x": 1e200}), ("ok", 0.0), _NOTE_INTER),
]
_ALL_CASES = CASES
_wrong = {(op, repr(a), key) for op, a, key, _ in _ENGINE_WRONG}


def _key(c):
    op, a, want, _ = c
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
assert len(_expected) == len(_ALL_CASES), "duplicate case"
assert _wrong <= set(_expected)
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
_ALL_ERRORS = ERRORS
_err_code = {(op, repr(a)): code for op, a, code in _ALL_ERRORS}
assert len(_err_code) == len(_ALL_ERRORS), "duplicate error case"
_err_wrong = {(op, repr(a)) for op, a, _, _ in _ERRORS_WRONG}
assert _err_wrong <= set(_err_code)
ERRORS = [e for e in _ALL_ERRORS if (e[0], repr(e[1])) not in _err_wrong]
KNOWN_DEFECTS = ([(op, a, eng, _expected[(op, repr(a), key)], "") for op, a, key, eng in _ENGINE_WRONG]
                 + [(op, a, eng, _err_code[(op, repr(a))], note) for op, a, eng, note in _ERRORS_WRONG])

# v2.14 fixed every recorded defect before release except expr.eval's ARG for a
# non-string e: that check is in src/server.rs, a frozen v1.2 artifact
# (KNOWN_ISSUES). The fixed cases are asserted again.
def _frozen_server(d):
    return d[0] == "expr.eval" and d[3] == "TYPE"


FIXED_IN_V2_14 = [d for d in KNOWN_DEFECTS if not _frozen_server(d)]
KNOWN_DEFECTS = [d for d in KNOWN_DEFECTS if _frozen_server(d)]
CASES = CASES + [c for c in _ALL_CASES if _key(c) in _wrong]
ERRORS = ERRORS + [e for e in _ALL_ERRORS if (e[0], repr(e[1])) in _err_wrong and not (e[0] == "expr.eval" and e[2] == "TYPE")]
