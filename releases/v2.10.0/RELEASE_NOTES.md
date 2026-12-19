# Yekaterina v2.10.0 — Release Notes

Theme **v2.10 Data, networks, colour and time**. Every operation of the five
families is checked against an independent reference, 36 defects are fixed,
and the engine gains checksums, IPv6-aware CIDR tools and modern colour
science.

## Highlights

- **Verified.** All 114 visible `data`, `net`, `bit`, `color` and `time`
  operations are value-checked against Python's `ipaddress`, `zlib`,
  `fractions` and mpmath.
- **36 fixes**, among them: `net.fragment_count` no longer wraps to 0 for
  payloads near 2^64, `net.cidr_normalize` and `net.supernet` accept IPv6,
  CMYK of dark colours and HSV / HSL of near-gray colours are accurate, and
  data rate and percentage operations refuse what their `net` twins refuse.
- **New:** `data.crc` (13 catalogue algorithms, each checked on "123456789"),
  `data.internet_checksum` (RFC 1071), `data.luhn_valid`,
  `data.luhn_digit`, `net.cidr_split`, `net.cidr_merge` (IPv4 and IPv6),
  `color.rgb_to_lab`, `color.lab_to_rgb`, `color.rgb_to_oklab`,
  `color.delta_e_2000`.
- 1,583 -> **1,593** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
data.crc("123456789", "crc32")          -> {"value": 3421780262, "hex": "cbf43926"}
net.cidr_merge(["10.0.0.0/25", "10.0.0.128/25", "10.0.0.5/32"])  -> ["10.0.0.0/24"]
color.rgb_to_lab([255, 0, 0])           -> [53.233, 80.105, 67.223]
color.delta_e_2000([50, 2.6772, -79.7751], [50, 0, -82.7485])  -> 2.0425
```

## Verification

All CI gates on the release commit, including the new reference files,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_DATA.md` in the source repository.

## License

Apache License 2.0.
