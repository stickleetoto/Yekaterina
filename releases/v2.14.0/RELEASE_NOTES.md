# Yekaterina v2.14.0 — Release Notes

Theme **v2.14 Expressions and stateful operations**. The expression language, user-defined
operations (`udo.*`) and pipelines are now checked against an independent reference,
including what happens across restarts, under concurrent requests and when the store
cannot be written.

## Fixed

- **Overflow inside an expression is reported.** `1/(1e308*10)` used to answer 0.0
  because only the final value was checked; every intermediate value is now checked
  and the answer is NONFINITE. Underflow to zero is still allowed.
- **Over-deep composites are refused when defined.** A chain of more than 32 nested
  composites could be defined but never run (it answered CYCLE); `udo.composite` and
  `udo.import` now answer LIMIT, and a redefinition that would make another composite
  too deep is refused too.
- **Wrong field types answer TYPE.** `udo.formula` with `expr: 1`, `op: 1`, or
  `udo.composite` with `pipe: "x"`, answered ARG.
- **No-op changes leave the store alone.** Removing an operation that does not exist
  used to write a new snapshot generation each time; three such calls evicted every
  fallback snapshot. Nothing is written now when nothing changes.

## Unchanged by design

`-2^2` is 4, empty formula bodies answer LIMIT, one server per `YEKATERINA_HOME`
(several processes sharing a store are unsupported), and `expr.eval` with a non-string
`e` answers ARG (frozen dispatcher). See `docs/THEME_EXPR_UDO.md`.

## Verification

All CI gates on the release commit, including the new reference files and the udo
state check, golden 527/527, the frozen full audit and every theme file. Value coverage
1,490 of 1,500 visible operations.

## License

Apache License 2.0.
