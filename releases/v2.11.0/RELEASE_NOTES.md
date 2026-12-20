# Yekaterina v2.11.0 — Release Notes

Theme **v2.11 Units, percentages and finance**. Every unit, percentage and
finance operation is checked against exact definitions, and 63 defects are
fixed.

## Highlights

- **Units you can trust.** Unit names used to match case-insensitively, so
  `1 mW` converted as a megawatt (1e6 W), `Mg` as a milligram and `kb` as
  kilobytes. Names now match exactly first and fold case only when
  unambiguous; milli units, megagram / tonne and bit units (`b`, `kb`, `Mb`,
  ...) are added; psi is exact.
- **Finance without cancellation.** Compound interest, effective / nominal /
  real rates, CAGR, loan payment, balance, total interest, amortization,
  annuities and bond prices use expm1 / log1p forms: no more 55 % errors at
  tiny rates or overflow on long terms.
- **IRR that works on real cash flows.** A 30-year monthly mortgage (361 flows)
  returns its rate; with two roots the one nearest 10 % (Excel's default
  guess) is returned; all-zero flows are refused.
- **Behaviour changes:** `b` now means bit; an ambiguous unit spelling such
  as `mw` is refused (UNIT).
- 1,593 operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
unit.power(1, "mW", "W")                -> 0.001   (was 1000000)
fin.loan_payment(200000, 6, 360)        -> 1199.10
fin.loan_total_interest(200000, 6, 360) -> 231676.38
fin.irr([-100, 230, -132])              -> 10.0    (was NO_CONVERGE)
```

## Verification

All CI gates on the release commit, including the new reference file,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_FINANCE.md` in the source repository.

## License

Apache License 2.0.
