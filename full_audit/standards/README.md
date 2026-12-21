# Standard tables for theme v2.13

Transcriptions of legally public official copies of standards (Public.Resource.Org,
law.resource.org/pub/in/bis/), read from the page images. Two transcribers (A and B)
worked independently of each other and of the implementation; the files here are
B's, after comparison with A's. `scripts/gen_cad_tables_v2.py` turns them into
`src/cad_tables_v2.rs`.

| File | Standard | Agreement A vs B |
|---|---|---|
| iso286_it.json | IS 919 (Part 1):1993 = ISO 286-1:1988, table 1 and annex A table 5 (IT01, IT0 up to 500 mm) | 420 numeric cells, 0 differences |
| iso286_shaft_fd.json | same, table 2 (shaft fundamental deviations, 41 size steps to 3,150 mm) | 1,271 cells, 0 differences |
| iso286_hole_fd.json | same, table 3 (hole fundamental deviations; "-n+Δ" kept as printed) | 1,560 cells, 0 differences |
| iso286_delta.json | same, table 3 Δ columns IT3..IT8 (none printed above 500 mm) | included above |

| thread_fd.json | IS 14962 (Part 1):2001 = ISO 965-1:1998, table 1 (fundamental deviations e, f, g, h, G, H) | 150 cells, 0 differences |
| thread_td1.json, thread_td.json | same, tables 3 (TD1) and 4 (Td) | 200 cells, 0 differences |
| thread_td2.json | same, tables 5 (TD2) and 6 (Td2) | 658 cells, 0 differences |
| thread_pitches.json | IS 4218 (Part 2):2001 = ISO 261:1998, table 2 (106 nominal diameters) | 318 cells, 0 differences |
| keys_parallel.json | IS 2048:1983 with amendments 1 and 2 (no ISO equivalence claimed), tables 1 and 3 | 364 cells, 0 differences |
| bearing_iso492.json | IS 5692:1988 (aligned with ISO 492:1986), normal class, tables 1 and 2 | 37 steps, 0 differences |
| ampacity_is3961_5.json | IS 3961 (Part V):1968, copper PVC cables: tables 1-4 (1-400 mm2), table 5 (flexible cords) and the table 8 rating factors. The foreword says the ratings come from the 1966 IEE Wiring Regulations (14th edition) | 180 rating cells, 6 cords and all table 8 factors, 0 differences |
| gear_modules.json, gear_basic_rack.json | IS 2535 (Part 2):2004 = ISO 54:1996; IS 2535 (Part 1):2004 = ISO 53:1998 | 36 modules and 5 profiles, 0 differences |

The thread table 1 header letter of the fourth external column is not printed in this
copy; both transcribers read it as f from the column order, and its values follow
es = -(30 + 11P) within the standard's rounding, as e and g follow theirs.

Further check: the standard's own symmetry (hole EI = -es of the same shaft letter
for A..H, hole ES = -ei for P..ZC above IT7) holds on all 654 cells where both print
a number. Uncertain readings were the same in both transcriptions (scan specks at
IT3 250-315 mm, A 140-160 mm, X 250-280 mm, Y 160-180 mm) and are listed in each file.
