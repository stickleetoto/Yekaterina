//! Yekaterina MCP server entry point.
//!
//! v1.1 moved the module set into `src/lib.rs` so the engine can be benchmarked
//! and tested in-process. This binary is otherwise unchanged from v1.0.0: same
//! runtime, same transport, same service.
//!
//! Since v2.21 stdin and stdout are read and written by `stdio`.

use rmcp::ServiceExt;
use yekaterina::{install, pool, server::Yekaterina, stdio, storage};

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
    let service = Yekaterina::with_workers(workers).serve(stdio::Stdio::start()?).await?;
    service.waiting().await?;
    Ok(())
}
