# Theme v2.18: Finance 2

Dated cash flows, day counts, payments in advance and bond analysis: ten operations in
`src/fin_v2.rs`. Reference: `verify/themes/finance2.py` (680 values, 185 errors, 8 laws),
written from a contract by an author who did not read the implementation, with exact
fractions and 50-digit arithmetic.

| Operation | Arguments | Result |
|---|---|---|
| `fin.day_count` | start, end, convention | days |
| `fin.year_fraction` | start, end, convention | years |
| `fin.xnpv` | rate %, flows, dates | net present value on the first date |
| `fin.xirr` | flows, dates | % per year |
| `fin.annuity_due_pv`, `fin.annuity_due_fv` | payment, rate %, periods | payments at the start of each period |
| `fin.accrued_interest` | face, annual coupon %, last coupon date, settlement date, convention | interest since the last coupon |
| `fin.bond_ytm` | price, face, coupon %, periods | % per period; the inverse of `fin.bond_price` |
| `fin.bond_duration` | face, coupon %, market %, periods | Macaulay and modified duration in periods, and the price |
| `fin.bond_convexity` | the same | periods squared |

## Conventions

- **Dates** are `YYYY-MM-DD`, proleptic Gregorian, years 0001-9999. Anything else is `DATE`.
- **Day counts** follow the 2006 ISDA definitions, section 4.16: `30/360` (bond basis),
  `30E/360`, `ACT/360`, `ACT/365F`, `ACT/ACT` (days in leap years / 366 + other days / 365).
  `30/360 US` adds the February rule (the last day of February counts as the 30th), as
  spreadsheets do. An unknown name is `NAME`. An end before the start is `DOMAIN`.
- **Dated flows** are discounted by (1 + r)^(days / 365) from the first date of the list. The
  other dates may be in any order but not before it (`DOMAIN`).
- **`fin.xirr`** looks for a change of sign between -99.9 % and 1000 %; of several roots it
  returns the one nearest 10 %, the rule of `fin.irr`. No root is `NO_CONVERGE`. Two roots closer
  than 5 points (0.5 near zero) can be missed.
- **Bond rates are per period**, as in `fin.bond_price`: for a semi-annual bond give half the
  annual coupon and twice the years, and double the yield.

## Limits

A request holds 200,000 values, so a cash flow list has just under 100,000 entries. Bonds have
at most 1,000,000 periods (`LIMIT`). No business-day calendars, no odd first coupon, no
ACT/ACT ICMA.

## Discovery

30 held-out requests were written before the operations existed.

| Search | Top-1 | Top-5 |
|---|---|---|
| v2.15 word matcher (first measurement) | 30.0 % | 33.3 % |
| v2.16 search with search terms for the new operations (final) | 63.3 % | 93.3 % |

The set was measured five more times while the terms were written, because the first ones
pushed older operations down (v2.11 finance set, 90.9 to 77.3 % top-1). Its requests were not
read, but the final figure is no longer a pure held-out result. The figures between were 53.3
to 76.7 % top-1; the final wording was chosen by the older gates, not by this set.

One general rule came out of it: an operation named like another plus one word
(`annuity_due_pv`, `annuity_pv`) stands behind the plain one when nothing in the request points
to the special case. All 22 other gates hold.

## Speed

**Speed gate: not passed.** Two full runs against v2.15.0 (`bench/GATE_PROTOCOL_V215.md`), a
code change between them; both are reported.

| Run | Build | Median | Over +2 % |
|---|---|---|---|
| 1 | first v2.18.0 | -1.8 % | 1 of 45: `single.num_integrate_10k` +4.3 % |
| 2 | variables read by position (`src/formula.rs`) | -3.5 % | 1 of 50: `batch.scalar_10` +3.5 % |

The first was real and is fixed: solvers that evaluate an expression many times (`num.`, `ode.`,
`optimize.`, `series.`) take less than half the time, with the same bits.

For the second no cause was found in the code. Ten `math.add` take under 1 us of the 72 us
round trip, the number of runtime threads makes no difference, and the case won 13 of 25 paired
rounds; over six runs of three versions it read +1.2, +4.7, +2.7, -0.9, +0.1 and +3.5 %, and
between copies of one program +3.3 to -2.2 %. The rule was not relaxed for that: the version
stayed on its branch until v2.21, which contains it, passed the gate.
