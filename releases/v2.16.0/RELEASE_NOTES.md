# Yekaterina v2.16.0 - Release Notes

> Not published on its own; released as part of v2.21.0.

Theme **v2.16 Discovery**. No new operations; the three MCP tools and their schema are
unchanged.

## Ask in plain English

`yk.find` used to match a request against names and textbook summaries, so everyday wording
found little. It now knows how people ask for each operation:

| Request | First result |
|---|---|
| monthly payment on a 200,000 loan at 6% for 30 years | `fin.loan_payment` |
| volume of a cylinder with radius 3 and height 10 | `geo.cylinder_volume` |
| 25 yards in metres | `unit.length` |
| what is sqrt(16) + 2^5 | `expr.eval` |

On 150 fresh requests, written before the change and measured once, the right operation
comes first for **74.7 %** and is among the first five for **92.0 %** (v2.14.0: 4.0 % and
5.3 %). Every older test set kept its level or improved. Units (68 % first) and user-defined
operations (64 %) remain the weakest. English only for now.

Answers are also shorter: operations that score far below the best one are left out.

## Correct products at extreme magnitudes

39 operations that multiply or divide three or more numbers (`thermo.heat`,
`fluid.reynolds`, `geo.box_volume`, ...) could answer NONFINITE or 0 when an intermediate
product left the range of a double although the result did not. They now return the result.
Ordinary magnitudes were never affected and are unchanged.

## Upgrade notes

- The first `yk.find` of a session takes about 30 ms (8 ms before) while the index is built;
  later searches are slightly faster than before.
- `yk.find` may return fewer operations than the limit asked for.
- The Windows executable is 0.6 MB larger.
