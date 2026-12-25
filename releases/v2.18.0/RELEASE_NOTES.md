# Yekaterina v2.18.0 - Release Notes

> Not published on its own; released as part of v2.21.0.

Theme **v2.18 Finance 2**: ten new operations, 1,623 in all.

- **Cash flows on real dates:** `fin.xnpv` and `fin.xirr`, as spreadsheets define them.
- **Day counts:** `fin.day_count` and `fin.year_fraction` under 30/360 (bond basis and US), 30E/360,
  ACT/360, ACT/365F and ACT/ACT (ISDA).
- **Payments in advance:** `fin.annuity_due_pv`, `fin.annuity_due_fv`.
- **Bonds:** `fin.bond_ytm`, `fin.bond_duration`, `fin.bond_convexity`, `fin.accrued_interest`.

Rates are percent; bond rates are per period, as in `fin.bond_price`. Dates are `YYYY-MM-DD`.

**Faster solvers:** integration, ODE, minimisation and series over an expression take less than half
the time, with bit-identical results.

Every new operation is checked against an independent reference (680 values, 185 error cases,
8 laws). This version contains v2.16 (plain-English search) and v2.17 (installation, Linux and
macOS); see their release notes.
