# Error codes

A failed operation answers `{"e":"CODE"}`. One code, no text: it costs a few tokens and says what
to change. Every operation is fuzzed against this table in CI (`scripts/fuzz_operations.py`): a
reply with a code that is not listed here, or with one of the last two, fails the build.

## The request

| Code | Meaning | What to do |
|---|---|---|
| `OP` | no operation of this name | `yk.find` |
| `ARG` | wrong number of arguments | `yk.spec` lists them |
| `TYPE` | an argument has the wrong JSON type | number, string, list or object as `yk.spec` says |
| `SHAPE` | a list or matrix has the wrong length or rows of different lengths | |
| `EMPTY` | a list that must hold something is empty | |
| `NAME` | an unknown keyword, or a name with characters that are not allowed | |
| `EXPR` | an expression cannot be read | |
| `VAR` | an expression uses a variable or function that is not given | |
| `REF` | `$n` or `$input` refers to nothing | |

## The values

| Code | Meaning | What to do |
|---|---|---|
| `DOMAIN` | a value outside the range in which the operation is defined | |
| `DIV0` | division by zero | |
| `NONFINITE` | the result is larger than a double can hold, or an input was | |
| `LIMIT` | the request is larger than the operation accepts, or an integer result overflows | split it |
| `OUT_LIMIT` | the reply would be too long | ask for less |
| `SINGULAR` | a matrix has no inverse, or a system no single solution | |
| `DEGENERATE` | points or data that do not determine an answer (all equal, on one line) | |
| `NO_CONVERGE` | an iteration did not settle | another start or bracket |
| `BRACKET` | the function has the same sign at both ends | widen the bracket |
| `DERIV` | a derivative is zero or missing where Newton's method needs it | another start |
| `IP` | not an IPv4 address | |
| `CIDR` | not an IPv4 network | |
| `MASK` | not a contiguous network mask | |
| `COLOR` | not a colour | |
| `UNIT` | unknown temperature or numeral symbol | |
| `DATE` | not a calendar date | |
| `ENC` | text that does not follow the encoding it is given as (hexadecimal, Base64, ...), or bytes that are not UTF-8 | ask for `hex` output, or check the text |
| `FRAME` | frames of reference that do not fit together, or not a rotation | |

## Stored operations (`udo.*`)

| Code | Meaning | What to do |
|---|---|---|
| `DUP` | the name exists already | |
| `CYCLE` | an operation would call itself | |
| `CONTROL` | an operation that changes stored state is not allowed here | |
| `IN_USE` | another stored operation needs it | |
| `PACK` | a pack is malformed | |
| `VERSION` | a pack or snapshot of another version | |
| `IO` | the store could not be read or written | check `YEKATERINA_HOME` |

## Defects

| Code | Meaning | What to do |
|---|---|---|
| `NYI` | declared, not implemented | please report it |
| `INTERNAL` | the operation failed in a way it should not; the server keeps running | please report it |
