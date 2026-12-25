# Theme v2.22: Dates and durations

Twenty-three operations of the family `date` in `src/date_v2.rs`. The plan had them as v3.1; they
do not depend on the v3.0 engine and moved forward on 2026-12-26.

| Operation | Arguments | Result |
|---|---|---|
| `date.parse` | date | year, month, day, weekday, ISO week, day of the year, quarter, time and offset |
| `date.format` | date, pattern | text; `%Y %m %d %H %M %S %B %A %V ...`, `%-d` without zeros |
| `date.add` | start, amount, unit (default `day`) or an ISO 8601 duration | date or timestamp |
| `date.diff` | start, end, unit (default `day`) | elapsed time; for `month` and `year` complete ones |
| `date.age` | birth, on | years, months, days, total days |
| `date.weekday`, `date.day_of_year`, `date.iso_week`, `date.month_end` | date | |
| `date.next_weekday` | date, weekday, count (default 1, negative before) | date |
| `date.nth_weekday` | year, month, weekday, n (-1 the last) | date |
| `date.from_iso_week`, `date.from_day_of_year` | year, week, weekday; year, day | date |
| `date.business_days` | start, end, holidays, weekend (default Saturday, Sunday) | days, both ends included |
| `date.add_business_days` | start, count, holidays, weekend | date |
| `date.easter` | year from 1583, `western` or `orthodox` | date |
| `date.julian_day`, `date.from_julian_day` | date; Julian day | |
| `date.to_unix`, `date.from_unix` | date; seconds, offset (default `Z`) | |
| `date.to_offset` | timestamp with an offset, offset | the same instant |
| `date.duration_parse` | `PT1H30M`, `1:30:00`, `1 h 30 min` | seconds |
| `date.duration_format` | seconds, `text`, `iso` or `clock` | text |

## Conventions

- Proleptic Gregorian calendar, 0001-01-01 to 9999-12-31. A result outside is `DOMAIN`, text that
  is not a date is `DATE`.
- A date is ISO 8601: `2024-02-29`, `20240229`, `2024-W09-4`, `2024-060`, then a time to the
  nanosecond and an offset if wanted. `03/04/2024` is refused: it means two different days.
- Nothing depends on the machine: there is no "today", no time-zone name and no leap second.
  Zone rules change several times a year; an offset does not.
- A month added to 31 January ends on the last day of February. Complete months are the largest
  number that can be added to the start without passing the end.
- `1:30` is refused as a duration (minutes or hours?), `1:30:00` is not.
- Arithmetic is on integers of nanoseconds; a fraction is rounded once, at the end.
- `time.is_leap_year` and `time.days_in_month` are older; the planned duplicates were dropped.

## Verification

`verify/themes/dates.py`: 1,603 values, 1,014 errors and 16 laws, written from a contract by an
author who did not read the implementation, on `datetime`, `calendar` and exact fractions. It found
one mistake before release: quotients of very small durations were off in the tenth digit. A
separate comparison with numpy and dateutil (9,578 random ages, month sums and working days) agrees,
and 138,000 damaged requests gave no unexpected answer. A unit test walks every day of the calendar.

## Discovery

Numbers in a request were ignored, so the date in it said nothing. The form of a value now counts as
a word: a date, a weekday, an offset, a clock time, an epoch number. Two dates, or `between ...
dates`, make a request one about the time between them.

| Set | Requests | top-1 | top-5 |
|---|---|---|---|
| first held-out set, before the hints, measured once | 46 | 54.3 % | 78.3 % |
| tuning set, before and after | 92 | 52.2 -> 82.6 % | 79.3 -> 98.9 % |
| second held-out set, after, measured once | 46 | 76.1 % | 100 % |

The sets have different writers. One request of the tuning set, `week number of a date`, was also in
the second held-out set; it was not found first there, and it was removed from the tuning set.
Regressions in the finance set of v2.18 were studied to fix them (3 of its sentences were read), so
that set is a regression gate, no longer a held-out one.

## Speed

**Speed gate: not passed.** Three full runs against v2.21.0 on 2026-12-26
(`bench/GATE_PROTOCOL_V215.md`), with a code change before each:

| Run | Change before it | Median, 56 cases | Decidable | Over +2 % |
|---|---|---|---|---|
| 1 | the theme | -0.3 % | 55 | `heavy.integrate1000_x64` +2.1, `pipeline.chain_100` +2.1 |
| 2 | fast hash of operation names; a reply is one write | -0.8 % | 53 | `stateful.udo_formula_define` +2.1 |
| 3 | one directory scan less per stored operation | -0.8 % | 53 | `heavy.fft512_x32` +3.0, `protocol.find` +2.8, `iopath.cumsum_10000` +2.0 |

CPU before A/A and A/B: 2.2 and 6.3 %, 8.6 and 8.7 %, 2.0 and 8.1 %. No case is over the limit in
two runs. An operation name is looked up six to eight times per batch item; with the new hash
(`NameHasher` in `src/registry_v15.rs`) a batch of 100 takes 3 to 5 % less time.
