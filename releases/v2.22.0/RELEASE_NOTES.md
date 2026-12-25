# Yekaterina v2.22.0 - Release Notes

Theme **v2.22 Dates and durations**: 23 new operations, 1,669 in all.

- **Calendar:** add days, months or an ISO 8601 duration to a date, differences in any unit, ages,
  weekdays, the third Thursday of a month, ISO weeks, days of the year, Easter.
- **Work:** working days between two dates or from a date on, with your holidays and your weekend.
- **Time:** Unix time, Julian days, UTC offsets, durations such as `1 h 30 min`, `PT1H30M` and
  `1:30:00` read and written.
- **Search:** a date, an offset or a clock time in a request now helps `yk.find`.

Nothing depends on the clock or the time zone of the machine: the same request always has the same
answer. Dates are ISO 8601; `03/04/2024` is refused because it means two different days. Every
operation is checked against an independent reference (1,603 values, 1,014 error cases, 16 laws).
