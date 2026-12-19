# Theme reference files

One Python module per theme of `docs/ROADMAP.md` (`math.py`, `stats.py`, ...),
run by `scripts/verify_themes.py` and counted by `scripts/value_coverage.py`.

Rules for every file:

- Expected values come from the definition: Python `math`, `fractions`,
  `decimal`, `statistics`, or a different algorithm than the engine's. Never
  copy a value from the engine's output.
- Cover typical inputs and edges: zero, negative, very large, very small,
  the boundary of the domain.
- `ERRORS` pins the error contract (`ARG`, `TYPE`, `NONFINITE`, `DOMAIN`,
  `LIMIT`, ...); `PROPERTIES` checks laws over many inputs with a fixed seed.
- When the engine disagrees with the reference, decide which is right before
  changing either; record the decision in the theme document.
