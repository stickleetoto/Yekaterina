# Yekaterina v2.23.0 - Release Notes

Themes **v2.22 Dates and durations** and **v2.23 Hashes and encodings**: 45 new operations, 1,691 in all.

**Dates and durations**

- Add days, months or an ISO 8601 duration to a date, differences in any unit, ages, weekdays, the
  third Thursday of a month, ISO weeks, days of the year, Easter.
- Working days between two dates or from a date on, with your holidays and your weekend.
- Unix time, Julian days, UTC offsets, durations such as `1 h 30 min`, `PT1H30M` and `1:30:00`.
- Dates are ISO 8601; `03/04/2024` is refused because it means two different days. Nothing depends on
  the clock or the time zone of the machine.

**Hashes and encodings**

- MD5, SHA-1, SHA-2, SHA-3, BLAKE2b, HMAC and FNV-1a of a text or of bytes given in hexadecimal.
- Base16, Base32, Base58, Base64, Base64url and percent encoding, both ways, with strict decoders.
- For checksums and identifiers. MD5 and SHA-1 are broken, none of them is fit to store a password, and
  a key that matters does not belong in a request (`docs/THEME_HASHES.md`).

Every new operation is checked against a reference written without seeing the code (3,155 values,
2,098 error cases, 22 laws).
