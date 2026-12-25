# Theme v2.23: Hashes and encodings

Twenty-two operations of the families `hash` and `enc` in `src/hash_v2.rs`. The plan had them as
v3.2; like the dates they do not depend on the v3.0 engine and moved forward on 2026-12-26.

| Operation | Arguments | Result |
|---|---|---|
| `hash.md5`, `hash.sha1`, `hash.sha256`, `hash.sha384`, `hash.sha512` | data, form | digest (RFC 1321, FIPS 180-4) |
| `hash.sha3_256`, `hash.sha3_512` | data, form | digest (FIPS 202) |
| `hash.blake2b` | data, size in bytes (1 to 64, default 64), form | digest (RFC 7693), without key |
| `hash.hmac` | key, data, algorithm (default `sha256`), form | HMAC (RFC 2104) |
| `hash.fnv1a` | data, bits (32 or 64, default 64), form | FNV-1a |
| `enc.base16_encode`, `enc.base32_encode`, `enc.base64_encode`, `enc.base64url_encode` | data, form | RFC 4648; `base64url` without padding |
| `enc.base58_encode` | data, form | Bitcoin alphabet, at most 4096 bytes |
| `enc.percent_encode` | data, form | RFC 3986; a blank is `%20` |
| `enc.*_decode` | text, form | the bytes |

## Conventions

- `form` says what the data string holds: `text` (default), its UTF-8 bytes, or `hex`, bytes written
  as hexadecimal digits. For a decoder it says how the bytes come back. Digests are lower-case
  hexadecimal.
- Decoders are strict. Blanks, wrong or partial padding, unused bits that are not zero, and bytes
  that are not UTF-8 with the form `text` are the error `ENC` (new, `docs/ERROR_CODES.md`).
- `+` stays `+` in `enc.percent_decode`: only HTML forms use it for a blank.
- Nothing reads a file, and nothing is random.

## What they are not for

- MD5 and SHA-1 are broken: anyone can make two texts with the same digest. They are here to compare
  with checksums that already exist.
- No digest here is fit to store a password; that needs a slow function such as Argon2.
- The code takes no care to hide a key from someone who measures its timing, and a key sent to
  `hash.hmac` passes through the model and its log. Do not use a key that matters.

## Verification

- `verify/themes/hashes.py`: 1,552 values, 1,084 errors and 6 round-trip laws, written from the
  contract by an author who did not see the implementation, with the published vectors of the
  standards, Python's `hashlib`, `hmac` and `base64`, and strict decoders of its own. All matched on
  the first run.
- 31,500 results on random data of 0 to 400 bytes against `hashlib`, `hmac` and `base64`: no difference.
- No new dependency: the digests are written here and held to the published vectors by unit tests.

## Discovery

| Set | Requests | Top-1 | Top-5 |
|---|---:|---:|---:|
| held out, written and sealed before the operations existed, measured once | 44 | 81.8 % | 95.5 % |
| tuning | 60 | 95.0 % | 100 % |

Names whose digits tell them apart (`sha-256`, `base 64`, `SHA-3 with 256 bits`) are read as one word.
Six tuning requests were too close to held-out ones; they were removed before the tuning set was used.
