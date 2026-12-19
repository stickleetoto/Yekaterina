//! Theme v2.2: the expression language of the v2 numerical operations
//! (`docs/THEME_NUMERIC.md`).
//!
//! A superset of the frozen `formula` grammar (numbers, variables, `+ - * / ^`,
//! parentheses) with functions and constants, compiled once and evaluated
//! many times:
//!
//! - functions: `sin cos tan asin acos atan sinh cosh tanh asinh acosh atanh
//!   exp ln log10 log2 sqrt cbrt abs floor ceil sign`, and `atan2(y, x)`,
//!   `hypot(a, b)`, `pow(a, b)`, `log(x, base)`, `min(...)`, `max(...)`;
//! - constants `pi` and `e` (a variable of the same name takes precedence);
//! - `^` is right-associative and binds tighter than unary minus, as in
//!   mathematics: `-x^2` is `-(x^2)` and `2^-1` is 0.5. (The frozen `formula`
//!   grammar reads `-2^2` as 4; see `KNOWN_ISSUES.md`.)
//!
//! Errors: `EXPR` syntax, `VAR` unknown name or function, `ARG` wrong number
//! of function arguments, `DIV0` division by zero, `NONFINITE` a non-finite
//! result, `LIMIT` longer than 4,096 bytes or nested deeper than 64.

use std::collections::HashMap;

pub const MAX_LEN: usize = 4_096;
pub const MAX_DEPTH: usize = 64;

#[derive(Clone, Copy, Debug)]
enum Func {
    Sin, Cos, Tan, Asin, Acos, Atan, Sinh, Cosh, Tanh, Asinh, Acosh, Atanh,
    Exp, Ln, Log10, Log2, Sqrt, Cbrt, Abs, Floor, Ceil, Sign,
    Atan2, Hypot, Pow, Log, Min, Max,
}

impl Func {
    fn lookup(name: &str) -> Option<(Func, usize, usize)> {
        use Func::*;
        // (function, min args, max args)
        Some(match name {
            "sin" => (Sin, 1, 1), "cos" => (Cos, 1, 1), "tan" => (Tan, 1, 1),
            "asin" => (Asin, 1, 1), "acos" => (Acos, 1, 1), "atan" => (Atan, 1, 1),
            "sinh" => (Sinh, 1, 1), "cosh" => (Cosh, 1, 1), "tanh" => (Tanh, 1, 1),
            "asinh" => (Asinh, 1, 1), "acosh" => (Acosh, 1, 1), "atanh" => (Atanh, 1, 1),
            "exp" => (Exp, 1, 1), "ln" => (Ln, 1, 1), "log10" => (Log10, 1, 1), "log2" => (Log2, 1, 1),
            "sqrt" => (Sqrt, 1, 1), "cbrt" => (Cbrt, 1, 1), "abs" => (Abs, 1, 1),
            "floor" => (Floor, 1, 1), "ceil" => (Ceil, 1, 1), "sign" => (Sign, 1, 1),
            "atan2" => (Atan2, 2, 2), "hypot" => (Hypot, 2, 2), "pow" => (Pow, 2, 2), "log" => (Log, 2, 2),
            "min" => (Min, 1, 64), "max" => (Max, 1, 64),
            _ => return None,
        })
    }

    fn apply(self, a: &[f64]) -> Result<f64, &'static str> {
        use Func::*;
        let x = a[0];
        Ok(match self {
            Sin => x.sin(), Cos => x.cos(), Tan => x.tan(),
            Asin => x.asin(), Acos => x.acos(), Atan => x.atan(),
            Sinh => x.sinh(), Cosh => x.cosh(), Tanh => x.tanh(),
            Asinh => x.asinh(), Acosh => x.acosh(), Atanh => x.atanh(),
            Exp => x.exp(), Ln => x.ln(), Log10 => x.log10(), Log2 => x.log2(),
            Sqrt => x.sqrt(), Cbrt => x.cbrt(), Abs => x.abs(),
            Floor => x.floor(), Ceil => x.ceil(),
            Sign => if x > 0.0 { 1.0 } else if x < 0.0 { -1.0 } else { 0.0 },
            Atan2 => x.atan2(a[1]),
            Hypot => x.hypot(a[1]),
            Pow => x.powf(a[1]),
            Log => x.ln() / a[1].ln(),
            Min => a.iter().copied().fold(f64::INFINITY, f64::min),
            Max => a.iter().copied().fold(f64::NEG_INFINITY, f64::max),
        })
    }
}

#[derive(Clone, Debug)]
enum Node {
    Num(f64),
    Slot(usize),
    Neg(Box<Node>),
    Add(Box<Node>, Box<Node>),
    Sub(Box<Node>, Box<Node>),
    Mul(Box<Node>, Box<Node>),
    Div(Box<Node>, Box<Node>),
    Pow(Box<Node>, Box<Node>),
    Call(Func, Vec<Node>),
}

/// A compiled expression over named slots (the loop variables).
#[derive(Clone, Debug)]
pub struct Compiled {
    root: Node,
}

impl Compiled {
    /// Compile `expr` with loop variables `slots` (values supplied to
    /// [`Compiled::eval`] in this order) and fixed values `vars`.
    pub fn new(expr: &str, slots: &[&str], vars: &HashMap<String, f64>) -> Result<Compiled, &'static str> {
        if expr.len() > MAX_LEN {
            return Err("LIMIT");
        }
        let mut p = Parser { s: expr.as_bytes(), pos: 0, depth: 0, slots, vars };
        let root = p.expr()?;
        p.ws();
        if p.pos != p.s.len() {
            return Err("EXPR");
        }
        Ok(Compiled { root })
    }

    pub fn eval(&self, values: &[f64]) -> Result<f64, &'static str> {
        let v = eval(&self.root, values)?;
        if v.is_finite() { Ok(v) } else { Err("NONFINITE") }
    }
}

fn eval(n: &Node, v: &[f64]) -> Result<f64, &'static str> {
    Ok(match n {
        Node::Num(x) => *x,
        Node::Slot(i) => v[*i],
        Node::Neg(a) => -eval(a, v)?,
        Node::Add(a, b) => eval(a, v)? + eval(b, v)?,
        Node::Sub(a, b) => eval(a, v)? - eval(b, v)?,
        Node::Mul(a, b) => eval(a, v)? * eval(b, v)?,
        Node::Div(a, b) => {
            let d = eval(b, v)?;
            if d == 0.0 {
                return Err("DIV0");
            }
            eval(a, v)? / d
        }
        Node::Pow(a, b) => eval(a, v)?.powf(eval(b, v)?),
        Node::Call(f, args) => {
            let mut xs = [0.0f64; 64];
            for (i, a) in args.iter().enumerate() {
                xs[i] = eval(a, v)?;
            }
            f.apply(&xs[..args.len()])?
        }
    })
}

struct Parser<'a> {
    s: &'a [u8],
    pos: usize,
    depth: usize,
    slots: &'a [&'a str],
    vars: &'a HashMap<String, f64>,
}

impl Parser<'_> {
    fn ws(&mut self) {
        while self.pos < self.s.len() && self.s[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&mut self) -> Option<u8> {
        self.ws();
        self.s.get(self.pos).copied()
    }

    fn eat(&mut self, b: u8) -> bool {
        if self.peek() == Some(b) {
            self.pos += 1;
            true
        } else {
            false
        }
    }

    fn deeper(&mut self) -> Result<(), &'static str> {
        self.depth += 1;
        if self.depth > MAX_DEPTH { Err("LIMIT") } else { Ok(()) }
    }

    fn expr(&mut self) -> Result<Node, &'static str> {
        self.deeper()?;
        let mut left = self.term()?;
        loop {
            if self.eat(b'+') {
                left = Node::Add(Box::new(left), Box::new(self.term()?));
            } else if self.eat(b'-') {
                left = Node::Sub(Box::new(left), Box::new(self.term()?));
            } else {
                break;
            }
        }
        self.depth -= 1;
        Ok(left)
    }

    fn term(&mut self) -> Result<Node, &'static str> {
        let mut left = self.unary()?;
        loop {
            if self.eat(b'*') {
                left = Node::Mul(Box::new(left), Box::new(self.unary()?));
            } else if self.eat(b'/') {
                left = Node::Div(Box::new(left), Box::new(self.unary()?));
            } else {
                break;
            }
        }
        Ok(left)
    }

    fn unary(&mut self) -> Result<Node, &'static str> {
        self.deeper()?;
        let n = if self.eat(b'-') {
            Node::Neg(Box::new(self.unary()?))
        } else if self.eat(b'+') {
            self.unary()?
        } else {
            self.power()?
        };
        self.depth -= 1;
        Ok(n)
    }

    /// primary ('^' unary)?, right-associative through `unary`.
    fn power(&mut self) -> Result<Node, &'static str> {
        let base = self.primary()?;
        if self.eat(b'^') {
            let exp = self.unary()?;
            return Ok(Node::Pow(Box::new(base), Box::new(exp)));
        }
        Ok(base)
    }

    fn primary(&mut self) -> Result<Node, &'static str> {
        match self.peek() {
            Some(b'(') => {
                self.pos += 1;
                let n = self.expr()?;
                if !self.eat(b')') {
                    return Err("EXPR");
                }
                Ok(n)
            }
            Some(b) if b.is_ascii_digit() || b == b'.' => self.number(),
            Some(b) if b.is_ascii_alphabetic() || b == b'_' => {
                let start = self.pos;
                while self.pos < self.s.len() && (self.s[self.pos].is_ascii_alphanumeric() || self.s[self.pos] == b'_') {
                    self.pos += 1;
                }
                let name = std::str::from_utf8(&self.s[start..self.pos]).map_err(|_| "EXPR")?;
                if self.peek() == Some(b'(') {
                    self.pos += 1;
                    let (f, lo, hi) = Func::lookup(name).ok_or("VAR")?;
                    let mut args = Vec::new();
                    if !self.eat(b')') {
                        loop {
                            args.push(self.expr()?);
                            if self.eat(b')') {
                                break;
                            }
                            if !self.eat(b',') {
                                return Err("EXPR");
                            }
                        }
                    }
                    if args.len() < lo || args.len() > hi {
                        return Err("ARG");
                    }
                    return Ok(Node::Call(f, args));
                }
                if let Some(i) = self.slots.iter().position(|s| *s == name) {
                    return Ok(Node::Slot(i));
                }
                if let Some(v) = self.vars.get(name) {
                    return Ok(Node::Num(*v));
                }
                match name {
                    "pi" => Ok(Node::Num(std::f64::consts::PI)),
                    "e" => Ok(Node::Num(std::f64::consts::E)),
                    _ => Err("VAR"),
                }
            }
            _ => Err("EXPR"),
        }
    }

    /// Digits with an optional point and exponent, as the frozen grammar.
    fn number(&mut self) -> Result<Node, &'static str> {
        let start = self.pos;
        while self.pos < self.s.len() {
            let b = self.s[self.pos];
            let sign_ok = (b == b'+' || b == b'-') && self.pos > start && matches!(self.s[self.pos - 1], b'e' | b'E');
            if b.is_ascii_digit() || b == b'.' || b == b'e' || b == b'E' || sign_ok {
                self.pos += 1;
            } else {
                break;
            }
        }
        let text = std::str::from_utf8(&self.s[start..self.pos]).map_err(|_| "EXPR")?;
        let x: f64 = text.parse().map_err(|_| "EXPR")?;
        if !x.is_finite() {
            return Err("NONFINITE");
        }
        Ok(Node::Num(x))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ev(e: &str) -> Result<f64, &'static str> {
        Compiled::new(e, &["x"], &HashMap::new())?.eval(&[2.0])
    }

    #[test]
    fn grammar() {
        assert_eq!(ev("-2^2"), Ok(-4.0));
        assert_eq!(ev("-x^2"), Ok(-4.0));
        assert_eq!(ev("2^-1"), Ok(0.5));
        assert_eq!(ev("2^3^2"), Ok(512.0));
        assert_eq!(ev("2*-3"), Ok(-6.0));
        assert_eq!(ev("--2"), Ok(2.0));
        assert_eq!(ev(".5+1."), Ok(1.5));
        assert_eq!(ev("1.5e2 + 1E-1"), Ok(150.1));
        assert_eq!(ev("(1 + x) * 3 / 2 - 1"), Ok(3.5));
        assert_eq!(ev("2 3"), Err("EXPR"));
        assert_eq!(ev("1/0"), Err("DIV0"));
        assert_eq!(ev("1e400"), Err("NONFINITE"));
        assert_eq!(ev("y"), Err("VAR"));
        assert_eq!(ev("foo(1)"), Err("VAR"));
        assert_eq!(ev("sin(1, 2)"), Err("ARG"));
        assert_eq!(ev("(1"), Err("EXPR"));
        assert_eq!(ev(&"(".repeat(70)), Err("LIMIT"));
    }

    #[test]
    fn functions_and_constants() {
        assert_eq!(ev("sin(pi/2)"), Ok(1.0));
        assert_eq!(ev("exp(-x^2)"), Ok((-4.0f64).exp()));
        assert_eq!(ev("ln(e)"), Ok(1.0));
        assert!((ev("log(8, 2)").unwrap() - 3.0).abs() < 1e-15);
        assert_eq!(ev("atan2(1, 1)*4"), Ok(std::f64::consts::PI));
        assert_eq!(ev("max(1, x, -3) + min(4, 5)"), Ok(6.0));
        assert_eq!(ev("sqrt(-1)"), Err("NONFINITE"));
        assert_eq!(ev("sign(-x) + abs(-3) + floor(2.7) + ceil(2.1)"), Ok(7.0));
        let mut vars = HashMap::new();
        vars.insert("e".to_owned(), 0.5);
        assert_eq!(Compiled::new("e*x", &["x"], &vars).unwrap().eval(&[4.0]), Ok(2.0));
    }
}
