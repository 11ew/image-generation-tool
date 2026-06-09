# Logging Guidelines

## Current Practice

The MCP server primarily communicates operational detail through returned `notes`, `error`, and `server_info` fields rather than a logging subsystem. Preserve this lightweight model unless a task explicitly introduces structured logging.

## What To Expose

It is acceptable to expose:

- Selected model names.
- Size tier decisions.
- Retry or fallback decisions.
- Save-root source labels.
- Whether a key is configured as a boolean.

## What Not To Expose

Never expose:

- API keys or bearer tokens.
- Base64 image payloads.
- Full local file paths from user-provided inputs unless the tool is returning a saved output path.
- Full upstream response bodies that may include secrets or payloads.

## Adding Logs

If logs are added, keep them at boundary points: request planning, upstream retry/fallback, and save completion. Avoid scattering logs through internal helpers that already return explicit status to the caller.
