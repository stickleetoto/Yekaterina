use std::cell::RefCell;
use std::collections::HashMap;

pub const MAX_EXPR_LEN: usize = 4096;
pub const MAX_PARAMS: usize = 32;
pub const MAX_DEPTH: usize = 64;

/// A reusable variable environment for iterative evaluation.
///
/// The `num.`, `ode.`, `optimize.` and `series.` solvers evaluate one expression
/// many times, varying only a loop variable. v1.0.0 expressed that as
/// `base.clone()` followed by `insert("x".to_string(), value)` on **every**
/// evaluation, so a 10,000-step integration performed 10,001 map clones and
/// 10,001 key allocations. `ode.rk4` evaluates four times per step, and the step
/// bound is 1,000,000.
///
/// [`Env`] hoists that out of the loop: the map is built once with the loop
/// variables pre-inserted, and each iteration overwrites their values in place.
///
/// The contents handed to [`eval`] are identical to what v1.0.0 built, so
/// results are bit-identical by construction. In particular, pre-inserting a
/// name that already exists in `base` and then overwriting it reproduces
/// `clone` + `insert`, where the later insert wins.
///
/// The variable map is held behind a `RefCell` so that updating a loop variable
/// takes `&self` rather than `&mut self`.
///
/// That is not incidental. `optimization.rs` evaluates the objective twice
/// inside single expressions -- `f2(..., x1, y)? < f2(..., x2, y)?`, and a
/// `sort_by` comparator that calls it on both operands. With `&mut self` those
/// call sites would have to be broken apart into sequential `let` bindings, and
/// rewriting float expressions is exactly the kind of edit that silently changes
/// evaluation order. Interior mutability keeps every call site byte-for-byte as
/// v1.0.0 wrote it.
///
/// There is no re-entrancy: [`eval`] is a pure function over the borrowed map
/// and never calls back into `Env`. Each borrow is released before the next.
/// `Env` is a local inside synchronous engine code, never shared across threads
/// and never held across an await.
///
/// v2.15: [`Env::eval`] parses its expression once (`compile`) and then runs
/// the compiled form on every call (`run`); see `Program` for why the
/// results and errors are the ones [`eval`] gives. An expression that does
/// not compile is evaluated by [`eval`] on every call, as before.
///
/// v2.18: the values are kept in a list, and a compiled expression reads a
/// variable by its place there instead of looking its name up on every read.
pub struct Env {
    /// Loop variables first, so that [`Env::set`] finds them at once.
    names: Vec<Box<str>>,
    values: RefCell<Vec<f64>>,
    /// The last expression and its compiled form (`None`: evaluate by [`eval`]).
    compiled: RefCell<Option<(Box<str>, Option<Program>)>>,
    /// Reused operand stack of [`run`].
    stack: RefCell<Vec<f64>>,
}

impl Env {
    /// Clone `base` once and reserve a slot for each loop variable.
    pub fn new(base: &HashMap<String, f64>, names: &[&str]) -> Self {
        let mut list: Vec<Box<str>> = Vec::with_capacity(names.len() + base.len());
        let mut values = Vec::with_capacity(names.len() + base.len());
        for name in names {
            list.push((*name).into());
            values.push(0.0);
        }
        for (name, value) in base.iter().filter(|(n, _)| !names.contains(&n.as_str())) {
            list.push(name.as_str().into());
            values.push(*value);
        }
        Self { names: list, values: RefCell::new(values), compiled: RefCell::new(None), stack: RefCell::new(Vec::new()) }
    }

    /// Overwrite a loop variable in place. Names not reserved by [`Env::new`]
    /// are ignored, which cannot happen for the fixed loop variables the
    /// solvers use.
    pub fn set(&self, name: &str, value: f64) {
        if let Some(at) = self.names.iter().position(|n| **n == *name) {
            self.values.borrow_mut()[at] = value;
        }
    }

    pub fn eval(&self, expr: &str) -> Result<f64, &'static str> {
        let mut cache = self.compiled.borrow_mut();
        if cache.as_ref().is_none_or(|(cached, _)| **cached != *expr) {
            *cache = Some((expr.into(), compile(expr, &self.names)));
        }
        match cache.as_ref().and_then(|(_, program)| program.as_ref()) {
            Some(program) => run(program, &self.values.borrow(), &mut self.stack.borrow_mut()),
            // always an error, which ends the solver: the map is built once
            None => eval(expr, &self.names.iter().map(|n| n.to_string()).zip(self.values.borrow().iter().copied()).collect()),
        }
    }
}

/// An expression parsed once, as the sequence of operations [`eval`] performs
/// while parsing it (postfix order), for the solvers that evaluate one
/// expression thousands of times ([`Env`]).
///
/// [`eval`] is a single-pass recursive-descent evaluator: every operator first
/// finishes its left operand, then parses and evaluates its right operand, then
/// checks a zero divisor (DIV0) and applies the operation; a variable is looked
/// up where it is read (VAR); every `+ - * / ^` result and every literal is
/// noted for the v2.14 overflow check. The parse never depends on a value: a
/// value can only end it early with an error. So for a well-formed expression
/// the operations, their operands and their order are fixed, and [`run`]
/// performs exactly those operations in exactly that order with the same
/// checks: the same `f64` bits, the same first error, and NONFINITE after the
/// same complete evaluation. Every way the parse can fail on its own (EXPR,
/// LIMIT for depth or length, trailing input) makes [`compile`] return `None`
/// and the caller use [`eval`], because there a value error met earlier
/// ("1/0 +") must still win over the syntax error. The differential test in
/// this file checks both paths against each other.
struct Program {
    code: Vec<Step>,
    /// See [`operands`].
    operands: usize,
}

enum Step {
    /// a literal, parsed by the same `str::parse::<f64>`
    Lit(f64),
    /// a variable, by its place in the list of names
    Var(usize),
    /// a name that is not in the list: VAR when it is reached
    Unknown,
    Neg,
    Add,
    Sub,
    Mul,
    Div,
    Rem,
    Pow,
    /// The operation with a finite literal or a variable on its right: what the
    /// two steps would do, without the operand passing through the stack.
    AddLit(f64),
    SubLit(f64),
    MulLit(f64),
    DivLit(f64),
    AddVar(usize),
    SubVar(usize),
    MulVar(usize),
    DivVar(usize),
}

/// Parses `expr` with the grammar and limits of [`eval`]; `None` wherever
/// [`eval`] can report a syntax or limit error.
fn compile(expr: &str, names: &[Box<str>]) -> Option<Program> {
    if expr.len() > MAX_EXPR_LEN { return None; }
    let mut c = Compiler { bytes: expr.as_bytes(), names, pos: 0, depth: 0, code: Vec::new() };
    c.expr().ok()?;
    c.skip_ws();
    if c.pos != c.bytes.len() { return None; }
    Some(Program { operands: operands(&c.code), code: c.code })
}

/// The most operands that wait at the same time.
fn operands(code: &[Step]) -> usize {
    let (mut now, mut most) = (0usize, 0);
    for step in code {
        match step {
            Step::Lit(_) | Step::Var(_) | Step::Unknown => now += 1,
            Step::Add | Step::Sub | Step::Mul | Step::Div | Step::Rem | Step::Pow => now = now.saturating_sub(1),
            _ => {}
        }
        most = most.max(now);
    }
    most
}

/// Runs a compiled expression with [`eval`]'s arithmetic, checks and error order.
///
/// The newest operand is kept in `top`, the others wait in `stack`, whose
/// length is settled before the first step.
fn run(program: &Program, values: &[f64], stack: &mut Vec<f64>) -> Result<f64, &'static str> {
    if stack.len() <= program.operands {
        stack.resize(program.operands + 1, 0.0);
    }
    let stack = stack.as_mut_slice();
    let mut top = f64::NAN;
    let mut waiting = 0;
    let mut overflowed = false;
    for step in &program.code {
        let v = match step {
            Step::Lit(_) | Step::Var(_) => {
                stack[waiting] = top;
                waiting += 1;
                top = match step {
                    Step::Var(at) => values[*at],
                    Step::Lit(v) => {
                        overflowed |= !v.is_finite();
                        *v
                    }
                    _ => f64::NAN,
                };
                continue;
            }
            Step::AddLit(_) | Step::SubLit(_) | Step::MulLit(_) | Step::DivLit(_)
            | Step::AddVar(_) | Step::SubVar(_) | Step::MulVar(_) | Step::DivVar(_) => {
                top = match step {
                    Step::AddLit(v) => top + v,
                    Step::SubLit(v) => top - v,
                    Step::MulLit(v) => top * v,
                    Step::AddVar(at) => top + values[*at],
                    Step::SubVar(at) => top - values[*at],
                    Step::MulVar(at) => top * values[*at],
                    _ => {
                        let divisor = match step {
                            Step::DivLit(v) => *v,
                            Step::DivVar(at) => values[*at],
                            _ => f64::NAN,
                        };
                        if divisor == 0.0 { return Err("DIV0"); }
                        top / divisor
                    }
                };
                overflowed |= !top.is_finite();
                continue;
            }
            Step::Unknown => return Err("VAR"),
            Step::Neg => {
                top = -top;
                continue;
            }
            Step::Add => stack[waiting - 1] + top,
            Step::Sub => stack[waiting - 1] - top,
            Step::Mul => stack[waiting - 1] * top,
            Step::Div => {
                if top == 0.0 { return Err("DIV0"); }
                stack[waiting - 1] / top
            }
            Step::Rem => {
                if top == 0.0 { return Err("DIV0"); }
                waiting -= 1;
                top = stack[waiting] % top;
                continue;
            }
            Step::Pow => stack[waiting - 1].powf(top),
        };
        overflowed |= !v.is_finite();
        waiting -= 1;
        top = v;
    }
    if overflowed || !top.is_finite() { return Err("NONFINITE"); }
    Ok(top)
}

/// [`Parser`]'s grammar and limits, emitting steps instead of evaluating.
struct Compiler<'a> {
    bytes: &'a [u8],
    names: &'a [Box<str>],
    pos: usize,
    depth: usize,
    code: Vec<Step>,
}

impl Compiler<'_> {
    /// Adds an operation. In postfix order a literal or variable just before it
    /// is its whole right operand, so the two can be one step.
    fn binary(&mut self, operation: Step) {
        let joined = match (self.code.last(), &operation) {
            (Some(Step::Lit(v)), Step::Add) if v.is_finite() => Step::AddLit(*v),
            (Some(Step::Lit(v)), Step::Sub) if v.is_finite() => Step::SubLit(*v),
            (Some(Step::Lit(v)), Step::Mul) if v.is_finite() => Step::MulLit(*v),
            (Some(Step::Lit(v)), Step::Div) if v.is_finite() => Step::DivLit(*v),
            (Some(Step::Var(at)), Step::Add) => Step::AddVar(*at),
            (Some(Step::Var(at)), Step::Sub) => Step::SubVar(*at),
            (Some(Step::Var(at)), Step::Mul) => Step::MulVar(*at),
            (Some(Step::Var(at)), Step::Div) => Step::DivVar(*at),
            _ => return self.code.push(operation),
        };
        self.code.pop();
        self.code.push(joined);
    }

    fn expr(&mut self) -> Result<(), ()> {
        self.with_depth(|c| {
            c.term()?;
            loop {
                c.skip_ws();
                if c.eat(b'+') { c.term()?; c.binary(Step::Add); }
                else if c.eat(b'-') { c.term()?; c.binary(Step::Sub); }
                else { break; }
            }
            Ok(())
        })
    }

    fn term(&mut self) -> Result<(), ()> {
        self.power()?;
        loop {
            self.skip_ws();
            if self.eat(b'*') { self.power()?; self.binary(Step::Mul); }
            else if self.eat(b'/') { self.power()?; self.binary(Step::Div); }
            else if self.eat(b'%') { self.power()?; self.code.push(Step::Rem); }
            else { break; }
        }
        Ok(())
    }

    fn power(&mut self) -> Result<(), ()> {
        self.with_depth(|c| {
            c.unary()?;
            c.skip_ws();
            if c.eat(b'^') {
                c.power()?;
                c.code.push(Step::Pow);
            }
            Ok(())
        })
    }

    fn unary(&mut self) -> Result<(), ()> {
        self.with_depth(|c| {
            c.skip_ws();
            if c.eat(b'+') { return c.unary(); }
            if c.eat(b'-') {
                c.unary()?;
                c.code.push(Step::Neg);
                return Ok(());
            }
            c.primary()
        })
    }

    fn primary(&mut self) -> Result<(), ()> {
        self.skip_ws();
        if self.eat(b'(') {
            self.expr()?;
            self.skip_ws();
            if !self.eat(b')') { return Err(()); }
            return Ok(());
        }
        if self.peek().is_some_and(|b| b.is_ascii_digit() || b == b'.') { return self.number(); }
        if self.peek().is_some_and(|b| b.is_ascii_alphabetic() || b == b'_') {
            let start = self.pos;
            self.pos += 1;
            while self.peek().is_some_and(|b| b.is_ascii_alphanumeric() || b == b'_') { self.pos += 1; }
            let name = std::str::from_utf8(&self.bytes[start..self.pos]).map_err(|_| ())?;
            self.code.push(self.names.iter().position(|n| **n == *name).map_or(Step::Unknown, Step::Var));
            return Ok(());
        }
        Err(())
    }

    fn number(&mut self) -> Result<(), ()> {
        let start = self.pos;
        while self.peek().is_some_and(|b| b.is_ascii_digit() || matches!(b, b'.' | b'e' | b'E' | b'+' | b'-')) {
            let b = self.peek().unwrap_or(0);
            if (b == b'+' || b == b'-') && self.pos > start {
                let prev = self.bytes[self.pos - 1];
                if prev != b'e' && prev != b'E' { break; }
            }
            self.pos += 1;
        }
        let s = std::str::from_utf8(&self.bytes[start..self.pos]).map_err(|_| ())?;
        let v = s.parse::<f64>().map_err(|_| ())?;
        self.code.push(Step::Lit(v));
        Ok(())
    }

    fn with_depth<F>(&mut self, f: F) -> Result<(), ()>
    where F: FnOnce(&mut Self) -> Result<(), ()> {
        if self.depth >= MAX_DEPTH { return Err(()); }
        self.depth += 1;
        let out = f(self);
        self.depth -= 1;
        out
    }

    fn skip_ws(&mut self) { while self.peek().is_some_and(|b| b.is_ascii_whitespace()) { self.pos += 1; } }
    fn eat(&mut self, b: u8) -> bool { if self.peek() == Some(b) { self.pos += 1; true } else { false } }
    fn peek(&self) -> Option<u8> { self.bytes.get(self.pos).copied() }
}

pub fn eval(expr: &str, vars: &HashMap<String, f64>) -> Result<f64, &'static str> {
    if expr.len() > MAX_EXPR_LEN { return Err("LIMIT"); }
    let mut p = Parser { bytes: expr.as_bytes(), pos: 0, vars, depth: 0, overflowed: false };
    let v = p.parse_expr()?;
    p.skip_ws();
    if p.pos != p.bytes.len() { return Err("EXPR"); }
    if p.overflowed || !v.is_finite() { return Err("NONFINITE"); }
    Ok(v)
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
    vars: &'a HashMap<String, f64>,
    depth: usize,
    /// v2.14: set when any intermediate value (a sum, difference, product,
    /// quotient, power or literal) is not finite. Only the final value used to
    /// be checked, so an overflow could vanish silently: 1/(1e308*10) was 0.0.
    /// It is reported as NONFINITE after parsing, so every other error keeps
    /// its v1 precedence (tests/formula_bit_identity.rs). Underflow to zero is
    /// not an error: 1/(1e-200*1e-200) stays DIV0.
    overflowed: bool,
}

impl<'a> Parser<'a> {
    fn parse_expr(&mut self) -> Result<f64, &'static str> {
        self.with_depth(|p| {
            let mut v = p.parse_term()?;
            loop {
                p.skip_ws();
                if p.eat(b'+') { let t = p.parse_term()?; v = p.note(v + t); }
                else if p.eat(b'-') { let t = p.parse_term()?; v = p.note(v - t); }
                else { break; }
            }
            Ok(v)
        })
    }

    fn parse_term(&mut self) -> Result<f64, &'static str> {
        let mut v = self.parse_power()?;
        loop {
            self.skip_ws();
            if self.eat(b'*') { let r = self.parse_power()?; v = self.note(v * r); }
            else if self.eat(b'/') {
                let rhs = self.parse_power()?;
                if rhs == 0.0 { return Err("DIV0"); }
                v = self.note(v / rhs);
            } else if self.eat(b'%') {
                let rhs = self.parse_power()?;
                if rhs == 0.0 { return Err("DIV0"); }
                v %= rhs;
            } else { break; }
        }
        Ok(v)
    }

    fn parse_power(&mut self) -> Result<f64, &'static str> {
        self.with_depth(|p| {
            let left = p.parse_unary()?;
            p.skip_ws();
            if p.eat(b'^') {
                let right = p.parse_power()?;
                Ok(p.note(left.powf(right)))
            } else {
                Ok(left)
            }
        })
    }

    fn parse_unary(&mut self) -> Result<f64, &'static str> {
        self.with_depth(|p| {
            p.skip_ws();
            if p.eat(b'+') { return p.parse_unary(); }
            if p.eat(b'-') { return Ok(-p.parse_unary()?); }
            p.parse_primary()
        })
    }

    fn parse_primary(&mut self) -> Result<f64, &'static str> {
        self.skip_ws();
        if self.eat(b'(') {
            let v = self.parse_expr()?;
            self.skip_ws();
            if !self.eat(b')') { return Err("EXPR"); }
            return Ok(v);
        }
        if self.peek().is_some_and(|b| b.is_ascii_digit() || b == b'.') { return self.parse_number(); }
        if self.peek().is_some_and(|b| b.is_ascii_alphabetic() || b == b'_') {
            let name = self.parse_ident()?;
            // `HashMap<String, f64>::get` accepts `&str` through `Borrow`, so the
            // identifier never needs to be turned into an owned `String`.
            return self.vars.get(name).copied().ok_or("VAR");
        }
        Err("EXPR")
    }

    fn parse_number(&mut self) -> Result<f64, &'static str> {
        let start = self.pos;
        while self.peek().is_some_and(|b| b.is_ascii_digit() || matches!(b, b'.' | b'e' | b'E' | b'+' | b'-')) {
            let b = self.peek().unwrap();
            if (b == b'+' || b == b'-') && self.pos > start {
                let prev = self.bytes[self.pos - 1];
                if prev != b'e' && prev != b'E' { break; }
            }
            self.pos += 1;
        }
        let s = std::str::from_utf8(&self.bytes[start..self.pos]).map_err(|_| "EXPR")?;
        let v = s.parse::<f64>().map_err(|_| "EXPR")?;
        Ok(self.note(v))
    }

    /// Borrows the identifier out of the source expression instead of copying
    /// it. v1.0.0 allocated a `String` for every identifier *occurrence*, so
    /// `x*x` cost two allocations on every evaluation, and the iterative solvers
    /// evaluate their expression up to millions of times per request.
    fn parse_ident(&mut self) -> Result<&'a str, &'static str> {
        let bytes = self.bytes;
        let start = self.pos;
        self.pos += 1;
        while self.peek().is_some_and(|b| b.is_ascii_alphanumeric() || b == b'_') { self.pos += 1; }
        std::str::from_utf8(&bytes[start..self.pos]).map_err(|_| "EXPR")
    }

    fn with_depth<F>(&mut self, f: F) -> Result<f64, &'static str>
    where F: FnOnce(&mut Self) -> Result<f64, &'static str> {
        if self.depth >= MAX_DEPTH { return Err("LIMIT"); }
        self.depth += 1;
        let out = f(self);
        self.depth -= 1;
        out
    }

    fn note(&mut self, x: f64) -> f64 {
        if !x.is_finite() { self.overflowed = true; }
        x
    }

    fn skip_ws(&mut self) { while self.peek().is_some_and(|b| b.is_ascii_whitespace()) { self.pos += 1; } }
    fn eat(&mut self, b: u8) -> bool { if self.peek() == Some(b) { self.pos += 1; true } else { false } }
    fn peek(&self) -> Option<u8> { self.bytes.get(self.pos).copied() }
}

#[cfg(test)]
mod compiled_env_tests {
    //! The compiled path of `Env::eval` against `eval` itself: identical bits or
    //! the identical error code, for seeded random expressions and bindings.

    use super::*;

    /// xorshift64*: deterministic, no dependency.
    struct Rng(u64);

    impl Rng {
        fn next(&mut self) -> u64 {
            self.0 ^= self.0 >> 12;
            self.0 ^= self.0 << 25;
            self.0 ^= self.0 >> 27;
            self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
        }
        fn below(&mut self, n: usize) -> usize {
            (self.next() % n as u64) as usize
        }
        fn pick<'a>(&mut self, items: &[&'a str]) -> &'a str {
            items[self.below(items.len())]
        }
        fn chance(&mut self, percent: usize) -> bool {
            self.below(100) < percent
        }
    }

    const NUMBERS: &[&str] = &[
        "0", "1", "2", "3", "10", "0.5", ".5", "3.", "0.1", "00", "0.0", "123456789", "2.5e+3", "7E-2", "1e308",
        "1.7976931348623157e308", "1e-308", "1e-320", "4.9e-324", "1e999", "1e-999", "1e154", "1e", "1.2.3",
        "1e+", "1-2", "9007199254740993",
    ];
    const NAMES: &[&str] = &["x", "y", "a", "b", "_t", "x1", "q", "zz"];
    const BINARY: &[&str] = &["+", "-", "*", "/", "%", "^"];
    const SPACES: &[&str] = &["", "", "", " ", "  ", "\t", "\n"];
    const VALUES: &[f64] = &[0.0, -0.0, 1.0, -1.0, 2.0, -2.5, 0.1, 3.0, 1e308, -1e308, 1e-308, 5e-324, 1e154, 7.25, 1e-200];
    const NOISE: &[&str] = &["(", ")", "+", "-", "*", "/", "%", "^", "x", "1", " ", "#", ".", "e", "\u{e9}", ",", "()"];

    fn atom(r: &mut Rng, depth: usize) -> String {
        let ws = r.pick(SPACES);
        match r.below(10) {
            0..=3 => format!("{ws}{}", r.pick(NUMBERS)),
            4..=6 => format!("{ws}{}", r.pick(NAMES)),
            7 if depth > 0 => format!("{ws}({}{})", expr(r, depth - 1), r.pick(SPACES)),
            8 => {
                let n = 1 + r.below(4);
                let signs: String = (0..n).map(|_| if r.chance(70) { '-' } else { '+' }).collect();
                format!("{ws}{signs}{}", atom(r, depth.saturating_sub(1)))
            }
            _ => format!("{ws}{}", r.pick(NUMBERS)),
        }
    }

    fn expr(r: &mut Rng, depth: usize) -> String {
        let mut s = atom(r, depth);
        for _ in 0..r.below(5) {
            let op = if r.chance(15) { "^" } else { r.pick(BINARY) };
            s.push_str(r.pick(SPACES));
            s.push_str(op);
            s.push_str(&atom(r, depth));
        }
        s
    }

    fn mutate(r: &mut Rng, s: &str) -> String {
        let mut chars: Vec<char> = s.chars().collect();
        for _ in 0..1 + r.below(3) {
            let at = r.below(chars.len() + 1);
            if r.chance(50) && at < chars.len() {
                chars.remove(at);
            } else {
                for c in r.pick(NOISE).chars().rev() {
                    chars.insert(at.min(chars.len()), c);
                }
            }
        }
        chars.into_iter().collect()
    }

    fn special(r: &mut Rng) -> String {
        match r.below(8) {
            // nesting around the depth limit (64)
            0 => {
                let d = 18 + r.below(30);
                format!("{}x{}", "(".repeat(d), ")".repeat(d))
            }
            1 => {
                let d = 50 + r.below(30);
                format!("{}1", "-".repeat(d))
            }
            2 => {
                let d = 15 + r.below(25);
                format!("{}2", "2^".repeat(d))
            }
            // length around MAX_EXPR_LEN (4096)
            3 => {
                let n = 2040 + r.below(16);
                format!("{}1", "1+".repeat(n))
            }
            4 => format!("1/0 {}", r.pick(NOISE)),
            5 => format!("{} + 1/0", r.pick(NAMES)),
            6 => "1/(1e308*10)".to_string(),
            _ => format!("1/(1e-200*1e-200) + {}", r.pick(NAMES)),
        }
    }

    fn same(a: &Result<f64, &'static str>, b: &Result<f64, &'static str>) -> bool {
        match (a, b) {
            (Ok(x), Ok(y)) => x.to_bits() == y.to_bits(),
            (Err(x), Err(y)) => x == y,
            _ => false,
        }
    }

    #[test]
    fn compiled_env_matches_eval() {
        let mut r = Rng(0x9E37_79B9_7F4A_7C15);
        let mut base = HashMap::new();
        base.insert("a".to_string(), 2.0);
        base.insert("b".to_string(), -0.5);
        base.insert("_t".to_string(), 1e300);
        base.insert("x1".to_string(), 0.0);
        let env = Env::new(&base, &["x", "y"]);
        let mut outcomes: HashMap<&'static str, usize> = HashMap::new();
        let (mut compiled, mut fallback) = (0usize, 0usize);
        let total = 12_000;
        for i in 0..total {
            let e = match i % 10 {
                0..=5 => expr(&mut r, 3),
                6 | 7 => {
                    let s = expr(&mut r, 2);
                    mutate(&mut r, &s)
                }
                8 => special(&mut r),
                _ => {
                    let d = r.below(5);
                    expr(&mut r, d)
                }
            };
            if compile(&e, &[]).is_some() { compiled += 1 } else { fallback += 1 }
            // each expression with three bindings, through the cache each time
            for _ in 0..3 {
                let (x, y) = (VALUES[r.below(VALUES.len())], VALUES[r.below(VALUES.len())]);
                env.set("x", x);
                env.set("y", y);
                let mut vars = base.clone();
                vars.insert("x".to_string(), x);
                vars.insert("y".to_string(), y);
                let want = eval(&e, &vars);
                let got = env.eval(&e);
                assert!(same(&got, &want), "{e:?} x={x:e} y={y:e}: compiled {got:?}, eval {want:?}");
                *outcomes.entry(want.map_or_else(|e| e, |_| "ok")).or_default() += 1;
            }
        }
        // every outcome and both paths are exercised
        for code in ["ok", "DIV0", "VAR", "NONFINITE", "EXPR", "LIMIT"] {
            assert!(outcomes.get(code).copied().unwrap_or(0) >= 20, "{code}: {outcomes:?}");
        }
        assert!(compiled >= 5_000 && fallback >= 1_000, "compiled {compiled}, fallback {fallback}");
    }

    #[test]
    fn compiled_env_known_cases() {
        let base = HashMap::new();
        let env = Env::new(&base, &["x", "y"]);
        env.set("x", 3.0);
        env.set("y", 0.0);
        assert_eq!(env.eval("-2^2"), Ok(4.0));
        assert_eq!(env.eval("2^3^2"), Ok(512.0));
        assert_eq!(env.eval("x % 2 + 7 / 2 * 2"), Ok(8.0));
        assert_eq!(env.eval("1/y"), Err("DIV0"));
        assert_eq!(env.eval("1/(1e308*10)"), Err("NONFINITE"));
        assert_eq!(env.eval("1/(1e-200*1e-200)"), Err("DIV0"));
        assert_eq!(env.eval("q + 1/y"), Err("VAR"));
        assert_eq!(env.eval("1/y + q"), Err("DIV0"));
        assert_eq!(env.eval("1/y +"), Err("DIV0"));
        assert_eq!(env.eval("(x"), Err("EXPR"));
        assert!(compile("1/y +", &[]).is_none() && compile("x*x", &[]).is_some());
    }
}
