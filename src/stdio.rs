//! The MCP transport over stdin and stdout: one JSON-RPC message per line.
//!
//! A thread that does nothing else reads the lines, turns each into a message
//! and hands it to the service; replies are written as whole lines under one
//! lock. rmcp's own transport for byte streams is not used: it looks for the
//! end of a line that was already known, copies the line, and drops a line of
//! more than 16 MB without a reply.
//!
//! What a client gets for a line that is not a request:
//!
//! - not JSON (malformed, or a number outside f64 such as 1e400), or not
//!   UTF-8: a JSON-RPC parse error, -32700, with the id where it can be read.
//!   Until v2.2 nothing was said, and until v2.15 a line that is not UTF-8
//!   ended the server.
//! - JSON that is no JSON-RPC message: -32600, as rmcp answers it.
//! - a notification that MCP does not define: nothing, as rmcp does.

use std::future::Future;
use std::io::{BufRead, BufReader, Error, Read, Write};

use rmcp::model::{
    CallToolRequest, CallToolRequestMethod, CallToolRequestParams, ClientJsonRpcMessage, ClientRequest, ErrorData,
    JsonObject, JsonRpcVersion2_0, RequestId, RequestMetaObject, ServerJsonRpcMessage,
};
use rmcp::service::RoleServer;
use rmcp::transport::Transport;
use serde::Deserialize;
use tokio::sync::mpsc;

use crate::{json_check, pool};

const INPUT_BUFFER: usize = 1 << 16;

pub struct Stdio {
    /// Not bounded: a client may write all its requests before it reads the
    /// first reply. With a bound (v2.21.0) the pipe to the server filled up
    /// while the server waited for room in the pipe back, and both stood still.
    messages: mpsc::UnboundedReceiver<ClientJsonRpcMessage>,
}

impl Stdio {
    /// Starts the thread that reads stdin.
    pub fn start() -> std::io::Result<Stdio> {
        let (sender, messages) = mpsc::unbounded_channel();
        pool::spawn_detached("stdin", move || read_messages(std::io::stdin(), &sender, write_line))?;
        Ok(Stdio { messages })
    }
}

impl Transport<RoleServer> for Stdio {
    type Error = Error;

    fn send(&mut self, message: ServerJsonRpcMessage) -> impl Future<Output = Result<(), Error>> + Send + 'static {
        // Written here, not in the future: rmcp runs that as a task of its own,
        // and starting a task wakes another thread before the reply is out.
        // A client that does not read holds up the replies, never the reading.
        std::future::ready(serde_json::to_vec(&message).map_err(Error::from).and_then(write_line))
    }

    fn receive(&mut self) -> impl Future<Output = Option<ClientJsonRpcMessage>> + Send {
        self.messages.recv()
    }

    async fn close(&mut self) -> Result<(), Error> {
        self.messages.close();
        Ok(())
    }
}

/// One line, written and flushed under the lock of stdout, so that lines never
/// mix. Line and end go out in one write: with two, a reply longer than the
/// buffer of stdout woke the client before its end had come.
fn write_line(mut line: Vec<u8>) -> std::io::Result<()> {
    line.push(b'\n');
    let mut out = std::io::stdout().lock();
    out.write_all(&line)?;
    out.flush()
}

fn read_messages(
    input: impl Read,
    messages: &mpsc::UnboundedSender<ClientJsonRpcMessage>,
    reply: impl Fn(Vec<u8>) -> std::io::Result<()>,
) {
    let mut input = BufReader::with_capacity(INPUT_BUFFER, input);
    let mut line = Vec::new();
    loop {
        line.clear();
        // A read error ends the input, as the end of the stream does; what
        // was read before it is still a line.
        let ended = !matches!(input.read_until(b'\n', &mut line), Ok(n) if n > 0);
        match read_line(&line) {
            Line::Message(message) => {
                if messages.send(*message).is_err() {
                    return; // the service has ended
                }
            }
            Line::Error(error) => {
                let _ = reply(error);
            }
            Line::Nothing => {}
        }
        if ended {
            return;
        }
    }
}

enum Line {
    Message(Box<ClientJsonRpcMessage>),
    Error(Vec<u8>),
    Nothing,
}

fn read_line(line: &[u8]) -> Line {
    // Read as bytes: a line that is not UTF-8 is an error of that line only.
    let Ok(text) = std::str::from_utf8(line) else {
        return Line::Error(not_utf8_error(&String::from_utf8_lossy(line)).into_bytes());
    };
    let text = text.strip_suffix('\n').unwrap_or(text);
    let text = text.strip_suffix('\r').unwrap_or(text);
    // Both ways of reading a message look at the whole value, so one that is
    // read holds no number outside f64: there is no need to check it first.
    if let Some(message) = tool_call(text).or_else(|| serde_json::from_str(text).ok()) {
        return Line::Message(Box::new(message));
    }
    if text.trim().is_empty() {
        return Line::Nothing;
    }
    if !json_check::is_value(text) {
        return Line::Error(parse_error(text).into_bytes());
    }
    if unknown_notification(text) {
        return Line::Nothing;
    }
    let invalid = ServerJsonRpcMessage::error(ErrorData::invalid_request("Invalid request", None), None);
    serde_json::to_vec(&invalid).map_or(Line::Nothing, Line::Error)
}

/// A `tools/call` request with the usual fields, which is almost every line,
/// read straight into the message. rmcp's reader accepts every kind of message
/// and copies the arguments twice on the way; it gets all other lines and
/// gives the same message for these (tested below).
fn tool_call(text: &str) -> Option<ClientJsonRpcMessage> {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Call {
        #[serde(rename = "jsonrpc")]
        _version: JsonRpcVersion2_0,
        id: RequestId,
        #[serde(rename = "method")]
        _method: CallToolRequestMethod,
        params: Params,
    }
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Params {
        name: String,
        arguments: Option<JsonObject>,
        _meta: Option<JsonObject>,
    }
    let call: Call = serde_json::from_str(text).ok()?;
    let mut params = CallToolRequestParams::new(call.params.name);
    params.arguments = call.params.arguments;
    let mut request = CallToolRequest::new(params);
    if let Some(meta) = call.params._meta {
        request.extensions.insert(RequestMetaObject::from(meta));
    }
    Some(ClientJsonRpcMessage::request(ClientRequest::CallToolRequest(request), call.id))
}

/// A line with a method and no id, or with a method of the form
/// `notifications/...`, that MCP does not define (editors send some).
fn unknown_notification(text: &str) -> bool {
    const REQUESTS: [&str; 18] = [
        "initialize", "ping", "server/discover", "prompts/get", "prompts/list", "resources/list", "resources/read",
        "resources/subscribe", "resources/unsubscribe", "resources/templates/list", "subscriptions/listen",
        "tools/call", "tools/list", "completion/complete", "elicitation/create", "logging/setLevel", "roots/list",
        "sampling/createMessage",
    ];
    const NOTIFICATIONS: [&str; 10] = [
        "cancelled", "initialized", "message", "progress", "prompts/list_changed", "resources/list_changed",
        "resources/updated", "roots/list_changed", "subscriptions/acknowledged", "tools/list_changed",
    ];
    let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else { return false };
    let Some(method) = value.get("method").and_then(serde_json::Value::as_str) else { return false };
    match method.strip_prefix("notifications/") {
        Some(name) => !NOTIFICATIONS.contains(&name),
        None => value.get("id").is_none() && !REQUESTS.contains(&method),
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
    use std::cell::RefCell;

    /// Delivers its bytes in pieces of at most `.1`.
    struct Pieces<'a>(&'a [u8], usize);

    impl Read for Pieces<'_> {
        fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
            let n = self.0.len().min(self.1).min(buf.len());
            buf[..n].copy_from_slice(&self.0[..n]);
            self.0 = &self.0[n..];
            Ok(n)
        }
    }

    /// The messages the service gets, as JSON, and the replies written here.
    fn read(input: &[u8], piece: usize) -> (Vec<String>, Vec<String>) {
        let (sender, mut messages) = mpsc::unbounded_channel();
        let replies = RefCell::new(Vec::new());
        read_messages(Pieces(input, piece), &sender, |line| {
            replies.borrow_mut().push(String::from_utf8(line).unwrap());
            Ok(())
        });
        let got = std::iter::from_fn(|| messages.try_recv().ok());
        (got.map(|m| serde_json::to_string(&m).unwrap()).collect(), replies.into_inner())
    }

    #[test]
    fn the_service_gets_the_messages_and_every_other_line_its_answer() {
        let ping = |id: u32| format!(r#"{{"jsonrpc":"2.0","id":{id},"method":"ping"}}"#);
        let mut input = format!("{}\r\nnot json\n\n  \n[1, 2]\n", ping(1)).into_bytes();
        input.extend(b"{\"id\": \"u\", \"x\": \"\xff\xfe\"}\n");
        input.extend(b"{\"jsonrpc\":\"2.0\",\"id\":7,\"method\":\"ping\",\"extra\":1e400}\n");
        input.extend(b"{\"jsonrpc\":\"2.0\",\"method\":\"notifications/unknown\",\"params\":[1]}\n{\"jsonrpc\":\"2.0\",\"method\":\"ping\",\"id\":[]}\n");
        input.extend(ping(2).bytes());
        for piece in [1, 3, 7, 4096] {
            let (messages, replies) = read(&input, piece);
            assert_eq!(messages, [ping(1), ping(2)], "{piece}");
            let codes: Vec<(serde_json::Value, i64)> = replies
                .iter()
                .map(|r| serde_json::from_str::<serde_json::Value>(r).unwrap())
                .map(|r| (r["id"].clone(), r["error"]["code"].as_i64().unwrap()))
                .collect();
            use serde_json::{json, Value::Null};
            assert_eq!(codes, [(Null, -32700), (Null, -32600), (json!("u"), -32700), (json!(7), -32700), (Null, -32600)]);
        }
        assert_eq!(read(b"", 16), (vec![], vec![]));
    }

    #[test]
    fn tool_calls_are_read_as_rmcp_reads_them() {
        let usual = [
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"yk.compute","arguments":{"op":"math.add","a":[1,-2.50,1e3,18446744073709551615,-9223372036854775808,-0,-0.0,1e-400,0.1]}}}"#,
            r#"{ "params" : {"arguments":{"q":"\u00e9\ud83d\ude00\n","n":null,"b":[true,{"x":{}}]},"name":"yk.\u0066ind"}, "method":"tools/call","id":"a\"b","jsonrpc":"2.0"}"#,
            r#"{"jsonrpc":"2.0","id":-5,"method":"tools/call","params":{"_meta":{"progressToken":7,"other":{"x":[1.5]}},"name":"n","arguments":{}}}"#,
            r#"{"jsonrpc":"2.0","id":0,"method":"tools/call","params":{"name":"n"}}"#,
            r#"{"jsonrpc":"2.0","id":0,"method":"tools/call","params":{"name":"n","arguments":null,"_meta":null}}"#,
        ];
        for text in usual {
            let general: ClientJsonRpcMessage = serde_json::from_str(text).unwrap();
            let direct = tool_call(text).expect(text);
            assert_eq!(format!("{direct:?}"), format!("{general:?}"), "{text}");
            assert_eq!(serde_json::to_string(&direct).unwrap(), serde_json::to_string(&general).unwrap());
            let meta = |m: &ClientJsonRpcMessage| match m {
                ClientJsonRpcMessage::Request(r) => match &r.request {
                    ClientRequest::CallToolRequest(c) => {
                        (c.extensions.get::<RequestMetaObject>().cloned(), c.params.meta.clone())
                    }
                    _ => panic!(),
                },
                _ => panic!(),
            };
            assert_eq!(meta(&direct), meta(&general), "{text}");
        }
        let other = [
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/list"}"#,
            r#"{"jsonrpc":"1.0","id":1,"method":"tools/call","params":{"name":"n"}}"#,
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"n","arguments":[1]}}"#,
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"n","arguments":{"a":1e400}}}"#,
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"n","extra":1}}"#,
            r#"{"jsonrpc":"2.0","id":1.5,"method":"tools/call","params":{"name":"n"}}"#,
            r#"{"jsonrpc":"2.0","method":"tools/call","params":{"name":"n"}}"#,
            r#"{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call","params":{"name":"n"}}"#,
            r#"{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"n"}} x"#,
        ];
        for text in other {
            assert!(tool_call(text).is_none(), "{text}");
        }
    }

    #[test]
    fn a_line_longer_than_the_buffers_is_whole() {
        let list = "1,".repeat(200_000);
        let line = format!(r#"{{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{{"name":"n","arguments":{{"a":[{list}1]}}}}}}"#);
        let (messages, replies) = read(line.as_bytes(), 5000);
        assert_eq!((messages.len(), replies.len()), (1, 0));
        assert!(messages[0].len() >= line.len());
    }
}
