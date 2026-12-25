//! Yekaterina MCP server entry point.
//!
//! v1.1 moved the module set into `src/lib.rs` so the engine can be benchmarked
//! and tested in-process. This binary is otherwise unchanged from v1.0.0: same
//! runtime, same transport, same service.
//!
//! v2.2 puts a line filter between stdin and the MCP service: a line that is
//! not JSON (malformed, or a number outside f64 such as 1e400) used to be
//! dropped by the transport without a reply, so the client waited for its
//! timeout. Such a line now gets a JSON-RPC parse error (-32700); every other
//! line reaches the service unchanged.
//!
//! v2.15: the filter checks a line without building it in memory (`json_check`),
//! and a line that is not UTF-8 gets the same parse error and the server
//! keeps reading. Before, it ended the input loop: the server exited with
//! code 0 and the requests after that line were never answered.
//!
//! v2.17: the service reads through the filter directly (`LineFilter`).

use std::io::Write;
use std::pin::Pin;
use std::sync::{Arc, Mutex};
use std::task::{Context, Poll};

use rmcp::ServiceExt;
use tokio::io::{AsyncBufRead, BufReader, ReadBuf};
use yekaterina::{install, json_check, pool, server::Yekaterina, storage};

/// Workers used when nothing is configured.
///
/// v1.1 ships single-worker by default. Compatibility and predictability come
/// first: parallel execution stays opt-in until the 1/2/4/8 scaling data,
/// determinism stress runs and RSS measurements are all complete. Raising this
/// is a deliberate release decision, not a default to drift into.
const DEFAULT_WORKERS: usize = 1;

/// Resolve the worker count from `--workers N|auto`, else `YEKATERINA_WORKERS`,
/// else [`DEFAULT_WORKERS`].
///
/// Unparseable input is a hard error rather than a silent fallback: a client
/// that asked for four workers and got one should be told.
fn configured_workers() -> Result<usize, String> {
    let args: Vec<String> = std::env::args().collect();
    if let Some(pos) = args.iter().position(|a| a == "--workers") {
        let value = args
            .get(pos + 1)
            .ok_or_else(|| "--workers requires a value (N or 'auto')".to_string())?;
        return pool::resolve_workers(value);
    }
    if let Some(rest) = args.iter().find_map(|a| a.strip_prefix("--workers=")) {
        return pool::resolve_workers(rest);
    }
    match std::env::var("YEKATERINA_WORKERS") {
        Ok(value) => pool::resolve_workers(&value),
        Err(_) => Ok(DEFAULT_WORKERS),
    }
}

const USAGE: &str = "\
Yekaterina - deterministic compute engine for LLM agents over MCP (stdio).

Usage:
  yekaterina [--workers N|auto]   run the MCP server on stdin/stdout
  yekaterina selftest             check fixed operations against known values
  yekaterina install [host]       add this program to the MCP configuration of a host
  yekaterina uninstall [host]     remove that entry
  yekaterina doctor               check the program, its store and the hosts
  yekaterina --version            print the version
  yekaterina --help               print this help

Hosts: claude-desktop, claude-code, codex; without one, every host found.
install and uninstall take --dry-run (show the change only) and --config PATH
(another file, with a host); install takes --print (show the entry to paste).
A changed file is copied beside itself first; other entries are not touched.

Environment: YEKATERINA_WORKERS=N|auto sets the worker count.";

/// Command-line actions that do not start the server. They print to stdout
/// and exit; the MCP server itself never writes anything but protocol there.
fn command_line_action() -> Option<i32> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.first().map(String::as_str) {
        Some("--version") | Some("-V") => {
            println!(
                "yekaterina {} ({} operations, 3 MCP tools, MCP initialize 1.0.0)",
                env!("CARGO_PKG_VERSION"),
                yekaterina::registry::OPERATIONS.iter().count()
            );
            Some(0)
        }
        Some("--help") | Some("-h") => {
            println!("{USAGE}");
            Some(0)
        }
        Some("selftest") => {
            let outcomes = yekaterina::selftest::run();
            let failed = outcomes.iter().filter(|o| !o.passed).count();
            for o in &outcomes {
                println!("{} {:<26} {}", if o.passed { "PASS" } else { "FAIL" }, o.op, o.detail);
            }
            println!(
                "selftest: {} of {} checks passed (yekaterina {})",
                outcomes.len() - failed,
                outcomes.len(),
                env!("CARGO_PKG_VERSION")
            );
            Some(if failed == 0 { 0 } else { 1 })
        }
        Some(action @ ("install" | "uninstall")) => {
            Some(install::run(action == "install", &args[1..], &install::Places::from_env()))
        }
        Some("doctor") if args.len() == 1 => {
            Some(install::doctor(&install::Places::from_env(), &storage::default_store_dir()))
        }
        Some(other) if !other.starts_with("--workers") => {
            eprintln!("yekaterina: unknown argument {other:?}\n\n{USAGE}");
            Some(2)
        }
        _ => None,
    }
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    if let Some(code) = command_line_action() {
        std::process::exit(code);
    }
    let workers = match configured_workers() {
        Ok(n) => n,
        Err(message) => {
            // stdout carries the MCP protocol; diagnostics go to stderr.
            eprintln!("yekaterina: {message}");
            std::process::exit(2);
        }
    };
    // The service reads stdin through the line filter and writes to stdout
    // through a line-buffered writer shared with the filter's parse errors, so
    // a reply is never interleaved within another.
    let stdout = Arc::new(Mutex::new(LineOut { pending: Vec::new(), out: std::io::stdout() }));
    let service_out = SharedStdout(stdout.clone());
    let service_in = LineFilter::new(tokio::io::stdin(), stdout);

    let service = Yekaterina::with_workers(workers).serve((service_in, service_out)).await?;
    service.waiting().await?;
    Ok(())
}

/// stdin with only the lines the service can read: a line that is not JSON or
/// not UTF-8 is answered here and left out. Until v2.17 this was a task of its
/// own that passed each line through an in-memory pipe, so every request paid
/// for one more copy and one more task switch.
struct LineFilter<R> {
    input: BufReader<R>,
    /// The line being read, then the checked line being handed on from `sent`.
    line: Vec<u8>,
    sent: usize,
    checked: bool,
    ended: bool,
    replies: Arc<Mutex<LineOut>>,
}

/// Large requests arrive in pieces of up to this size; each piece costs a trip
/// to the thread that reads stdin.
const INPUT_BUFFER: usize = 1 << 16;

impl<R: tokio::io::AsyncRead + Unpin> LineFilter<R> {
    fn new(input: R, replies: Arc<Mutex<LineOut>>) -> Self {
        let input = BufReader::with_capacity(INPUT_BUFFER, input);
        LineFilter { input, line: Vec::new(), sent: 0, checked: false, ended: false, replies }
    }

    /// Check the whole line in `line`: true when the service should get it.
    /// Lines are read as bytes: a line that is not UTF-8 used to end the
    /// server without a word (until v2.15).
    fn check(&mut self) -> bool {
        if self.line.last() == Some(&b'\n') {
            self.line.pop();
            if self.line.last() == Some(&b'\r') {
                self.line.pop();
            }
        }
        let reply = match std::str::from_utf8(&self.line) {
            // A full parse that keeps nothing (json_check): the service parses
            // the line again, so building a Value here did the work twice.
            Ok(line) if line.trim().is_empty() || json_check::is_value(line) => {
                self.line.push(b'\n');
                return true;
            }
            Ok(line) => parse_error(line),
            Err(_) => not_utf8_error(&String::from_utf8_lossy(&self.line)),
        };
        let mut out = self.replies.lock().unwrap_or_else(|e| e.into_inner());
        let _ = out.line(reply.as_bytes());
        false
    }
}

impl<R: tokio::io::AsyncRead + Unpin> tokio::io::AsyncRead for LineFilter<R> {
    fn poll_read(self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &mut ReadBuf<'_>) -> Poll<std::io::Result<()>> {
        let this = self.get_mut();
        loop {
            if this.checked {
                let n = (this.line.len() - this.sent).min(buf.remaining());
                buf.put_slice(&this.line[this.sent..this.sent + n]);
                this.sent += n;
                if this.sent == this.line.len() {
                    this.line.clear();
                    this.sent = 0;
                    this.checked = false;
                }
                return Poll::Ready(Ok(()));
            }
            if this.ended {
                return Poll::Ready(Ok(()));
            }
            let available = match Pin::new(&mut this.input).poll_fill_buf(cx) {
                Poll::Pending => return Poll::Pending,
                // A read error ends the input, as the end of the stream does.
                Poll::Ready(read) => read.unwrap_or_default(),
            };
            let used = if available.is_empty() {
                this.ended = true;
                0
            } else {
                available.iter().position(|&b| b == b'\n').map_or(available.len(), |at| at + 1)
            };
            this.line.extend_from_slice(&available[..used]);
            Pin::new(&mut this.input).consume(used);
            let whole = if this.ended { !this.line.is_empty() } else { this.line.last() == Some(&b'\n') };
            if whole {
                this.checked = this.check();
                if !this.checked {
                    this.line.clear();
                }
            }
        }
    }
}

/// stdout with whole-line writes: bytes from the service are held until a
/// newline, then written and flushed under the lock that parse-error replies
/// also take.
struct LineOut {
    pending: Vec<u8>,
    out: std::io::Stdout,
}

impl LineOut {
    fn line(&mut self, bytes: &[u8]) -> std::io::Result<()> {
        let mut lock = self.out.lock();
        lock.write_all(bytes)?;
        lock.write_all(b"\n")?;
        lock.flush()
    }

    fn push(&mut self, bytes: &[u8]) -> std::io::Result<()> {
        self.pending.extend_from_slice(bytes);
        if let Some(end) = self.pending.iter().rposition(|&b| b == b'\n') {
            let mut lock = self.out.lock();
            lock.write_all(&self.pending[..=end])?;
            lock.flush()?;
            self.pending.drain(..=end);
        }
        Ok(())
    }
}

struct SharedStdout(Arc<Mutex<LineOut>>);

impl tokio::io::AsyncWrite for SharedStdout {
    fn poll_write(self: Pin<&mut Self>, _: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        let mut out = self.0.lock().unwrap_or_else(|e| e.into_inner());
        Poll::Ready(out.push(buf).map(|()| buf.len()))
    }

    fn poll_flush(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        Poll::Ready(Ok(()))
    }

    fn poll_shutdown(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        let mut out = self.0.lock().unwrap_or_else(|e| e.into_inner());
        let rest = std::mem::take(&mut out.pending);
        Poll::Ready(if rest.is_empty() { Ok(()) } else { out.line(&rest) })
    }
}

/// JSON-RPC 2.0 parse error for a line that is not JSON. The id is recovered
/// when the line names one plainly (`"id": 7` or `"id": "abc"`), so the
/// client can match the reply; otherwise it is null, as the spec requires.
fn parse_error(line: &str) -> String {
    serde_json::json!({
        "jsonrpc": "2.0",
        "id": request_id(line),
        "error": {"code": -32700, "message": "Parse error: the request is not valid JSON (numbers must fit in f64)"},
    })
    .to_string()
}

/// The parse error for a line that is not UTF-8 (JSON text must be); the id is
/// recovered from the readable part of the line when it is plainly written.
fn not_utf8_error(lossy_line: &str) -> String {
    serde_json::json!({
        "jsonrpc": "2.0",
        "id": request_id(lossy_line),
        "error": {"code": -32700, "message": "Parse error: the request is not valid UTF-8"},
    })
    .to_string()
}

fn request_id(line: &str) -> serde_json::Value {
    let Some(at) = line.find("\"id\"") else { return serde_json::Value::Null };
    let rest = line[at + 4..].trim_start();
    let Some(rest) = rest.strip_prefix(':') else { return serde_json::Value::Null };
    let rest = rest.trim_start();
    if let Some(body) = rest.strip_prefix('"') {
        return match body.find('"') {
            Some(end) if !body[..end].contains('\\') => serde_json::Value::String(body[..end].to_owned()),
            _ => serde_json::Value::Null,
        };
    }
    let digits: String = rest.chars().take_while(|c| c.is_ascii_digit() || *c == '-').collect();
    digits.parse::<i64>().map(serde_json::Value::from).unwrap_or(serde_json::Value::Null)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::io::AsyncReadExt;

    /// What the service reads when stdin delivers `input` in pieces of `piece` bytes.
    async fn filtered(input: &[u8], piece: usize, take: usize) -> Vec<u8> {
        let (mut to, from) = tokio::io::duplex(piece);
        let input = input.to_vec();
        tokio::spawn(async move {
            let _ = tokio::io::AsyncWriteExt::write_all(&mut to, &input).await;
        });
        let out = Arc::new(Mutex::new(LineOut { pending: Vec::new(), out: std::io::stdout() }));
        let mut filter = LineFilter::new(from, out);
        let (mut all, mut buf) = (Vec::new(), vec![0u8; take]);
        loop {
            match filter.read(&mut buf).await {
                Ok(0) | Err(_) => return all,
                Ok(n) => all.extend_from_slice(&buf[..n]),
            }
        }
    }

    #[tokio::test]
    async fn the_service_gets_the_json_lines_and_nothing_else() {
        let input = b"{\"a\": 1}\r\nnot json\n\n[1, 2]\n\xff\xfe\n{\"b\": \"\xec\x98\x88\"}\n1e400\n{\"last\": true}";
        let want = b"{\"a\": 1}\n\n[1, 2]\n{\"b\": \"\xec\x98\x88\"}\n{\"last\": true}\n";
        for piece in [1, 3, 7, 4096] {
            for take in [1, 5, 8192] {
                assert_eq!(filtered(input, piece, take).await, want, "{piece} {take}");
            }
        }
        assert!(filtered(b"", 16, 16).await.is_empty());
    }

    #[tokio::test]
    async fn a_line_longer_than_the_buffers_is_whole() {
        let line = format!("[{}1]\n", "1,".repeat(200_000));
        assert_eq!(filtered(line.as_bytes(), 5000, 8192).await, line.as_bytes());
    }
}
