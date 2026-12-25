# Yekaterina v2.21.0 - Release Notes

Theme **v2.21 Hardening**: no new operation (1,646), but every one of them holds up better.

- **No hidden NaN.** Some fifty operations answered `null` when a value left the double range on the
  way. They answer `NONFINITE` now.
- **Distributions at any size.** The F, t and chi-square distributions are right with 1e10 and more
  degrees of freedom, where they drifted, returned nonsense or gave up.
- **Faster.** Requests make a shorter way through the program; large factorials and binomials take
  milliseconds instead of a second.
- **Tested against damage.** Twelve million damaged requests while the theme was written, 164,000 in
  every CI run; broken, huge and deeply nested lines; dependencies checked weekly.

This version contains v2.16 (plain-English search), v2.17 (installation, Linux and macOS), v2.18
(finance 2), v2.19 (geodesy 2, colour 2) and v2.20 (thermodynamics 2); see their release notes.
