# Theme v2.11: units, percentages and finance

> 2026-12-20. Families `unit`, `pct`, `fin`. Reference file:
> `verify/themes/units_finance.py` (803 values, 865 errors, 6 properties);
> fixes checked by `verify/themes/finance_fixes.py`. Fixes are in place in
> `src/practical.rs` (not a frozen file; the integrity record is regenerated).

## Coverage

All 62 visible `unit`, `pct` and `fin` operations are value-checked: unit
factors as exact fractions from NIST SP 811 and the SI brochure, percentages
with `fractions.Fraction`, time value of money with mpmath at 50 digits.

## Conventions (recorded by the reference file)

- **Unit names:** an exact name first; otherwise a case-insensitive match
  only when exactly one unit matches. `mW` / `MW`, `mg` / `Mg`, `kb` / `KB`,
  `b` / `B` are distinct (bit / byte); an ambiguous spelling such as `mw` is
  UNIT. `KB` and `kB` are 1000 bytes; `KiB` is 1024.
- **Factors:** exact definitions (international inch and pound, US gallon);
  the calorie is thermochemical (4.184 J); hp is mechanical (550 ft lbf/s);
  psi is the exact pound-force per square inch.
- **Temperature:** C, F and K through Celsius; anything below absolute zero is
  DOMAIN in every direction.
- **Percent:** `pct.change` divides by the old value (not its magnitude);
  `pct.apply` compounds changes in order.
- **Finance:** rates are percent per period, except `loan_*` / `amort_*`,
  which take an annual percent with monthly payments. Results are positive
  amounts (no spreadsheet sign convention); annuities are ordinary (payment at
  period end). `fin.npv` does not discount the first flow (numpy-financial;
  Excel's NPV is this / (1 + r)). `fin.irr` scans a fixed grid of rates for
  sign changes, takes the bracket nearest 10 % (Excel's default guess) and
  bisects it; all-zero flows are DOMAIN, no sign change is NO_CONVERGE.

## Defects found and fixed (63)

- **Units (19):** case folding turned milli into mega and bits into bytes;
  psi truncated by 398 ulps; conversions overflowing x * factor; temperatures
  below absolute zero accepted unless kelvin was involved.
- **Percentages (6):** overflow in of / change / difference / ROI / margin /
  straight-line depreciation.
- **Finance (38):** (1+r)^n - 1 cancelling for small n r and (1+r)^n
  overflowing for long terms in effective / nominal / real rates, CAGR,
  compound, future value, loan payment, balance, total interest,
  amortization, annuities and bond price (now expm1 / log1p forms; total
  interest at an annual 1e-6 % was 55 % wrong); IRR failing on 78+ flows
  (a 30-year monthly mortgage) and on two roots; NPV NaN for far zero flows;
  sibling guards aligned (1 + r > 0, integral months as floats, base > 0).

## Discovery

22 held-out requests (`full_audit/discovery_v2_11_finance_holdout.json`),
written before measuring: top-1 59.1 %, top-5 59.1 %; gated. Unit-conversion
sentences mostly find nothing: the weakest theme so far, to be improved with
a separate tuning set.
