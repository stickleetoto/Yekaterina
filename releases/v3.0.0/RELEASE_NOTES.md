# Yekaterina v3.0.0 - Release Notes

Theme **v3.0 One engine**. The program was built in layers: each version since v1.2 laid its own
operation list and its own dispatcher over the one before. v3.0 replaces them with one table and one
engine.

**For you**

- The same 1,691 operations, names and answers. Nothing to change in a client.
- `yk.find` answers in about a quarter less time. Solvers that evaluate a formula many times
  (`optimize.*`, `num.*`) are up to 20 % faster.
- Three corrections:
  - `expr.eval` answers `TYPE` when the expression is not a string (it said `ARG`, a missing argument).
  - `MAE`, `Rmse` and other spellings of the short names `mae`, `mse`, `rmse`, `sse` and `residuals`
    give the error between two lists, like the lower-case names. They gave the statistic of a fitted line.
  - `yk.find` gives the same order after every start when operations match equally well.

**How it was checked**

- 227,385 requests and 72,756 deliberately malformed ones were sent to this version and to the
  published v2.23.0. Every reply is identical, byte for byte, except four that show the first correction.
- The old engines remain in the source, unchanged, and the tests compare every name, operation and
  search with them.
