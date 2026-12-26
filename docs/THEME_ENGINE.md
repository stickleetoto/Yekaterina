# Theme v3.0: one engine

> No new operation and no new answer. One table says what every operation is and
> which code runs it; one lookup and at most two calls lie between a request and
> its answer.

## What it replaces

Until v2.23 an operation was described in up to seven places and found through
five layers:

| What | Where, until v2.23 |
|---|---|
| name, aliases, arguments, return type, summary | `registry.rs` (v1.2), `registry_v13.rs`, `registry_v14.rs`, two tables in `registry_v15.rs` |
| better argument names, better summaries | overlay tables in `registry_v15.rs` |
| hidden duplicate of another operation | `V15_HIDDEN` |
| capability and cost code | four functions matching the opcode's text |
| arguments that cannot be negative | `guards_v15.rs` |
| which code runs | `engine_v15` -> `engine_v14` -> `engine_v13` -> `engine` -> a module list per family |

One call of `math.add` looked its name up five times and asked five modules
whether the name was theirs before the sixth added the numbers.

## The table

`src/operations.rs` has one row per operation, in registration order:

```rust
op("eng.power_vr", &["power_vr"], &["voltage_v", "resistance_ohm"], "number", "d", "1", engineering, "...")
    .fixed(&[fixes_physics_v2]).nonneg(&[1]).was("eng power vr"),
```

| Column | Meaning |
|---|---|
| names, `args`, return type, summary | what `yk.find` and `yk.spec` report |
| capability, cost | the codes of `yk.spec`; the scheduler reads the cost too |
| module | the code that computes the operation |
| `.fixed(..)` | modules asked first: corrections of a v1 operation. One may pass (`None`), for example the check for `_` in the digits of `int.*` |
| `.nonneg(..)` | positions of arguments that give `DOMAIN` when negative |
| `.hidden(..)` | the operation that replaces this one in `yk.find`, and the arguments to add |
| `.was(..)` | the v1.2 summary, still matched by the whole-query search |

`src/registry.rs` looks names up in it, `src/engine.rs` runs a row.

## Which module owns which operation

Not written by hand. A test build asked every module about every operation with
71 argument lists, and a script looked for every opcode, prefix and alias rule in
the source of every module. The two agree: apart from corrections, no operation
has two live owners. The code for four ISO 286 operations in `cad_std_v15.rs` was
already unreachable, behind `cad_std_v2.rs`.

## The old layers

`src/legacy/` holds the registry and engine files of v1.2, v1.3 and v1.4, byte for
byte (their hashes stay pinned). They are compiled for tests only, which compare

- every name, alias, upper-case and padded spelling: the same operation;
- every operation with a set of argument lists: the same answer as the layered chain;
- the whole-query search: the same operations in the same order.

## What stays as it was

- The correction modules stay separate files. Moving their text into the v1
  modules would change audited numerical code for no reader and no request;
  the table already says which one runs. They reach the code they correct through
  `engine::uncorrected`.
- `safety::control_op` stays the one place that says what the server handles itself.
- Three tools, 412 tokens, `initialize` 1.0.0.

## Changes of behaviour

Everything else is byte-identical to v2.23.0. These are defects, fixed in their
own commits after the identity run:

1. `expr.eval` with an `e` that is not a string gives `TYPE`; it gave `ARG`.
2. `MAE`, ` mae ` and other spellings of the five shared aliases mean what `mae`
   means (`stat.mae`, the error between two lists). They still meant the
   statistic of a fitted line, `reg.mae`, which v2.3 corrected for the exact
   spelling only.
3. `yk.find` gives the same order in every process. Operations with equal scores
   are listed in table order, but the scores were summed in the order of a hash
   map, which differs per process, and the last bit of a sum then chose between
   them: of 51,104 requests, 254 were answered in more than one order over 24
   runs of v2.23.0. Terms are now summed in a fixed order.

## Speed

Formal paired measurements against the published v2.23.0 (`bench/GATE_PROTOCOL_V215.md`),
2026-12-26:

1. Failed: median -0.5 %, 4 of 56 cases slower than 2 % (`optimize_argmin_100k` +4.2 %,
   `optimize_gd2d_x32` +5.0 %, `fft512_x16` +2.4 %, `cumsum_10000` +2.5 %). The first two
   were slower in 24 and 25 of 25 rounds although neither the solvers nor the formula
   evaluator had changed: the compiler had laid the evaluator out differently. The other
   two were not decided (15 of 25 rounds).
2. The evaluator now does an operation with a literal or a variable on its right in one
   step instead of two (`Step::AddLit` and others in `src/formula.rs`); the arithmetic,
   its order and its checks are the same, held bit for bit to `eval` by a test. Passed:
   median -1.4 %, 46 of 56 cases decidable, none slower than 2 %; `yk.find` -28 %.

## Gates

| Gate | Requirement |
|---|---|
| `scripts/identity_ab.py` against the published v2.23.0 | every reply byte-identical, before the two fixes; after them only their cases differ |
| hostile input corpus | the same |
| `yk.find` over every request set | the same answers in the same order |
| `scripts/local_ci.py` | all steps |
| paired speed measurement against v2.23.0 | no decidable case more than 2 % slower |
