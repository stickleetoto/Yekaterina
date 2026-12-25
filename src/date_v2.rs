//! Theme v2.22 Dates and durations (`docs/THEME_DATES.md`).
//!
//! Proleptic Gregorian calendar, years 1 to 9999, UTC offsets without zone
//! names. An instant is a day number, nanoseconds of the day and, if written,
//! an offset; all arithmetic is on integers. Nothing reads a clock.

use serde_json::{json, Map, Value};
use std::collections::HashSet;

type R<T> = Result<T, &'static str>;

const SECOND: i128 = 1_000_000_000;
const DAY: i128 = 86_400 * SECOND;
/// Day number (0001-01-01 is 1) of 9999-12-31 and of 1970-01-01.
const LAST: i64 = 3_652_059;
const EPOCH: i64 = 719_163;
const MAX_HOLIDAYS: usize = 10_000;

const DAYS: [&str; 7] = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MONTHS: [&str; 12] = [
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
    "December",
];

pub fn execute(op: &str, args: &[Value]) -> Option<R<Value>> {
    Some(match op {
        "date.parse" => parse(args),
        "date.format" => format_op(args),
        "date.add" => add(args),
        "date.diff" => diff(args),
        "date.age" => age(args),
        "date.weekday" => one(args).map(|t| json!(DAYS[weekday(t.day) as usize - 1])),
        "date.next_weekday" => next_weekday(args),
        "date.nth_weekday" => nth_weekday(args),
        "date.iso_week" => one(args).map(|t| {
            let (year, week) = iso_week(t.day);
            json!({"year": year, "week": week, "weekday": weekday(t.day)})
        }),
        "date.from_iso_week" => from_iso_week(args),
        "date.day_of_year" => one(args).map(|t| json!(day_of_year(t.day))),
        "date.from_day_of_year" => from_day_of_year(args),
        "date.month_end" => one(args).and_then(|t| {
            let (y, m, _) = civil(t.day);
            print_day(number(y, m, month_days(y, m)))
        }),
        "date.business_days" => business_days(args),
        "date.add_business_days" => add_business_days(args),
        "date.easter" => easter(args),
        "date.julian_day" => julian_day(args),
        "date.from_julian_day" => from_julian_day(args),
        "date.to_unix" => to_unix(args),
        "date.from_unix" => from_unix(args),
        "date.to_offset" => to_offset(args),
        "date.duration_parse" => duration_parse(args),
        "date.duration_format" => duration_format(args),
        _ => return None,
    })
}

// ---------------------------------------------------------------------------
// Arguments
// ---------------------------------------------------------------------------

fn count(args: &[Value], least: usize, most: usize) -> R<()> {
    if (least..=most).contains(&args.len()) { Ok(()) } else { Err("ARG") }
}

fn text(v: &Value) -> R<&str> {
    v.as_str().ok_or("TYPE")
}

fn number_arg(v: &Value) -> R<f64> {
    v.as_f64().ok_or("TYPE")
}

/// A whole number; one beyond 2^53 is out of range for everything here.
fn whole(v: &Value) -> R<i64> {
    let x = number_arg(v)?;
    if x.fract() != 0.0 {
        return Err("TYPE");
    }
    if x.abs() > 9e15 { Err("DOMAIN") } else { Ok(x as i64) }
}

fn weekday_arg(v: &Value) -> R<i64> {
    if let Some(name) = v.as_str() {
        let same = |full: &str| name.eq_ignore_ascii_case(full) || name.eq_ignore_ascii_case(&full[..3]);
        return DAYS.iter().position(|d| same(d)).map(|i| i as i64 + 1).ok_or("NAME");
    }
    let n = whole(v)?;
    if (1..=7).contains(&n) { Ok(n) } else { Err("DOMAIN") }
}

fn year_arg(v: &Value) -> R<i64> {
    let y = whole(v)?;
    if (1..=9999).contains(&y) { Ok(y) } else { Err("DOMAIN") }
}

fn one(args: &[Value]) -> R<Instant> {
    count(args, 1, 1)?;
    Instant::read(&args[0])
}

// ---------------------------------------------------------------------------
// Calendar
// ---------------------------------------------------------------------------

fn leap(y: i64) -> bool {
    y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)
}

fn month_days(y: i64, m: i64) -> i64 {
    match m {
        2 => 28 + i64::from(leap(y)),
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

/// Days before month `m` of year `y`.
fn before_month(y: i64, m: i64) -> i64 {
    const BEFORE: [i64; 12] = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
    BEFORE[m as usize - 1] + i64::from(m > 2 && leap(y))
}

fn before_year(y: i64) -> i64 {
    let p = y - 1;
    365 * p + p / 4 - p / 100 + p / 400
}

/// Day number: 0001-01-01 is 1.
fn number(y: i64, m: i64, d: i64) -> i64 {
    before_year(y) + before_month(y, m) + d
}

fn year_of(day: i64) -> i64 {
    // never too large, at most one too small
    let y = (day - 1) * 400 / 146_097 + 1;
    if before_year(y + 1) < day { y + 1 } else if before_year(y) >= day { y - 1 } else { y }
}

fn civil(day: i64) -> (i64, i64, i64) {
    let y = year_of(day);
    let n = day - before_year(y);
    let m = (1..=12).rev().find(|&m| before_month(y, m) < n).unwrap_or(1);
    (y, m, n - before_month(y, m))
}

fn day_of_year(day: i64) -> i64 {
    day - before_year(year_of(day))
}

/// 1 (Monday) to 7; 0001-01-01 was a Monday.
fn weekday(day: i64) -> i64 {
    (day - 1).rem_euclid(7) + 1
}

/// The year and week that hold the Thursday of the same week. The last days
/// of 9999 stay in week 52 of 9999, a Friday; the first of year 1 is a Monday.
fn iso_week(day: i64) -> (i64, i64) {
    let thursday = day - weekday(day) + 4;
    let y = year_of(thursday);
    (y, (thursday - before_year(y) - 1) / 7 + 1)
}

/// Day number of a weekday in an ISO week; `None` if the year lacks the week.
fn iso_day(y: i64, week: i64, wd: i64) -> Option<i64> {
    let fourth = number(y, 1, 4);
    let monday = fourth - weekday(fourth) + 1 + 7 * (week - 1);
    ((1..=53).contains(&week) && iso_week(monday) == (y, week)).then_some(monday + wd - 1)
}

fn in_range(day: i64) -> R<i64> {
    if (1..=LAST).contains(&day) { Ok(day) } else { Err("DOMAIN") }
}

fn print_day(day: i64) -> R<Value> {
    let (y, m, d) = civil(in_range(day)?);
    Ok(json!(format!("{y:04}-{m:02}-{d:02}")))
}

// ---------------------------------------------------------------------------
// Instants
// ---------------------------------------------------------------------------

#[derive(Clone, Copy)]
struct Instant {
    day: i64,
    /// Nanoseconds since midnight.
    nanos: i64,
    timed: bool,
    /// Minutes east of UTC.
    offset: Option<i64>,
}

/// Exactly `n` ASCII digits at the front of `s`.
fn digits(s: &mut &[u8], n: usize) -> R<i64> {
    if s.len() < n || !s[..n].iter().all(u8::is_ascii_digit) {
        return Err("DATE");
    }
    let value = s[..n].iter().fold(0, |v, c| v * 10 + i64::from(c - b'0'));
    *s = &s[n..];
    Ok(value)
}

fn eat(s: &mut &[u8], c: u8) -> bool {
    let found = s.first() == Some(&c);
    if found {
        *s = &s[1..];
    }
    found
}

fn expect(s: &mut &[u8], c: u8) -> R<()> {
    if eat(s, c) { Ok(()) } else { Err("DATE") }
}

/// `Z`, `+hh:mm` or `-hh:mm` and nothing else.
fn read_offset(mut s: &[u8]) -> R<i64> {
    if s == b"Z" {
        return Ok(0);
    }
    let sign = if eat(&mut s, b'+') { 1 } else { expect(&mut s, b'-').map(|()| -1)? };
    let h = digits(&mut s, 2)?;
    expect(&mut s, b':')?;
    let m = digits(&mut s, 2)?;
    if h > 23 || m > 59 || !s.is_empty() { Err("DATE") } else { Ok(sign * (60 * h + m)) }
}

fn print_offset(offset: i64, colon: &str) -> String {
    let (sign, a) = (if offset < 0 { '-' } else { '+' }, offset.abs());
    format!("{sign}{:02}{colon}{:02}", a / 60, a % 60)
}

impl Instant {
    fn read(v: &Value) -> R<Instant> {
        let mut s = text(v)?.as_bytes();
        let day = Self::read_day(&mut s)?;
        let mut t = Instant { day, nanos: 0, timed: false, offset: None };
        if s.is_empty() {
            return Ok(t);
        }
        if !eat(&mut s, b'T') {
            expect(&mut s, b' ')?;
        }
        t.timed = true;
        let h = digits(&mut s, 2)?;
        expect(&mut s, b':')?;
        let m = digits(&mut s, 2)?;
        let (mut sec, mut fraction) = (0, 0);
        if eat(&mut s, b':') {
            sec = digits(&mut s, 2)?;
            if eat(&mut s, b'.') {
                let n = s.iter().take_while(|c| c.is_ascii_digit()).count();
                if !(1..=9).contains(&n) {
                    return Err("DATE");
                }
                fraction = digits(&mut s, n)? * 10i64.pow(9 - n as u32);
            }
        }
        if h > 23 || m > 59 || sec > 59 {
            return Err("DATE");
        }
        t.nanos = (3600 * h + 60 * m + sec) * SECOND as i64 + fraction;
        if !s.is_empty() {
            t.offset = Some(read_offset(s)?);
        }
        Ok(t)
    }

    fn read_day(s: &mut &[u8]) -> R<i64> {
        let y = digits(s, 4)?;
        if y == 0 {
            return Err("DATE");
        }
        let extended = eat(s, b'-');
        if eat(s, b'W') {
            let week = digits(s, 2)?;
            if extended {
                expect(s, b'-')?;
            }
            let wd = digits(s, 1)?;
            let day = iso_day(y, week, wd).filter(|_| (1..=7).contains(&wd)).ok_or("DATE")?;
            // 9999-W52-6 and -7 lie in the year 10000
            return in_range(day).map_err(|_| "DATE");
        }
        let run = s.iter().take_while(|c| c.is_ascii_digit()).count();
        if run == 3 {
            let n = digits(s, 3)?;
            return if n >= 1 && n <= 365 + i64::from(leap(y)) { Ok(before_year(y) + n) } else { Err("DATE") };
        }
        let m = digits(s, 2)?;
        if extended {
            expect(s, b'-')?;
        }
        let d = digits(s, 2)?;
        if (1..=12).contains(&m) && d >= 1 && d <= month_days(y, m) { Ok(number(y, m, d)) } else { Err("DATE") }
    }

    /// Nanoseconds since the midnight before 0001-01-01, as written.
    fn local(self) -> i128 {
        i128::from(self.day - 1) * DAY + i128::from(self.nanos)
    }

    /// The same, in UTC; without an offset the time is taken as UTC.
    fn utc(self) -> i128 {
        self.local() - i128::from(self.offset.unwrap_or(0)) * 60 * SECOND
    }

    fn at(local: i128, timed: bool, offset: Option<i64>) -> R<Instant> {
        let day = local.div_euclid(DAY) + 1;
        if !(1..=i128::from(LAST)).contains(&day) {
            return Err("DOMAIN");
        }
        let nanos = local.rem_euclid(DAY) as i64;
        Ok(Instant { day: day as i64, nanos, timed: timed || nanos != 0, offset })
    }

    /// The same moment, written at another offset.
    fn moved(self, offset: i64) -> R<Instant> {
        Self::at(self.utc() + i128::from(offset) * 60 * SECOND, true, Some(offset))
    }

    fn plus_months(self, months: i64) -> R<Instant> {
        let (y, m, d) = civil(self.day);
        let n = (12 * y + m - 1).checked_add(months).ok_or("DOMAIN")?;
        let (y, m) = (n.div_euclid(12), n.rem_euclid(12) + 1);
        if !(1..=9999).contains(&y) {
            return Err("DOMAIN");
        }
        Ok(Instant { day: number(y, m, d.min(month_days(y, m))), ..self })
    }

    fn clock(self) -> (i64, i64, i64, i64) {
        let s = self.nanos / SECOND as i64;
        (s / 3600, s / 60 % 60, s % 60, self.nanos % SECOND as i64)
    }

    fn print(self) -> Value {
        let (y, m, d) = civil(self.day);
        let mut out = format!("{y:04}-{m:02}-{d:02}");
        if self.timed {
            let (h, min, s, f) = self.clock();
            out += &format!("T{h:02}:{min:02}:{s:02}{}", fraction(f as i128, 9));
        }
        match self.offset {
            Some(0) => out.push('Z'),
            Some(o) => out += &print_offset(o, ":"),
            None => {}
        }
        json!(out)
    }
}

/// `.` and the digits of `f` / 10^`places` without trailing zeros; nothing for 0.
fn fraction(f: i128, places: usize) -> String {
    if f == 0 {
        return String::new();
    }
    format!(".{f:0places$}").trim_end_matches('0').to_string()
}

/// `n / d` as an integer if it is one, otherwise the nearest double.
fn quotient(n: i128, d: i128) -> Value {
    if n % d == 0 {
        if let Ok(whole) = i64::try_from(n / d) {
            return json!(whole);
        }
    }
    // Scaled so that the integer quotient has more than 64 bits (d is below
    // 2^51): with its last bit set when a remainder is left, the conversion
    // rounds as n / d does.
    let (a, shift) = (n.unsigned_abs(), n.unsigned_abs().leading_zeros());
    let (d, scaled) = (d.unsigned_abs(), a << shift);
    let q = (scaled / d) | u128::from(scaled % d != 0);
    let value = q as f64 / 2f64.powi(shift as i32);
    json!(if n < 0 { -value } else { value })
}

fn parse(args: &[Value]) -> R<Value> {
    let t = one(args)?;
    let ((y, m, d), (iso_year, week), wd) = (civil(t.day), iso_week(t.day), weekday(t.day));
    let mut out = Map::new();
    let mut put = |k: &str, v: Value| out.insert(k.to_string(), v);
    put("year", json!(y));
    put("month", json!(m));
    put("day", json!(d));
    put("weekday", json!(DAYS[wd as usize - 1]));
    put("iso_year", json!(iso_year));
    put("iso_week", json!(week));
    put("iso_weekday", json!(wd));
    put("day_of_year", json!(day_of_year(t.day)));
    put("quarter", json!((m + 2) / 3));
    if t.timed {
        let (h, min, s, f) = t.clock();
        put("hour", json!(h));
        put("minute", json!(min));
        put("second", quotient(i128::from(s) * SECOND + i128::from(f), SECOND));
    }
    if let Some(offset) = t.offset {
        put("offset_minutes", json!(offset));
    }
    Ok(Value::Object(out))
}

fn format_op(args: &[Value]) -> R<Value> {
    count(args, 2, 2)?;
    let (t, pattern) = (Instant::read(&args[0])?, text(&args[1])?);
    if pattern.len() > 256 {
        return Err("LIMIT");
    }
    let ((y, m, d), (h, min, s, f)) = (civil(t.day), t.clock());
    let (iso_year, week) = iso_week(t.day);
    let wd = weekday(t.day);
    let (day_name, month_name) = (DAYS[wd as usize - 1], MONTHS[m as usize - 1]);
    let mut out = String::new();
    let mut rest = pattern.chars();
    while let Some(c) = rest.next() {
        if c != '%' {
            out.push(c);
            continue;
        }
        let mut token = rest.next().ok_or("NAME")?;
        let bare = token == '-';
        if bare {
            token = rest.next().ok_or("NAME")?;
        }
        let (value, width) = match token {
            'd' => (d, 2),
            'm' => (m, 2),
            'H' => (h, 2),
            'I' => ((h + 11) % 12 + 1, 2),
            'j' => (day_of_year(t.day), 3),
            'y' => (y % 100, 2),
            'M' => (min, 2),
            'S' => (s, 2),
            _ if bare => return Err("NAME"),
            'Y' => (y, 4),
            'G' => (iso_year, 4),
            'V' => (week, 2),
            'u' => (wd, 1),
            'f' => (f / 1000, 6),
            other => {
                match other {
                    'A' => out += day_name,
                    'a' => out += &day_name[..3],
                    'B' => out += month_name,
                    'b' => out += &month_name[..3],
                    'p' => out += if h < 12 { "AM" } else { "PM" },
                    'z' => out += &print_offset(t.offset.ok_or("DOMAIN")?, ""),
                    '%' => out.push('%'),
                    _ => return Err("NAME"),
                }
                continue;
            }
        };
        out += &if bare { value.to_string() } else { format!("{value:0width$}") };
    }
    Ok(json!(out))
}

// ---------------------------------------------------------------------------
// Arithmetic
// ---------------------------------------------------------------------------

enum Unit {
    Months(i64),
    Nanos(i128),
}

fn unit_arg(v: Option<&Value>) -> R<Unit> {
    let name = v.map_or(Ok("day"), text)?;
    Ok(match name.strip_suffix('s').unwrap_or(name) {
        "year" => Unit::Months(12),
        "month" => Unit::Months(1),
        "week" => Unit::Nanos(7 * DAY),
        "day" => Unit::Nanos(DAY),
        "hour" => Unit::Nanos(3600 * SECOND),
        "minute" => Unit::Nanos(60 * SECOND),
        "second" => Unit::Nanos(SECOND),
        _ => return Err("NAME"),
    })
}

fn add(args: &[Value]) -> R<Value> {
    count(args, 2, 3)?;
    let start = Instant::read(&args[0])?;
    if let Some(duration) = args[1].as_str() {
        if args.len() == 3 {
            return Err("ARG");
        }
        let (months, parts) = iso_duration(duration)?;
        let moved = if months == 0 { start } else { start.plus_months(months)? };
        // the parts are in 1e-9 of a second already
        return Instant::at(moved.local() + parts, start.timed, start.offset).map(Instant::print);
    }
    let unit = unit_arg(args.get(2))?;
    let end = match unit {
        Unit::Months(k) => start.plus_months(whole(&args[1])?.checked_mul(k).ok_or("DOMAIN")?)?,
        Unit::Nanos(k) => {
            let amount = number_arg(&args[1])?;
            if amount.abs() > 1e12 {
                return Err("DOMAIN"); // beyond the calendar in every unit
            }
            let part = (amount.fract() * k as f64).round() as i128;
            Instant::at(start.local() + amount.trunc() as i128 * k + part, start.timed, start.offset)?
        }
    };
    Ok(end.print())
}

/// Complete months from `a` to a later `b` at the same offset.
fn months_between(a: Instant, b: Instant) -> i64 {
    let ((y1, m1, _), (y2, m2, _)) = (civil(a.day), civil(b.day));
    let m = 12 * (y2 - y1) + m2 - m1;
    // a + m months is in the month of b, so it is a date of the calendar
    let late = a.plus_months(m).is_ok_and(|t| t.local() > b.local());
    m - i64::from(late)
}

fn diff(args: &[Value]) -> R<Value> {
    count(args, 2, 3)?;
    let (a, b) = (Instant::read(&args[0])?, Instant::read(&args[1])?);
    let unit = unit_arg(args.get(2))?;
    if a.offset.is_some() != b.offset.is_some() {
        return Err("DOMAIN");
    }
    let months = |a: Instant, b: Instant| -> R<i64> {
        Ok(months_between(a, a.offset.map_or(Ok(b), |offset| b.moved(offset))?))
    };
    match unit {
        Unit::Nanos(k) => Ok(quotient(b.utc() - a.utc(), k)),
        Unit::Months(k) => Ok(json!(if b.utc() >= a.utc() { months(a, b)? / k } else { -(months(b, a)? / k) })),
    }
}

fn age(args: &[Value]) -> R<Value> {
    count(args, 2, 2)?;
    let read = |v: &Value| Instant::read(v).map(|t| Instant { nanos: 0, timed: false, offset: None, ..t });
    let (birth, on) = (read(&args[0])?, read(&args[1])?);
    if on.day < birth.day {
        return Err("DOMAIN");
    }
    let m = months_between(birth, on);
    let days = on.day - birth.plus_months(m)?.day;
    Ok(json!({"years": m / 12, "months": m % 12, "days": days, "total_days": on.day - birth.day}))
}

fn next_weekday(args: &[Value]) -> R<Value> {
    count(args, 2, 3)?;
    let (t, wd) = (Instant::read(&args[0])?, weekday_arg(&args[1])?);
    let n = args.get(2).map_or(Ok(1), whole)?;
    if n == 0 || n.abs() > LAST {
        return Err("DOMAIN");
    }
    let ahead = (wd - weekday(t.day) - 1).rem_euclid(7) + 1; // 1 to 7
    print_day(t.day + if n > 0 { ahead + 7 * (n - 1) } else { (ahead % 7) + 7 * n })
}

fn nth_weekday(args: &[Value]) -> R<Value> {
    count(args, 4, 4)?;
    let (y, m, wd, n) = (year_arg(&args[0])?, whole(&args[1])?, weekday_arg(&args[2])?, whole(&args[3])?);
    if !(1..=12).contains(&m) || n == 0 || n.abs() > 5 {
        return Err("DOMAIN");
    }
    let (first, last) = (number(y, m, 1), number(y, m, month_days(y, m)));
    let day = if n > 0 {
        first + (wd - weekday(first)).rem_euclid(7) + 7 * (n - 1)
    } else {
        last - (weekday(last) - wd).rem_euclid(7) + 7 * (n + 1)
    };
    if (first..=last).contains(&day) { print_day(day) } else { Err("DOMAIN") }
}

fn from_iso_week(args: &[Value]) -> R<Value> {
    count(args, 2, 3)?;
    let (y, week) = (year_arg(&args[0])?, whole(&args[1])?);
    let wd = args.get(2).map_or(Ok(1), weekday_arg)?;
    print_day(iso_day(y, week.clamp(0, 99), wd).ok_or("DOMAIN")?)
}

fn from_day_of_year(args: &[Value]) -> R<Value> {
    count(args, 2, 2)?;
    let (y, n) = (year_arg(&args[0])?, whole(&args[1])?);
    if n < 1 || n > 365 + i64::from(leap(y)) { Err("DOMAIN") } else { print_day(before_year(y) + n) }
}

// ---------------------------------------------------------------------------
// Working days
// ---------------------------------------------------------------------------

struct Work {
    holidays: HashSet<i64>,
    weekend: [bool; 8],
}

impl Work {
    fn read(holidays: Option<&Value>, weekend: Option<&Value>) -> R<Work> {
        let list = |v: &'_ Value| -> R<Vec<Value>> { v.as_array().cloned().ok_or("TYPE") };
        let mut work = Work { holidays: HashSet::new(), weekend: [false; 8] };
        let given = holidays.map_or(Ok(vec![]), list)?;
        if given.len() > MAX_HOLIDAYS {
            return Err("LIMIT");
        }
        for h in &given {
            work.holidays.insert(Instant::read(h)?.day);
        }
        for wd in &weekend.map_or(Ok(vec![json!(6), json!(7)]), list)? {
            work.weekend[weekday_arg(wd)? as usize] = true;
        }
        Ok(work)
    }

    fn works(&self, day: i64) -> bool {
        !self.weekend[weekday(day) as usize] && !self.holidays.contains(&day)
    }
}

fn business_days(args: &[Value]) -> R<Value> {
    count(args, 2, 4)?;
    let (a, b) = (Instant::read(&args[0])?.day, Instant::read(&args[1])?.day);
    let work = Work::read(args.get(2), args.get(3))?;
    if b < a {
        return Err("DOMAIN");
    }
    let weeks = (b - a + 1) / 7;
    let in_a_week = work.weekend[1..].iter().filter(|&&off| !off).count() as i64;
    let rest = (a + 7 * weeks..=b).filter(|&d| !work.weekend[weekday(d) as usize]).count() as i64;
    let off = work.holidays.iter().filter(|&&d| (a..=b).contains(&d) && !work.weekend[weekday(d) as usize]).count();
    Ok(json!(weeks * in_a_week + rest - off as i64))
}

fn add_business_days(args: &[Value]) -> R<Value> {
    count(args, 2, 4)?;
    let (mut day, n) = (Instant::read(&args[0])?.day, whole(&args[1])?);
    let work = Work::read(args.get(2), args.get(3))?;
    if work.weekend[1..].iter().all(|&off| off) || n.abs() > LAST {
        return Err("DOMAIN");
    }
    let mut left = n.abs();
    while left > 0 {
        day = in_range(day + n.signum())?;
        left -= i64::from(work.works(day));
    }
    print_day(day)
}

/// Easter Sunday: the Sunday after the paschal full moon, which is found from
/// the golden number (and, since 1583, the solar and lunar corrections).
fn easter(args: &[Value]) -> R<Value> {
    count(args, 1, 2)?;
    let y = whole(&args[0])?;
    let western = match args.get(1).map_or(Ok("western"), text)? {
        "western" => true,
        "orthodox" => false,
        _ => return Err("NAME"),
    };
    if !(1583..=9999).contains(&y) {
        return Err("DOMAIN");
    }
    let (century, golden) = (y / 100, y % 19);
    let moon = if western {
        // days from 21 March to the full moon, 0 to 28
        let age = (19 * golden + century - century / 4 - (8 * century + 13) / 25 + 15) % 30;
        let late = age == 29 || (age == 28 && golden > 10);
        number(y, 3, 21) + age - i64::from(late)
    } else {
        // 21 March of the Julian calendar is that many days later here
        number(y, 3, 21) + century - century / 4 - 2 + (19 * golden + 15) % 30
    };
    print_day(moon + 7 - weekday(moon) % 7)
}

// ---------------------------------------------------------------------------
// Other counts
// ---------------------------------------------------------------------------

fn julian_day(args: &[Value]) -> R<Value> {
    // 0001-01-01T00:00 is 1721425.5; in half days all is an integer
    let halves = 2 * one(args)?.utc() + 3_442_851 * DAY;
    Ok(quotient(halves, 2 * DAY))
}

/// The instant `count` units after a day, the units being 1/`per_second` s and
/// the count whole plus a fraction in [0, 1) of `scale` units.
fn rounded(whole_units: i128, part: f64, scale: f64, unit: i128) -> i128 {
    whole_units + (part * scale).round() as i128 * unit
}

fn from_julian_day(args: &[Value]) -> R<Value> {
    count(args, 1, 1)?;
    // exact: a half and a double of this size share their last bit
    let days = number_arg(&args[0])? - 1_721_425.5;
    if !(-1.0..=LAST as f64).contains(&days) {
        return Err("DOMAIN");
    }
    let nanos = rounded(days.floor() as i128 * DAY, days - days.floor(), 86_400e3, 1_000_000);
    Instant::at(nanos, true, None).map(Instant::print)
}

fn to_unix(args: &[Value]) -> R<Value> {
    Ok(quotient(one(args)?.utc() - i128::from(EPOCH - 1) * DAY, SECOND))
}

fn from_unix(args: &[Value]) -> R<Value> {
    count(args, 1, 2)?;
    let seconds = number_arg(&args[0])?;
    let offset = args.get(1).map_or(Ok(0), |v| read_offset(text(v)?.as_bytes()))?;
    if seconds.abs() > 1e12 {
        return Err("DOMAIN");
    }
    let nanos = rounded(seconds.floor() as i128 * SECOND, seconds - seconds.floor(), 1e6, 1000);
    let local = nanos + i128::from(EPOCH - 1) * DAY + i128::from(offset) * 60 * SECOND;
    Instant::at(local, true, Some(offset)).map(Instant::print)
}

fn to_offset(args: &[Value]) -> R<Value> {
    count(args, 2, 2)?;
    let t = Instant::read(&args[0])?;
    let offset = read_offset(text(&args[1])?.as_bytes())?;
    t.offset.ok_or("DOMAIN")?;
    t.moved(offset).map(Instant::print)
}

// ---------------------------------------------------------------------------
// Durations
// ---------------------------------------------------------------------------

/// A decimal number at the front of `s`, in units of 1e-9, and whether it had
/// a fraction.
fn decimal(s: &mut &[u8], points: &[u8]) -> R<(i128, bool)> {
    let run = |s: &[u8]| s.iter().take_while(|c| c.is_ascii_digit()).count();
    let n = run(s);
    if n == 0 {
        return Err("DATE");
    }
    let (int, rest) = s.split_at(n);
    *s = rest;
    let mut frac: &[u8] = &[];
    if s.first().is_some_and(|c| points.contains(c)) && s.get(1).is_some_and(u8::is_ascii_digit) {
        let k = run(&s[1..]);
        (frac, *s) = (&s[1..=k], &s[1 + k..]);
    }
    if n > 12 || frac.len() > 9 {
        return Err("LIMIT");
    }
    let value = |b: &[u8]| b.iter().fold(0i128, |v, c| v * 10 + i128::from(c - b'0'));
    Ok((value(int) * SECOND + value(frac) * 10i128.pow(9 - frac.len() as u32), !frac.is_empty()))
}

/// Months and nanoseconds of an ISO 8601 duration. A fraction of a week, day,
/// hour or minute is a whole number of nanoseconds.
fn iso_duration(text: &str) -> R<(i64, i128)> {
    let mut s = text.as_bytes();
    let sign = if eat(&mut s, b'-') { -1 } else { eat(&mut s, b'+'); 1 };
    expect(&mut s, b'P')?;
    let (mut months, mut nanos) = (0i64, 0i128);
    let (mut time, mut last, mut any, mut ended) = (false, 0, false, false);
    while !s.is_empty() {
        if !time && eat(&mut s, b'T') {
            time = true;
            if s.is_empty() {
                return Err("DATE");
            }
        }
        if ended {
            return Err("DATE"); // something after a fraction or after weeks
        }
        let (value, fractional) = decimal(&mut s, b".,")?;
        let unit = *s.first().ok_or("DATE")?;
        s = &s[1..];
        // rank: the order the parts must have
        let (rank, seconds) = match (time, unit) {
            (false, b'Y') => (1, 0),
            (false, b'M') => (2, 0),
            (false, b'W') if !any => (3, 604_800),
            (false, b'D') => (4, 86_400),
            (true, b'H') => (5, 3600),
            (true, b'M') => (6, 60),
            (true, b'S') => (7, 1),
            _ => return Err("DATE"),
        };
        if rank <= last {
            return Err("DATE");
        }
        if rank <= 2 {
            if fractional {
                return Err("DATE");
            }
            let n = i64::try_from(value / SECOND).map_err(|_| "DOMAIN")?;
            months += n * if rank == 1 { 12 } else { 1 };
        }
        nanos += value * seconds;
        (last, any, ended) = (rank, true, fractional || rank == 3);
    }
    if any { Ok((sign * months, i128::from(sign) * nanos)) } else { Err("DATE") }
}

fn clock_duration(s: &str) -> R<i128> {
    let mut s = s.as_bytes();
    let (h, _) = decimal(&mut s, b"")?;
    expect(&mut s, b':')?;
    let m = digits(&mut s, 2)?;
    expect(&mut s, b':')?;
    if !(s.len() >= 2 && s[..2].iter().all(u8::is_ascii_digit) && !s.get(2).is_some_and(u8::is_ascii_digit)) {
        return Err("DATE");
    }
    let (sec, _) = decimal(&mut s, b".")?;
    if m > 59 || sec >= 60 * SECOND || !s.is_empty() {
        return Err("DATE");
    }
    Ok((h * 3600 + i128::from(m) * 60 * SECOND) + sec)
}

/// `1 h 30 min`, in 1e-12 seconds.
fn worded_duration(s: &str) -> R<i128> {
    let blanks = |s: &mut &[u8]| while eat(s, b' ') {};
    let mut s = s.as_bytes();
    let (mut total, mut last) = (0i128, 0);
    loop {
        let (value, _) = decimal(&mut s, b".")?;
        blanks(&mut s);
        let n = s.iter().take_while(|c| c.is_ascii_alphabetic()).count();
        let name = String::from_utf8_lossy(&s[..n]).to_ascii_lowercase();
        s = &s[n..];
        let (rank, millis) = match name.as_str() {
            "w" | "week" | "weeks" => (1, 604_800_000),
            "d" | "day" | "days" => (2, 86_400_000),
            "h" | "hr" | "hrs" | "hour" | "hours" => (3, 3_600_000),
            "m" | "min" | "mins" | "minute" | "minutes" => (4, 60_000),
            "s" | "sec" | "secs" | "second" | "seconds" => (5, 1000),
            "ms" | "millisecond" | "milliseconds" => (6, 1),
            _ => return Err("DATE"),
        };
        if rank <= last {
            return Err("DATE");
        }
        last = rank;
        total += value * millis;
        if s.is_empty() {
            return Ok(total);
        }
        blanks(&mut s);
        if eat(&mut s, b',') {
            blanks(&mut s);
        }
    }
}

fn duration_parse(args: &[Value]) -> R<Value> {
    count(args, 1, 1)?;
    let full = text(&args[0])?;
    let (sign, rest) = match full.as_bytes().first() {
        Some(b'-') => (-1, &full[1..]),
        Some(b'+') => (1, &full[1..]),
        _ => (1, full),
    };
    let picos = if rest.starts_with('P') {
        let (months, nanos) = iso_duration(rest)?;
        if months != 0 || rest.split('T').next().is_some_and(|date| date.contains(['Y', 'M'])) {
            return Err("DOMAIN"); // a month has no fixed length
        }
        nanos * 1000
    } else if rest.contains(':') {
        clock_duration(rest)? * 1000
    } else {
        worded_duration(rest)?
    };
    Ok(quotient(sign * picos, 1000 * SECOND))
}

fn duration_format(args: &[Value]) -> R<Value> {
    count(args, 1, 2)?;
    let seconds = number_arg(&args[0])?;
    let style = args.get(1).map_or(Ok("text"), text)?;
    if !["text", "iso", "clock"].contains(&style) {
        return Err("NAME");
    }
    if seconds.abs() > 1e12 {
        return Err("DOMAIN");
    }
    let a = seconds.abs();
    let micros = rounded(a.floor() as i128 * 1_000_000, a - a.floor(), 1e6, 1);
    let (whole, f) = (micros / 1_000_000, fraction(micros % 1_000_000, 6));
    let (d, h, m, s) = (whole / 86_400, whole / 3600 % 24, whole / 60 % 60, whole % 60);
    let mut out = String::from(if seconds < 0.0 && micros > 0 { "-" } else { "" });
    match style {
        "clock" => out += &format!("{}:{m:02}:{s:02}{f}", whole / 3600),
        "iso" => {
            out.push('P');
            if d > 0 {
                out += &format!("{d}D");
            }
            if h + m + s > 0 || !f.is_empty() || micros == 0 {
                out.push('T');
            }
            for (n, unit) in [(h, 'H'), (m, 'M')] {
                if n > 0 {
                    out += &format!("{n}{unit}");
                }
            }
            if s > 0 || !f.is_empty() || micros == 0 {
                out += &format!("{s}{f}S");
            }
        }
        _ => {
            let mut parts: Vec<String> =
                [(d, "d"), (h, "h"), (m, "min")].iter().filter(|(n, _)| *n > 0).map(|(n, u)| format!("{n} {u}")).collect();
            if s > 0 || !f.is_empty() || micros == 0 {
                parts.push(format!("{s}{f} s"));
            }
            out += &parts.join(" ");
        }
    }
    Ok(json!(out))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> R<Value> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    #[test]
    fn every_day_of_the_calendar_counts_on() {
        let (mut y, mut m, mut d) = (1, 1, 1);
        for day in 1..=LAST {
            assert_eq!(civil(day), (y, m, d));
            assert_eq!(number(y, m, d), day);
            let (iso_year, week) = iso_week(day);
            assert_eq!(iso_day(iso_year, week, weekday(day)), Some(day));
            d += 1;
            if d > month_days(y, m) {
                (m, d) = (m + 1, 1);
            }
            if m > 12 {
                (y, m) = (y + 1, 1);
            }
        }
        assert_eq!((y, m, d), (10_000, 1, 1));
    }

    #[test]
    fn known_dates() {
        assert_eq!(run("date.weekday", json!(["2026-12-26"])), Ok(json!("Saturday")));
        assert_eq!(run("date.easter", json!([2024])), Ok(json!("2024-03-31")));
        assert_eq!(run("date.easter", json!([1981])), Ok(json!("1981-04-19")));
        assert_eq!(run("date.easter", json!([1954])), Ok(json!("1954-04-18")));
        assert_eq!(run("date.easter", json!([2024, "orthodox"])), Ok(json!("2024-05-05")));
        assert_eq!(run("date.julian_day", json!(["2000-01-01T12:00"])), Ok(json!(2_451_545)));
        assert_eq!(run("date.to_unix", json!(["2001-09-09T01:46:40Z"])), Ok(json!(1_000_000_000)));
        assert_eq!(run("date.nth_weekday", json!([2026, 11, "thu", 4])), Ok(json!("2026-11-26")));
        assert_eq!(run("date.add", json!(["2024-01-31", 1, "month"])), Ok(json!("2024-02-29")));
        assert_eq!(run("date.add", json!(["2024-01-31T10:00Z", "P1M1DT90M"])), Ok(json!("2024-03-01T11:30:00Z")));
        assert_eq!(run("date.next_weekday", json!(["2026-12-25", 5])), Ok(json!("2027-01-01")));
        assert_eq!(run("date.next_weekday", json!(["2026-12-25", 5, -1])), Ok(json!("2026-12-18")));
        assert_eq!(run("date.next_weekday", json!(["2026-12-26", 5, -1])), Ok(json!("2026-12-25")));
    }

    #[test]
    fn quotients_are_rounded_once() {
        for (n, d) in [(1, SECOND), (1, 7 * DAY), (-1, 1000 * SECOND), (SECOND, 7 * DAY), (12_345_678_901, 60)] {
            assert_eq!(quotient(n, d), json!(n as f64 / d as f64), "{n} / {d}"); // both exact doubles
        }
        assert_eq!(quotient(6 * DAY, DAY), json!(6));
    }

    #[test]
    fn durations() {
        for (text, seconds) in [("1 h 30 min", json!(5400)), ("PT1.5H", json!(5400)), ("1:30:00", json!(5400)),
            ("2d4h", json!(187_200)), ("-P1W", json!(-604_800)), ("250 ms", json!(0.25)), ("1 hour, 30 minutes", json!(5400))] {
            assert_eq!(run("date.duration_parse", json!([text])), Ok(seconds), "{text}");
        }
        for bad in ["1:30", "", "P", "PT", "P1DT", "PT1.5H2M", "P1W2D", "5", "1 h 2 h", "30 min 1 h", "1 fortnight", "1h,", "--1h"] {
            assert_eq!(run("date.duration_parse", json!([bad])), Err("DATE"), "{bad}");
        }
        assert_eq!(run("date.duration_parse", json!(["P1M"])), Err("DOMAIN"));
        assert_eq!(run("date.duration_format", json!([93_784.5])), Ok(json!("1 d 2 h 3 min 4.5 s")));
        assert_eq!(run("date.duration_format", json!([-93_784.5, "iso"])), Ok(json!("-P1DT2H3M4.5S")));
        assert_eq!(run("date.duration_format", json!([93_784.5, "clock"])), Ok(json!("26:03:04.5")));
        assert_eq!(run("date.duration_format", json!([0, "iso"])), Ok(json!("PT0S")));
    }
}
