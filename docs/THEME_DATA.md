# Theme v2.10: data, networks, colour and time

> 2026-12-20. Families `data`, `net`, `bit`, `color`, `time`. Reference files:
> `verify/themes/data_network.py`, `verify/themes/color_time.py`,
> `verify/themes/data_v210.py` (the new operations, written without reading
> their code), `verify/themes/data_fixes.py`. Fixes: `src/fixes_data_v2.rs`.
> Added operations: `src/data_v2.rs`.

## Coverage

All 65 visible `data`, `net` and `bit` operations and all 49 visible `color`
and `time` operations are value-checked. References come from Python's
`ipaddress`, `zlib`, `fractions` and mpmath, never from the engine.

## Conventions (recorded by the reference files)

- **Sizes and rates:** sizes in bytes, rates in bits per second. The SI / IEC
  split is in `unit.data`: "KB" = 1000, "KiB" = 1024 (the SI symbol is
  properly "kB").
- **Addresses:** the IPv4 helpers parse with `std::net::Ipv4Addr` (no leading
  zeros, no whitespace). `net.cidr_normalize`, `net.supernet` (since v2.10),
  `net.cidr_split` and `net.cidr_merge` also take IPv6. Host bits of a CIDR
  argument are ignored. /31 and /32 follow RFC 3021.
- **Argument order hazard:** `data.overhead_percent` takes (payload, total),
  `net.overhead_percent` takes (total, payload).
- **Bits:** unsigned 64-bit, bit 0 least significant, logical shifts; shifts
  of 64 or more are DOMAIN.
- **Colour:** RGB channels 0-255; hue in degrees; S, V, L, CMYK in 0-1; sRGB
  transfer per IEC 61966-2-1; WCAG 2.2 luminance and contrast; YCbCr full-range
  JFIF; YIQ uses the two published 3-decimal NTSC matrices, which are not
  mutually inverse (a round trip moves a colour by up to about 0.5 level; kept
  as the convention). Lab (v2.10) uses the IEC 4-decimal sRGB matrix and its
  own D65 white, so white is exactly L = 100.
- **Time:** proleptic Gregorian calendar with astronomical years for any i64
  year; years and months are JSON integers.

## Defects found and fixed (36)

- **data:** negative sizes and payloads above the total accepted where the
  `net` twins refuse them; `entropy_uniform` below N = 1; bytes * 8 overflow.
- **net:** rate products overflowing before the division; `fragment_count`
  wrapping around u64 near 2^64 (0 fragments); IPv6 refused by
  `cidr_normalize` and `supernet`; a '+' accepted in CIDR prefixes.
- **color:** CMYK of dark colours (cancellation after rounding k; anything
  darker than 1 - 1e-15 was pure black), near-gray HSV / HSL hue and
  saturation, `linear_to_srgb` above 1, invalid channels in `unpremultiply`
  and `alpha_over`, "##" in hex.
- **time:** negative months reported as TYPE, `midpoint` and `duty_time`
  overflow, `duty_time` with a negative period.

## Added operations (10)

`data.crc` (13 catalogue CRCs, each tested on its "123456789" check value),
`data.internet_checksum` (RFC 1071), `data.luhn_valid`, `data.luhn_digit`,
`net.cidr_split`, `net.cidr_merge` (IPv4 and IPv6), `color.rgb_to_lab`,
`color.lab_to_rgb`, `color.rgb_to_oklab`, `color.delta_e_2000`.

*Not yet:* ISO week dates, Julian day numbers and time zones (no such
operations exist in `time`), MGRS, LCh.

## Discovery

22 held-out requests (`full_audit/discovery_v210_data_holdout.json`), written
before measuring: top-1 77.3 %, top-5 81.8 %; gated.
