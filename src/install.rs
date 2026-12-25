//! `yekaterina install`, `uninstall` and `doctor`: the MCP entry of this binary
//! in the configuration of Claude Desktop, Claude Code and Codex.
//!
//! The file belongs to the user and holds other servers, settings and sometimes
//! keys, so it is edited as text: every byte outside the one entry stays as it
//! was. A file that cannot be read with certainty is reported and left alone.
//! Before a change the old file is copied beside itself, and the new one is
//! written to a temporary file and renamed into place.

use std::fmt::Write as _;
use std::io::Write as _;
use std::path::{Path, PathBuf};

use serde_json::Value;

/// Name of the entry this module writes and removes. No other entry is touched.
pub const ENTRY: &str = "yekaterina";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Host {
    ClaudeDesktop,
    ClaudeCode,
    Codex,
}

impl Host {
    pub const ALL: [Host; 3] = [Host::ClaudeDesktop, Host::ClaudeCode, Host::Codex];

    pub fn id(self) -> &'static str {
        match self {
            Host::ClaudeDesktop => "claude-desktop",
            Host::ClaudeCode => "claude-code",
            Host::Codex => "codex",
        }
    }

    fn parse(text: &str) -> Option<Host> {
        Host::ALL.into_iter().find(|h| h.id() == text)
    }
}

/// The environment the configuration paths are derived from.
#[derive(Default)]
pub struct Places {
    pub home: Option<PathBuf>,
    pub appdata: Option<PathBuf>,
    pub xdg_config: Option<PathBuf>,
    pub claude_config_dir: Option<PathBuf>,
    pub codex_home: Option<PathBuf>,
}

impl Places {
    pub fn from_env() -> Self {
        let var = |name: &str| std::env::var_os(name).filter(|v| !v.is_empty()).map(PathBuf::from);
        Places {
            home: if cfg!(windows) { var("USERPROFILE").or_else(|| var("HOME")) } else { var("HOME") },
            appdata: var("APPDATA"),
            xdg_config: var("XDG_CONFIG_HOME"),
            claude_config_dir: var("CLAUDE_CONFIG_DIR"),
            codex_home: var("CODEX_HOME"),
        }
    }

    pub fn config(&self, host: Host) -> Option<PathBuf> {
        let home = |tail: &str| self.home.as_ref().map(|h| h.join(tail));
        match host {
            Host::ClaudeDesktop => {
                let base = if cfg!(windows) {
                    self.appdata.clone()
                } else if cfg!(target_os = "macos") {
                    home("Library/Application Support")
                } else {
                    self.xdg_config.clone().or_else(|| home(".config"))
                };
                base.map(|b| b.join("Claude").join("claude_desktop_config.json"))
            }
            Host::ClaudeCode => match &self.claude_config_dir {
                Some(dir) => Some(dir.join(".claude.json")),
                None => home(".claude.json"),
            },
            Host::Codex => match &self.codex_home {
                Some(dir) => Some(dir.join("config.toml")),
                None => home(".codex").map(|d| d.join("config.toml")),
            },
        }
    }

    /// Whether the host seems to be on this machine. The Claude Code file sits
    /// directly in the home directory, so there the file itself is the sign.
    fn present(&self, host: Host) -> bool {
        self.config(host).is_some_and(|p| match host {
            Host::ClaudeCode => p.is_file(),
            _ => p.is_file() || p.parent().is_some_and(Path::is_dir),
        })
    }
}

// ---------------------------------------------------------------------------
// JSON
// ---------------------------------------------------------------------------

struct Member {
    key: String,
    key_start: usize,
    value_start: usize,
    value_end: usize,
}

fn skip_space(b: &[u8], mut i: usize) -> usize {
    while i < b.len() && matches!(b[i], b' ' | b'\t' | b'\r' | b'\n') {
        i += 1;
    }
    i
}

fn skip_string(b: &[u8], mut i: usize) -> usize {
    i += 1;
    while b[i] != b'"' {
        i += if b[i] == b'\\' { 2 } else { 1 };
    }
    i + 1
}

fn skip_value(b: &[u8], mut i: usize) -> usize {
    match b[i] {
        b'"' => skip_string(b, i),
        b'{' | b'[' => {
            let mut depth = 0usize;
            loop {
                match b[i] {
                    b'"' => {
                        i = skip_string(b, i);
                        continue;
                    }
                    b'{' | b'[' => depth += 1,
                    b'}' | b']' => depth -= 1,
                    _ => {}
                }
                i += 1;
                if depth == 0 {
                    return i;
                }
            }
        }
        _ => {
            while i < b.len() && !matches!(b[i], b',' | b'}' | b']' | b' ' | b'\t' | b'\r' | b'\n') {
                i += 1;
            }
            i
        }
    }
}

/// Members of the object that starts at `open`, and the position of its `}`.
/// `text` has been accepted by serde_json, so the scan cannot run off its end.
fn members(text: &str, open: usize) -> (Vec<Member>, usize) {
    let b = text.as_bytes();
    let mut list = Vec::new();
    let mut i = skip_space(b, open + 1);
    while b[i] != b'}' {
        let key_start = i;
        i = skip_string(b, i);
        let key = serde_json::from_str(&text[key_start..i]).unwrap_or_default();
        let value_start = skip_space(b, skip_space(b, i) + 1);
        let value_end = skip_value(b, value_start);
        list.push(Member { key, key_start, value_start, value_end });
        i = skip_space(b, value_end);
        if b[i] == b',' {
            i = skip_space(b, i + 1);
        }
    }
    (list, i)
}

fn only<'a>(list: &'a [Member], key: &str) -> Result<Option<&'a Member>, String> {
    let mut found = list.iter().filter(|m| m.key == key);
    let first = found.next();
    if found.next().is_some() {
        return Err(format!("the key {key:?} appears twice"));
    }
    Ok(first)
}

struct JsonFile {
    value: Value,
    root: usize,
}

/// `None` for a file without content (new or empty).
fn json_file(text: &str) -> Result<Option<JsonFile>, String> {
    let body = text.strip_prefix('\u{feff}').unwrap_or(text);
    if body.trim().is_empty() {
        return Ok(None);
    }
    let value: Value = serde_json::from_str(body).map_err(|e| format!("not valid JSON ({e})"))?;
    if !value.is_object() {
        return Err("the top level is not a JSON object".into());
    }
    let root = skip_space(text.as_bytes(), text.len() - body.len());
    Ok(Some(JsonFile { value, root }))
}

/// Line ending and indentation of one level, or `None` for a one-line file.
fn json_style(text: &str, root: usize) -> Option<(&'static str, String)> {
    let nl = if text.contains("\r\n") { "\r\n" } else { "\n" };
    let after = &text[root + 1..];
    if !after.contains('\n') {
        // `{}` alone gets the usual layout; other one-line files stay one line.
        return after.trim_start().starts_with('}').then(|| (nl, "  ".to_string()));
    }
    let first = after.trim_start_matches([' ', '\t', '\r', '\n']);
    let lead = &after[..after.len() - first.len()];
    let indent = lead.rsplit('\n').next().unwrap_or("");
    Some((nl, if indent.is_empty() || !lead.contains('\n') { "  ".into() } else { indent.into() }))
}

fn insert_member(text: &str, open: usize, key: &str, value: &str, depth: usize, style: &Option<(&str, String)>) -> String {
    let (list, close) = members(text, open);
    let mut add = String::new();
    let at = match list.last() {
        Some(last) => {
            add.push(',');
            last.value_end
        }
        None => open + 1,
    };
    match style {
        Some((nl, unit)) => {
            let _ = write!(add, "{nl}{}{key:?}: {value}", unit.repeat(depth));
        }
        None => {
            let _ = write!(add, "{key:?}:{value}");
        }
    }
    let mut rest = text[at..].to_string();
    if list.is_empty() {
        let tail = style.as_ref().map(|(nl, unit)| format!("{nl}{}", unit.repeat(depth - 1))).unwrap_or_default();
        rest = tail + &text[close..];
    }
    format!("{}{add}{rest}", &text[..at])
}

fn json_install(text: &str, exe: &str) -> Result<String, String> {
    let command = Value::from(exe).to_string();
    let text = if json_file(text)?.is_none() { format!("{}{{}}\n", if text.starts_with('\u{feff}') { "\u{feff}" } else { "" }) } else { text.to_string() };
    let Some(file) = json_file(&text)? else { return Err("not valid JSON".into()) };
    let style = json_style(&text, file.root);
    let (top, _) = members(&text, file.root);
    let entry = |depth: usize| match &style {
        Some((nl, u)) => format!("{{{nl}{}\"command\": {command}{nl}{}}}", u.repeat(depth + 1), u.repeat(depth)),
        None => format!("{{\"command\":{command}}}"),
    };
    let Some(servers) = only(&top, "mcpServers")? else {
        let block = match &style {
            Some((nl, u)) => format!("{{{nl}{}{ENTRY:?}: {}{nl}{u}}}", u.repeat(2), entry(2)),
            None => format!("{{{ENTRY:?}:{}}}", entry(2)),
        };
        return Ok(insert_member(&text, file.root, "mcpServers", &block, 1, &style));
    };
    if !file.value["mcpServers"].is_object() {
        return Err("\"mcpServers\" is not an object".into());
    }
    let (list, _) = members(&text, servers.value_start);
    let Some(own) = only(&list, ENTRY)? else {
        return Ok(insert_member(&text, servers.value_start, ENTRY, &entry(2), 2, &style));
    };
    let (start, end) = if file.value["mcpServers"][ENTRY].is_object() {
        let (fields, _) = members(&text, own.value_start);
        match only(&fields, "command")? {
            // Arguments and environment the user added to the entry stay.
            Some(c) => (c.value_start, c.value_end),
            None => return Ok(insert_member(&text, own.value_start, "command", &command, 3, &style)),
        }
    } else {
        return Err(format!("the entry {ENTRY:?} is not an object"));
    };
    Ok(format!("{}{command}{}", &text[..start], &text[end..]))
}

fn json_uninstall(text: &str) -> Result<String, String> {
    let Some(file) = json_file(text)? else { return Ok(text.into()) };
    let (top, _) = members(text, file.root);
    let Some(servers) = only(&top, "mcpServers")? else { return Ok(text.into()) };
    if !file.value["mcpServers"].is_object() {
        return Err("\"mcpServers\" is not an object".into());
    }
    let (list, close) = members(text, servers.value_start);
    if only(&list, ENTRY)?.is_none() {
        return Ok(text.into());
    }
    let at = list.iter().position(|m| m.key == ENTRY).unwrap_or(0);
    let (start, end) = match (at.checked_sub(1).map(|p| &list[p]), list.get(at + 1)) {
        (_, Some(next)) => (list[at].key_start, next.key_start),
        (Some(previous), None) => (previous.value_end, list[at].value_end),
        (None, None) => (servers.value_start + 1, close),
    };
    Ok(format!("{}{}", &text[..start], &text[end..]))
}

fn json_command(text: &str) -> Result<Option<String>, String> {
    let Some(file) = json_file(text)? else { return Ok(None) };
    let entry = &file.value["mcpServers"][ENTRY];
    if entry.is_null() {
        return Ok(None);
    }
    entry["command"].as_str().map(|c| Some(c.to_string())).ok_or_else(|| format!("the entry {ENTRY:?} has no command"))
}

/// The edit must change this entry and nothing else, checked on parsed values.
fn json_only_entry_changed(old: &str, new: &str) -> bool {
    let strip = |text: &str| -> Option<Value> {
        let mut v = match json_file(text).ok()? {
            Some(f) => f.value,
            None => Value::Object(Default::default()),
        };
        if let Some(servers) = v.get_mut("mcpServers").and_then(Value::as_object_mut) {
            servers.remove(ENTRY);
        }
        if v.get("mcpServers").and_then(Value::as_object).is_some_and(|s| s.is_empty()) {
            v.as_object_mut()?.remove("mcpServers");
        }
        Some(v)
    };
    matches!((strip(old), strip(new)), (Some(a), Some(b)) if a == b)
}

// ---------------------------------------------------------------------------
// TOML (Codex). Only what is needed to find one table without misreading the
// rest: strings, brackets, comments and table headers.
// ---------------------------------------------------------------------------

struct Line {
    start: usize,
    end: usize,
}

/// Top-level statements: a value that spans lines is one statement.
fn toml_lines(text: &str) -> Result<Vec<Line>, String> {
    let b = text.as_bytes();
    let (mut i, mut start, mut depth) = (0usize, 0usize, 0usize);
    let mut list = Vec::new();
    if text.starts_with('\u{feff}') {
        i = 3;
        start = 3;
    }
    while i < b.len() {
        match b[i] {
            q @ (b'"' | b'\'') => {
                let triple = b[i..].starts_with(&[q, q, q]);
                let mut j = i + if triple { 3 } else { 1 };
                loop {
                    if j >= b.len() || (!triple && b[j] == b'\n') {
                        return Err("not valid TOML (a string is not closed)".into());
                    }
                    if q == b'"' && b[j] == b'\\' {
                        j += 2;
                    } else if triple && b[j..].starts_with(&[q, q, q]) {
                        j += 3;
                        // Up to two more quotes belong to the string itself.
                        while j < b.len() && b[j] == q {
                            j += 1;
                        }
                        break;
                    } else if !triple && b[j] == q {
                        j += 1;
                        break;
                    } else {
                        j += 1;
                    }
                }
                i = j;
                continue;
            }
            b'#' => {
                while i < b.len() && b[i] != b'\n' {
                    i += 1;
                }
                continue;
            }
            b'[' | b'{' => depth += 1,
            b']' | b'}' => depth = depth.checked_sub(1).ok_or("not valid TOML (brackets do not match)")?,
            b'\n' if depth == 0 => {
                list.push(Line { start, end: i + 1 });
                start = i + 1;
            }
            _ => {}
        }
        i += 1;
    }
    if depth != 0 {
        return Err("not valid TOML (brackets do not match)".into());
    }
    if start < b.len() {
        list.push(Line { start, end: b.len() });
    }
    Ok(list)
}

/// A dotted key at the start of `s`, and what follows it.
fn toml_key(s: &str) -> Option<(Vec<String>, &str)> {
    let mut parts = Vec::new();
    let mut s = s.trim_start_matches([' ', '\t']);
    loop {
        let (part, rest) = match s.chars().next()? {
            '\'' => {
                let end = s[1..].find('\'')? + 1;
                (s[1..end].to_string(), &s[end + 1..])
            }
            '"' => {
                let end = skip_quoted(s)?;
                (serde_json::from_str(&s[..end]).ok()?, &s[end..])
            }
            _ => {
                let end = s.find(|c: char| !(c.is_ascii_alphanumeric() || c == '_' || c == '-')).unwrap_or(s.len());
                if end == 0 {
                    return None;
                }
                (s[..end].to_string(), &s[end..])
            }
        };
        parts.push(part);
        let rest = rest.trim_start_matches([' ', '\t']);
        match rest.strip_prefix('.') {
            Some(next) => s = next.trim_start_matches([' ', '\t']),
            None => return Some((parts, rest)),
        }
    }
}

fn skip_quoted(s: &str) -> Option<usize> {
    let b = s.as_bytes();
    let mut i = 1;
    while i < b.len() {
        match b[i] {
            b'\\' => i += 2,
            b'"' => return Some(i + 1),
            _ => i += 1,
        }
    }
    None
}

struct TomlEntry {
    /// Statements of `[mcp_servers.yekaterina]` and its sub-tables.
    blocks: Vec<std::ops::Range<usize>>,
    /// Index of the header of the table itself, and of its `command`.
    header: Option<usize>,
    command: Option<usize>,
}

fn toml_entry(text: &str, lines: &[Line]) -> Result<TomlEntry, String> {
    let hand = || format!("the entry {ENTRY:?} is written in a form this command does not edit; change it by hand");
    let mut table: Vec<String> = Vec::new();
    let mut found = TomlEntry { blocks: Vec::new(), header: None, command: None };
    let own = |path: &[String]| path.len() >= 2 && path[0] == "mcp_servers" && path[1] == ENTRY;
    for (n, line) in lines.iter().enumerate() {
        let s = text[line.start..line.end].trim();
        if s.is_empty() || s.starts_with('#') {
            continue;
        }
        if let Some(inner) = s.strip_prefix('[') {
            let array = inner.starts_with('[');
            let inner = inner.strip_prefix('[').unwrap_or(inner);
            let (path, rest) = toml_key(inner).ok_or_else(|| format!("not valid TOML (line {})", text[..line.start].matches('\n').count() + 1))?;
            if !rest.starts_with(if array { "]]" } else { "]" }) {
                return Err("not valid TOML (a table header is not closed)".into());
            }
            if own(&path) {
                if array || (path.len() == 2 && found.header.is_some()) {
                    return Err(hand());
                }
                if path.len() == 2 {
                    found.header = Some(n);
                }
                found.blocks.push(n..n + 1);
            }
            table = path;
            continue;
        }
        let (key, rest) = toml_key(s).ok_or_else(|| format!("not valid TOML (line {})", text[..line.start].matches('\n').count() + 1))?;
        if !rest.starts_with('=') {
            return Err(format!("not valid TOML (line {})", text[..line.start].matches('\n').count() + 1));
        }
        if own(&table) {
            if let Some(block) = found.blocks.last_mut() {
                block.end = n + 1;
            }
            if table.len() == 2 && key == ["command"] {
                if found.command.is_some() {
                    return Err("the key \"command\" appears twice".into());
                }
                found.command = Some(n);
            }
            continue;
        }
        let full: Vec<String> = table.iter().cloned().chain(key).collect();
        // `mcp_servers = { ... }` and `yekaterina.command = ...` under a parent.
        if full == ["mcp_servers"] || own(&full) {
            return Err(hand());
        }
    }
    if found.header.is_none() && !found.blocks.is_empty() {
        return Err(hand());
    }
    Ok(found)
}

fn toml_string(s: &str) -> String {
    if !s.contains('\'') && !s.chars().any(char::is_control) { format!("'{s}'") } else { Value::from(s).to_string() }
}

fn toml_install(text: &str, exe: &str) -> Result<String, String> {
    let nl = if text.contains("\r\n") { "\r\n" } else { "\n" };
    let lines = toml_lines(text)?;
    let entry = toml_entry(text, &lines)?;
    let statement = format!("command = {}", toml_string(exe));
    if let Some(n) = entry.command {
        if toml_command(text)?.as_deref() == Some(exe) {
            return Ok(text.into());
        }
        let ending = if text[lines[n].start..lines[n].end].ends_with('\n') { nl } else { "" };
        return Ok(format!("{}{statement}{ending}{}", &text[..lines[n].start], &text[lines[n].end..]));
    }
    if let Some(n) = entry.header {
        let gap = if text[..lines[n].end].ends_with('\n') { "" } else { nl };
        return Ok(format!("{}{gap}{statement}{nl}{}", &text[..lines[n].end], &text[lines[n].end..]));
    }
    let mut out = text.to_string();
    if !out.trim_start_matches('\u{feff}').is_empty() {
        if !out.ends_with('\n') {
            out.push_str(nl);
        }
        out.push_str(nl);
    }
    let _ = write!(out, "[mcp_servers.{ENTRY}]{nl}{statement}{nl}");
    Ok(out)
}

fn toml_uninstall(text: &str) -> Result<String, String> {
    let lines = toml_lines(text)?;
    let entry = toml_entry(text, &lines)?;
    let mut out = text.to_string();
    for block in entry.blocks.iter().rev() {
        let mut first = block.start;
        // The blank line that separated the table goes with it.
        if first > 0 && text[lines[first - 1].start..lines[first - 1].end].trim().is_empty() {
            first -= 1;
        }
        out.replace_range(lines[first].start..lines[block.end - 1].end, "");
    }
    Ok(out)
}

fn toml_command(text: &str) -> Result<Option<String>, String> {
    let lines = toml_lines(text)?;
    let entry = toml_entry(text, &lines)?;
    if entry.header.is_none() {
        return Ok(None);
    }
    let missing = || format!("the entry {ENTRY:?} has no readable command");
    let line = &lines[entry.command.ok_or_else(missing)?];
    let (_, rest) = toml_key(&text[line.start..line.end]).ok_or_else(missing)?;
    let value = rest.trim_start_matches('=').trim_start();
    if let Some(literal) = value.strip_prefix('\'') {
        return Ok(literal.split('\'').next().map(str::to_string));
    }
    let end = value.starts_with('"').then(|| skip_quoted(value)).flatten().ok_or_else(missing)?;
    serde_json::from_str(&value[..end]).map(Some).map_err(|_| missing())
}

/// Statements outside the entry must survive an edit unchanged.
fn toml_only_entry_changed(old: &str, new: &str) -> bool {
    let rest = |text: &str| -> Option<Vec<String>> {
        let lines = toml_lines(text).ok()?;
        let entry = toml_entry(text, &lines).ok()?;
        Some(
            lines
                .iter()
                .enumerate()
                .filter(|(n, _)| !entry.blocks.iter().any(|b| b.contains(n)))
                .map(|(_, l)| text[l.start..l.end].trim_end().to_string())
                .filter(|s| !s.is_empty())
                .collect(),
        )
    };
    matches!((rest(old), rest(new)), (Some(a), Some(b)) if a == b)
}

// ---------------------------------------------------------------------------
// Files
// ---------------------------------------------------------------------------

/// The configuration text with this binary's entry present.
pub fn with_entry(host: Host, text: &str, exe: &str) -> Result<String, String> {
    let new = if host == Host::Codex { toml_install(text, exe)? } else { json_install(text, exe)? };
    checked(host, text, new, Some(exe))
}

/// The configuration text without the entry.
pub fn without_entry(host: Host, text: &str) -> Result<String, String> {
    let new = if host == Host::Codex { toml_uninstall(text)? } else { json_uninstall(text)? };
    checked(host, text, new, None)
}

/// The command of the entry, `None` without an entry.
pub fn entry_command(host: Host, text: &str) -> Result<Option<String>, String> {
    if host == Host::Codex { toml_command(text) } else { json_command(text) }
}

fn checked(host: Host, old: &str, new: String, expect: Option<&str>) -> Result<String, String> {
    let kept = if host == Host::Codex { toml_only_entry_changed(old, &new) } else { json_only_entry_changed(old, &new) };
    if !kept || entry_command(host, &new)?.as_deref() != expect {
        return Err("the edit could not be verified".into());
    }
    Ok(new)
}

fn read(path: &Path) -> Result<Option<Vec<u8>>, String> {
    match std::fs::read(path) {
        Ok(bytes) => Ok(Some(bytes)),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(format!("cannot be read ({e})")),
    }
}

fn as_text(bytes: Option<&Vec<u8>>) -> Result<&str, String> {
    std::str::from_utf8(bytes.map_or(&[], |b| b.as_slice())).map_err(|_| "is not UTF-8 text".to_string())
}

/// Replace `path` with `new`, keeping a copy of `old`. Returns the copy's path.
fn replace(path: &Path, old: Option<&Vec<u8>>, new: &str) -> Result<Option<PathBuf>, String> {
    let fail = |what: &str, e: std::io::Error| format!("{what} ({e})");
    // A linked configuration file (dotfiles) is changed where it really is.
    let linked = std::fs::symlink_metadata(path).is_ok_and(|m| m.file_type().is_symlink());
    let real = if linked { std::fs::canonicalize(path).map_err(|e| fail("cannot be resolved", e))? } else { path.to_path_buf() };
    let dir = real.parent().ok_or("has no directory")?;
    std::fs::create_dir_all(dir).map_err(|e| fail("its directory cannot be created", e))?;
    let name = real.file_name().and_then(|n| n.to_str()).ok_or("has no usable name")?;
    let mut backup = None;
    if let Some(old) = old {
        let seconds = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs());
        let copy = (0..100)
            .map(|n| dir.join(if n == 0 { format!("{name}.yekaterina-{seconds}.bak") } else { format!("{name}.yekaterina-{seconds}-{n}.bak") }))
            .find(|p| !p.exists())
            .ok_or("no free backup name")?;
        std::fs::copy(&real, &copy).map_err(|e| fail("no backup could be made", e))?;
        if std::fs::read(&copy).ok().as_ref() != Some(old) {
            return Err("changed while it was being edited; nothing was written, run the command again".into());
        }
        backup = Some(copy);
    }
    let temp = dir.join(format!(".{name}.yekaterina-{}.tmp", std::process::id()));
    let written = (|| {
        let mut options = std::fs::OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        std::os::unix::fs::OpenOptionsExt::mode(&mut options, 0o600);
        let mut file = options.open(&temp)?;
        file.write_all(new.as_bytes())?;
        file.sync_all()?;
        drop(file);
        if old.is_some() {
            std::fs::set_permissions(&temp, std::fs::metadata(&real)?.permissions())?;
        }
        if std::fs::read(&real).ok().as_ref() != old {
            return Err(std::io::Error::other("the file changed while it was being edited, run the command again"));
        }
        std::fs::rename(&temp, &real)
    })();
    if let Err(e) = written {
        let _ = std::fs::remove_file(&temp);
        return Err(fail("nothing was written", e));
    }
    Ok(backup)
}

// ---------------------------------------------------------------------------
// Commands
// ---------------------------------------------------------------------------

struct Options {
    host: Option<Host>,
    config: Option<PathBuf>,
    dry_run: bool,
    print: bool,
}

fn options(args: &[String]) -> Result<Options, String> {
    let mut o = Options { host: None, config: None, dry_run: false, print: false };
    let mut it = args.iter();
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "--dry-run" => o.dry_run = true,
            "--print" => o.print = true,
            "--config" => o.config = Some(PathBuf::from(it.next().ok_or("--config needs a path")?)),
            other => match Host::parse(other) {
                Some(host) if o.host.is_none() => o.host = Some(host),
                _ => return Err(format!("unexpected argument {other:?}; hosts are claude-desktop, claude-code, codex")),
            },
        }
    }
    if o.config.is_some() && o.host.is_none() {
        return Err("--config needs a host: claude-desktop, claude-code or codex".into());
    }
    Ok(o)
}

fn own_path() -> Result<String, String> {
    let exe = std::env::current_exe().map_err(|e| format!("the path of this program is unknown ({e})"))?;
    exe.into_os_string().into_string().map_err(|_| "the path of this program is not valid Unicode".to_string())
}

fn targets(o: &Options, places: &Places) -> Result<Vec<(Host, PathBuf)>, String> {
    if let (Some(host), Some(path)) = (o.host, &o.config) {
        return Ok(vec![(host, path.clone())]);
    }
    let hosts: Vec<Host> = match o.host {
        Some(host) => vec![host],
        None => Host::ALL.into_iter().filter(|h| places.present(*h)).collect(),
    };
    hosts.into_iter().map(|h| places.config(h).map(|p| (h, p)).ok_or_else(|| format!("{}: no home directory is set", h.id()))).collect()
}

/// `install` (`add`) or `uninstall`. Returns the exit code: 0 done or nothing to
/// do, 1 a file was left alone because of a problem, 2 wrong usage.
pub fn run(add: bool, args: &[String], places: &Places) -> i32 {
    let prepared = options(args).and_then(|o| Ok((targets(&o, places)?, own_path()?, o)));
    let (targets, exe, o) = match prepared {
        Ok(x) => x,
        Err(message) => {
            eprintln!("yekaterina: {message}");
            return 2;
        }
    };
    if o.print {
        if !add {
            eprintln!("yekaterina: --print belongs to install");
            return 2;
        }
        for host in o.host.map_or(Host::ALL.to_vec(), |h| vec![h]) {
            match with_entry(host, "", &exe) {
                Ok(text) => println!("# {}\n{text}", host.id()),
                Err(e) => eprintln!("yekaterina: {e}"),
            }
        }
        return 0;
    }
    if targets.is_empty() {
        println!("No supported host was found. Name one to set it up anyway: claude-desktop, claude-code, codex.");
        return if add { 1 } else { 0 };
    }
    let mut code = 0;
    for (host, path) in targets {
        match apply(add, host, &path, &exe, o.dry_run) {
            Ok(text) => println!("{}: {text}", host.id()),
            Err(e) => {
                println!("{}: LEFT UNCHANGED, {} {e}", host.id(), path.display());
                code = 1;
            }
        }
    }
    if add && code == 0 && !o.dry_run {
        println!("Restart the host to load the server.");
    }
    code
}

fn apply(add: bool, host: Host, path: &Path, exe: &str, dry_run: bool) -> Result<String, String> {
    let bytes = read(path)?;
    let text = as_text(bytes.as_ref())?;
    let before = entry_command(host, text).ok().flatten();
    let new = if add { with_entry(host, text, exe)? } else { without_entry(host, text)? };
    if new == text {
        return Ok(format!("{} in {}", if add { "already set up" } else { "no entry" }, path.display()));
    }
    let mut out = format!("{}{}", if dry_run { "would change " } else { "changed " }, path.display());
    if let Some(command) = &before {
        let _ = write!(out, "\n  - {ENTRY}: {command}");
    }
    if add {
        let _ = write!(out, "\n  + {ENTRY}: {exe}");
    }
    if !dry_run && let Some(copy) = replace(path, bytes.as_ref(), &new)? {
        let _ = write!(out, "\n  backup: {}", copy.display());
    }
    Ok(out)
}

/// `doctor`: what works and what does not, changing nothing. Exit code 0 or 1.
pub fn doctor(places: &Places, store: &Path) -> i32 {
    let mut code = 0;
    let mut line = |ok: bool, name: &str, text: String| {
        println!("{} {name:<15} {text}", if ok { "ok  " } else { "FAIL" });
        if !ok {
            code = 1;
        }
    };
    let exe = own_path();
    line(exe.is_ok(), "program", exe.clone().unwrap_or_else(|e| e));
    line(true, "version", format!("{} ({}-{})", env!("CARGO_PKG_VERSION"), std::env::consts::OS, std::env::consts::ARCH));
    let checks = crate::selftest::run();
    let passed = checks.iter().filter(|c| c.passed).count();
    line(passed == checks.len(), "self-test", format!("{passed} of {} checks passed", checks.len()));
    if store.is_dir() {
        let probe = store.join(format!(".doctor-{}.tmp", std::process::id()));
        let written = std::fs::OpenOptions::new().write(true).create_new(true).open(&probe).map(drop);
        if written.is_ok() {
            let _ = std::fs::remove_file(&probe);
        }
        line(written.is_ok(), "store", match written {
            Ok(()) => format!("{} (writable)", store.display()),
            Err(e) => format!("{} cannot be written ({e})", store.display()),
        });
    } else {
        line(!store.exists(), "store", format!("{} ({})", store.display(), if store.exists() { "is not a directory" } else { "created when an operation is first defined" }));
    }
    for host in Host::ALL {
        let Some(path) = places.config(host) else {
            line(true, host.id(), "no home directory is set".into());
            continue;
        };
        let state = read(&path).and_then(|b| as_text(b.as_ref()).and_then(|t| entry_command(host, t)));
        let (ok, text) = match state {
            Err(e) => (false, format!("{} {e}", path.display())),
            Ok(None) if places.present(host) => (true, format!("no entry; add it with: yekaterina install {}", host.id())),
            Ok(None) => (true, "not found on this machine".into()),
            Ok(Some(c)) if exe.as_ref().is_ok_and(|e| same_file(e, &c)) => (true, "set up, runs this program".into()),
            Ok(Some(c)) if Path::new(&c).is_absolute() && !Path::new(&c).is_file() => (false, format!("set up, but {c} does not exist")),
            Ok(Some(c)) => (true, format!("set up, runs another program: {c}")),
        };
        line(ok, host.id(), text);
    }
    code
}

fn same_file(a: &str, b: &str) -> bool {
    a == b || matches!((std::fs::canonicalize(a), std::fs::canonicalize(b)), (Ok(x), Ok(y)) if x == y)
}

#[cfg(test)]
mod tests {
    use super::*;

    const EXE: &str = r"C:\Tools\Yekaterina\yekaterina.exe";
    const JSON: Host = Host::ClaudeDesktop;

    fn add(host: Host, text: &str) -> String {
        with_entry(host, text, EXE).unwrap()
    }

    #[test]
    fn json_new_and_empty_files() {
        let want = "{\n  \"mcpServers\": {\n    \"yekaterina\": {\n      \"command\": \"C:\\\\Tools\\\\Yekaterina\\\\yekaterina.exe\"\n    }\n  }\n}\n";
        assert_eq!(add(JSON, ""), want);
        assert_eq!(add(JSON, " \n"), want);
        assert_eq!(add(JSON, "{}\n"), want);
    }

    #[test]
    fn json_keeps_every_other_byte() {
        let old = "\u{feff}{\r\n\t\"z\": 1.50,\r\n\t\"mcpServers\": {\r\n\t\t\"other\": {\"command\": \"a}\\\"b\", \"env\": {\"K\": \"\\u00e9\"}}\r\n\t},\r\n\t\"a\": [1,  2]\r\n}";
        let new = add(JSON, old);
        assert!(new.contains("\r\n\t\t\"yekaterina\": {\r\n\t\t\t\"command\""), "{new}");
        assert_eq!(without_entry(JSON, &new).unwrap(), old);
        assert_eq!(add(JSON, &new), new);
    }

    #[test]
    fn json_one_line_file_stays_one_line() {
        let old = r#"{"mcpServers":{"b":{"command":"x"}},"n":1}"#;
        let new = add(JSON, old);
        assert!(!new.contains('\n'));
        assert_eq!(without_entry(JSON, &new).unwrap(), old);
    }

    #[test]
    fn json_update_changes_the_command_only() {
        let old = r#"{"mcpServers": {"yekaterina": {"args": ["--workers", "4"], "command": "old.exe", "env": {"A": "1"}}, "b": {}}}"#;
        assert_eq!(add(JSON, old), old.replace("\"old.exe\"", &Value::from(EXE).to_string()));
        assert_eq!(without_entry(JSON, old).unwrap(), r#"{"mcpServers": {"b": {}}}"#);
    }

    #[test]
    fn json_problems_are_refused() {
        for bad in ["{", "[]", "{\"a\": 1,}", "// c\n{}", r#"{"mcpServers": []}"#, r#"{"mcpServers": {"yekaterina": 1}}"#,
            r#"{"mcpServers": {}, "mcpServers": {}}"#, r#"{"mcpServers": {"yekaterina": {}, "yekaterina": {}}}"#] {
            assert!(with_entry(JSON, bad, EXE).is_err(), "{bad}");
        }
        assert_eq!(without_entry(JSON, "{\"a\": 1}").unwrap(), "{\"a\": 1}");
    }

    #[test]
    fn toml_append_and_remove_restore_the_file() {
        for old in ["model = \"x\"\n", "# note\r\nx = '''\r\n[mcp_servers.yekaterina]\r\n'''\r\n[mcp_servers.other]\r\ncommand = \"a\"\r\n", "a = [\n  \"]\", # ]\n  1,\n]\n\n[t]\nk = { x = 1 }\n"] {
            let new = add(Host::Codex, old);
            assert!(new.starts_with(old), "{new}");
            assert_eq!(add(Host::Codex, &new), new);
            assert_eq!(without_entry(Host::Codex, &new).unwrap(), old);
        }
        assert_eq!(add(Host::Codex, ""), format!("[mcp_servers.yekaterina]\ncommand = '{EXE}'\n"));
    }

    #[test]
    fn toml_update_and_remove_with_sub_tables() {
        let old = "[mcp_servers.\"yekaterina\"] # mine\nargs = [\"--workers\", \"4\"]\ncommand = \"C:\\\\old.exe\"\n\n[mcp_servers.yekaterina.env]\nA = \"1\"\n\n# about b\n[mcp_servers.b]\ncommand = \"b\"\n";
        assert_eq!(entry_command(Host::Codex, old).unwrap().as_deref(), Some("C:\\old.exe"));
        assert_eq!(add(Host::Codex, old), old.replace("\"C:\\\\old.exe\"", &format!("'{EXE}'")));
        assert_eq!(without_entry(Host::Codex, old).unwrap(), "\n# about b\n[mcp_servers.b]\ncommand = \"b\"\n");
    }

    #[test]
    fn toml_problems_are_refused() {
        for bad in ["a = \"x\n", "a = [1\n", "a = 1]\n", "[t\nb = 1\n", "just words\n", "mcp_servers = { yekaterina = { command = \"a\" } }\n",
            "mcp_servers.yekaterina.command = \"a\"\n", "[mcp_servers]\nyekaterina = { command = \"a\" }\n", "[mcp_servers.yekaterina.env]\nA = \"1\"\n",
            "[mcp_servers.yekaterina]\n[mcp_servers.yekaterina]\n", "[[mcp_servers.yekaterina]]\n"] {
            assert!(with_entry(Host::Codex, bad, EXE).is_err(), "{bad}");
        }
    }

    #[test]
    fn paths_with_quotes_and_other_scripts() {
        for exe in ["/opt/it's/yekaterina", "/opt/예카테리나/yekaterina", "/opt/a\"b/yekaterina"] {
            for host in Host::ALL {
                assert_eq!(entry_command(host, &with_entry(host, "", exe).unwrap()).unwrap().as_deref(), Some(exe));
            }
        }
    }
}
