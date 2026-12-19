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

use rmcp::ServiceExt;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::sync::mpsc;
use yekaterina::{pool, server::Yekaterina};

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
  yekaterina --version            print the version
  yekaterina --help               print this help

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
    // stdin -> filter -> service input; service output and parse errors ->
    // one writer -> stdout, so replies are never interleaved within a line.
    let (mut to_service, service_in) = tokio::io::duplex(1 << 20);
    let (service_out, from_service) = tokio::io::duplex(1 << 20);
    let (lines_tx, mut lines_rx) = mpsc::unbounded_channel::<Vec<u8>>();

    let writer = tokio::spawn(async move {
        let mut stdout = tokio::io::stdout();
        while let Some(line) = lines_rx.recv().await {
            if stdout.write_all(&line).await.is_err() || stdout.flush().await.is_err() {
                break;
            }
        }
    });
    let replies = lines_tx.clone();
    tokio::spawn(async move {
        let mut lines = BufReader::new(from_service).lines();
        while let Ok(Some(line)) = lines.next_line().await {
            let mut bytes = line.into_bytes();
            bytes.push(b'\n');
            if replies.send(bytes).is_err() {
                break;
            }
        }
    });
    tokio::spawn(async move {
        let mut lines = BufReader::new(tokio::io::stdin()).lines();
        while let Ok(Some(line)) = lines.next_line().await {
            if line.trim().is_empty() || serde_json::from_str::<serde_json::Value>(&line).is_ok() {
                let mut bytes = line.into_bytes();
                bytes.push(b'\n');
                if to_service.write_all(&bytes).await.is_err() {
                    break;
                }
            } else {
                let mut reply = parse_error(&line).into_bytes();
                reply.push(b'\n');
                if lines_tx.send(reply).is_err() {
                    break;
                }
            }
        }
        let _ = to_service.shutdown().await;
    });

    let service = Yekaterina::with_workers(workers).serve((service_in, service_out)).await?;
    service.waiting().await?;
    let _ = writer.await;
    Ok(())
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
