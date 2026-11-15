# Error Handling

## Tool Boundary

Ordinary input validation failures use `tools::common::validation_error` and return stable JSON:

```json
{"ok": false, "error": "specific message", "errors": ["specific message"]}
```

Tool execution propagates `ToolFailure` for failures such as missing credentials or connection selection errors. `src/mcp_server.rs` translates these into MCP tool error content. Startup configuration and path failures propagate through `AppError` and prevent serving an unusable configuration.

Preserve each established error contract; do not turn every tool failure into a transport error or silently return `ok: false` without an explanation.

## Upstream Failures

`src/http/client.rs` owns request execution, `src/http/retry.rs` owns retry decisions and delays, and `src/http/response.rs` owns response interpretation. Keep these policies centralized.

Vendor fallback belongs in `src/providers/image2.rs` under the Micu routing policy. Generic endpoints preserve model IDs. Any fallback should append a caller-visible `notes` entry.

## Validation and Secrets

Validate at configuration, MCP and untrusted I/O boundaries. Internal code consumes normalized values or validated capabilities; do not repeat checks across layers.

Never include API keys, bearer tokens, image payloads or entire provider configuration contents in diagnostics. Use `SecretString`/`SecretArg` for secrets and redact upstream error details before exposing them. Keep messages specific enough to correct the request without exposing credentials.
