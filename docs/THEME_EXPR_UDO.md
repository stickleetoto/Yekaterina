# Theme v2.14: Expressions and stateful operations

> Code: `src/formula.rs` (expression evaluator), `src/user_ops.rs` (user operations),
> `src/storage.rs` (snapshot store). `src/server.rs` (dispatch, MAX_UDO_DEPTH,
> MAX_PIPE) is a frozen v1.2 artifact and is unchanged.
> References: `verify/themes/expr_v214.py`, `udo_v214.py`, `pipeline_v214.py`,
> `scripts/verify_udo_state_v214.py` (restarts, concurrency, store failure, no-op
> writes; CI runs it with `--skip-limits`).

## How it was checked

One agent derived the contract from the documentation (ARCHITECTURE, UDO_PACKS,
V11_SAFETY_MODEL, V11_PARALLEL_MODEL, bench/README) and `yk.spec`, without reading the
implementation, and wrote the references; a second agent reviewed them, recomputed 149
expected values independently (no disagreement) and found one isolation gap (a case
that touched the default store), fixed before any of it was committed. Every server the
references start has its own `YEKATERINA_HOME` in a temporary folder.

## Fixed (found by the references on v2.12.0)

| Cause | Before | Now |
|---|---|---|
| Non-finite intermediate value | `1/(1e308*10)` = 0.0, `1/1e400` = 0.0 (only the final value was checked) | NONFINITE; every sum, difference, product, quotient, power and literal is checked, and reported after parsing so other errors keep their v1 precedence (`tests/formula_bit_identity.rs`). Underflow to 0 is not an error: `1/(1e-200*1e-200)` stays DIV0. The evaluator also serves user formulas and the `num.`, `ode.`, `optimize.` and `series.` expressions: an expression that overflows on the way to a finite value is NONFINITE there too |
| Composite chain deeper than 32 | accepted at definition, CYCLE at call; redefining a child could deepen a parent | LIMIT at `udo.composite` and `udo.import`; loading a stored snapshot is unchanged |
| Wrong JSON type for `op`, `expr`, `pipe` | ARG | TYPE (a missing field stays ARG) |
| No-op mutation (`udo.remove` of an absent op, `udo.uninstall` of an absent pack) | wrote a snapshot generation; three evicted every fallback; created a store where none existed | no write; an empty registry is never written where no store exists |

## Kept (documented, not changed)

- `expr.eval` with a non-string `e` answers ARG (TYPE would be the rule): the check is
  in `src/server.rs`, frozen (`KNOWN_ISSUES.md`).
- `-2^2` is 4: unary minus binds before `^` (frozen grammar, `KNOWN_ISSUES.md`).
- An empty formula body is LIMIT, like an empty composite or pack; `expr.eval("")` is
  EXPR.
- MAX_DEPTH 64 counts parser recursion levels, not parentheses: 20 nested parentheses
  work, 21 are LIMIT; unary minus and `^` chains stop at 61.
- A request that sets more than one of `pipe`, `ops` and `op` runs only one
  (`pipe`, then `ops`, then `op`).
- Without `all`, intermediate pipeline results still count against the result budget
  (150 steps of a 1,000-value cumsum are OUT_LIMIT).
- Several processes sharing one store are unsupported (as documented): concurrent
  writers lose definitions silently. One server per `YEKATERINA_HOME`.
- A snapshot holding a cycle or an over-deep chain is dropped at load (the server starts
  with the previous generation or empty).

## Discovery

14 held-out requests (`full_audit/discovery_v2_14_expr_udo_holdout.json`), written
before measuring: top-1 64.3 %, top-5 64.3 % (phrases 100 %, sentences 58.3 %); gated.
Sentences such as "save a reusable formula" find nothing: a target of the v2.16
tuning set, which is separate from this held-out set.
