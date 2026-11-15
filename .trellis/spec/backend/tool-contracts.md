# Tool Contracts

The primary Rust boundary is `src/mcp_server.rs` with its embedded `src/contracts/tool_contract.json`. Keep both schemas and runtime behavior aligned. Rust additionally supports quality/output format and persistent editing sessions; see [Rust Provider Contracts](./rust-provider-contracts.md).

## Public Tools

The MCP boundary currently exposes:

- `image_generate`
- `image_edit`
- `image_batch_edit`
- `image_multi_reference`
- `server_info`

Tool signatures and returned JSON keys are a compatibility surface. Changing them requires updating tests, docs, install expectations when applicable, and `server_info`.

## Response Shape

Use explicit, stable fields:

- Success responses include `ok: true`, selected `model`, requested `size` when relevant, saved file metadata, and `notes`.
- Failure responses include `ok: false`, `error`, and usually `errors` for list-compatible callers.
- Saved image metadata should include absolute `path`, `size_bytes`, and `actual_size` when detection succeeds.

Do not return opaque names such as `data`, `info`, or `result`. If a response field describes saved images, call it `saved`; if it describes retry decisions, call it `notes` or a more specific name.

## Validation Boundary

Tool functions validate user-provided inputs because MCP calls are the system edge. Internal helpers should receive explicit, already-validated values unless their purpose is validation.

Good boundary examples:

- `domain::size::validate_size` and provider-specific size validators parse and normalize size strings.
- `domain::basename::safe_basename` rejects path components and unsafe characters.
- `OutputSandbox::resolve` enforces save-root containment.
- `InputStore::validate_image` validates local image files before encoding.

Avoid repeating the same validation checks in routing, HTTP, and save layers. If a check appears in 3 or more places, redesign the edge contract first.

## Provider Routing

OpenAI-compatible routing is the default. Vendor-specific behavior should be isolated behind model/provider detection and clearly explained in `notes` when it changes behavior visible to the caller.

When adding a provider-specific path, avoid boolean flag parameters such as `special_case: bool`. Prefer a named route or separate function that describes the real concept.

## Server Info

`server_info` is the runtime capability manifest. Any change to size rules, provider precedence, retry policy, save constraints, or tool capability should be reflected there so MCP clients can inspect behavior without reading source.
