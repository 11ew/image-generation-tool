# Error Handling

## Tool-Level Errors

MCP tools should return structured error dictionaries instead of raising for ordinary user-facing failures:

```python
{"ok": False, "error": message, "errors": [message]}
```

Use this for invalid prompt, invalid size, unsafe basename, unsafe save path, missing image file, unsupported reference count, upstream HTTP failures, and save failures.

Raise only for configuration failures that prevent meaningful operation before a tool can construct its normal response, such as no usable API key in `_resolve_connection`.

## Upstream Errors

`http_client.py` owns retry and status interpretation. Keep retryable status lists centralized in `config.py`; do not duplicate status tuples inside tools.

When an upstream failure has a fallback path, append a caller-visible `notes` entry explaining the fallback and any size or quality consequence. Do not hide fallback degradation.

## Validation Errors

Validation functions should return normalized values plus a message, or the established tuple shape already used in the module. Keep the message specific enough for the caller to fix the request.

Do not silently return `ok: False` without an `error` string. Do not use vague fields like `result` or `data` for errors.

## Secret Handling

Never include API keys, bearer tokens, base64 image payloads, or full response bodies in normal error messages. Short excerpts are acceptable only when they cannot contain secrets or image data.
