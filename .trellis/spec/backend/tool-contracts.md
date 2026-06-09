# Tool Contracts

## Public Tools

The MCP boundary currently exposes:

- `image_generate`
- `image_edit`
- `image_batch_edit`
- `image_multi_reference`
- `server_info`

Tool signatures and returned dictionary keys are a compatibility surface. Changing them requires updating tests, docs, install expectations when applicable, and `server_info`.

## Response Shape

Use explicit, stable fields:

- Success responses include `ok: True`, selected `model`, requested `size` when relevant, saved file metadata, and `notes`.
- Failure responses include `ok: False`, `error`, and usually `errors` for list-compatible callers.
- Saved image metadata should include absolute `path`, `size_bytes`, and `actual_size` when detection succeeds.

Do not return opaque names such as `data`, `info`, or `result`. If a response field describes saved images, call it `saved`; if it describes retry decisions, call it `notes` or a more specific name.

## Validation Boundary

Tool functions validate user-provided inputs because MCP calls are the system edge. Internal helpers should receive explicit, already-validated values unless their purpose is validation.

Good boundary examples:

- `_validate_size` and provider-specific size validators parse and normalize size strings.
- `_safe_basename` rejects path components and unsafe characters.
- `_resolve_save_dir` enforces save-root containment.
- `_validate_image_path` validates local image files before encoding.

Avoid repeating the same validation checks in routing, HTTP, and save layers. If a check appears in 3 or more places, redesign the edge contract first.

## Provider Routing

OpenAI-compatible routing is the default. Vendor-specific behavior should be isolated behind model/provider detection and clearly explained in `notes` when it changes behavior visible to the caller.

When adding a provider-specific path, avoid boolean flag parameters such as `special_case=True`. Prefer a named route or separate function that describes the real concept.

## Server Info

`server_info` is the runtime capability manifest. Any change to size rules, provider precedence, retry policy, save constraints, or tool capability should be reflected there so MCP clients can inspect behavior without reading source.
