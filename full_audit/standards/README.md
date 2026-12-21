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

Further check: the standard's own symmetry (hole EI = -es of the same shaft letter
for A..H, hole ES = -ei for P..ZC above IT7) holds on all 654 cells where both print
a number. Uncertain readings were the same in both transcriptions (scan specks at
IT3 250-315 mm, A 140-160 mm, X 250-280 mm, Y 160-180 mm) and are listed in each file.
