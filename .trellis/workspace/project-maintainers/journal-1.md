# Journal - project-maintainers (Part 1)

## Session 1: Initialize Trellis for Generic Image MCP Maintenance

**Date**: 2026-06-09
**Task**: `00-bootstrap-guidelines`
**Branch**: `main`

### Summary

Initialized Trellis metadata and project memory for `image-generation-tool` without editing runtime code.

### Main Changes

- Added Trellis workflow, scripts, platform hooks, skills, and agent definitions from the upstream Trellis scaffold.
- Replaced template backend specs with project-specific guidance for the Python MCP server.
- Recorded the repository direction as a generic OpenAI-compatible image MCP with provider profiles and `base_url` overrides.
- Removed stale upstream task/archive memory that described a micu-specific implementation history.
- Added strict design rules to `AGENTS.md` so future agents see them before coding.

### Runtime Scope

No runtime code was changed in this session. Future agents should still inspect dirty runtime files carefully because concurrent work may exist.

### Next Maintenance Notes

- If code changes touch provider resolution, read `configuration-contracts.md`.
- If code changes touch MCP tool responses, read `tool-contracts.md`.
- If docs are updated, search for stale single-vendor wording and keep the generic project direction intact.

## Session 2: Port Upstream Runtime Safety Fixes Without Losing Generic Providers

**Date**: 2026-06-09
**Task**: Sync selected runtime fixes from `Subaru486desuwa/micu-image-mcp`
**Branch**: `main`

### Summary

Ported the useful runtime and security fixes from upstream while preserving this fork's generic provider model. Do not merge upstream wholesale: upstream now narrows the product back to a micu-specific server and removes `provider`, `base_url`, and `config.json` concepts.

### Main Changes

- Kept tool signatures compatible with generic usage: `provider`, `base_url`, `api_key`, and `model` remain public tool arguments.
- Switched image responses to request `response_format=url`, with download-side SSRF checks and size caps in `save.py`.
- Added capped response reading in `http_client.py` so large upstream responses cannot be buffered unbounded.
- Added multipart support for repeated file fields such as `image[]`; non-Grok multi-reference now uses `/v1/images/edits` with repeated `image[]`.
- Non-Grok `image_edit` now uses `/v1/images/edits` for allowed sizes, keeps mask support, and only falls back on network/5xx class errors.
- Tightened file writes with atomic exclusive creation and `_SAVE_ROOT` containment checks.
- Made high-resolution cross-process locks cancellation-safe via nonblocking lock polling.
- Removed `config.json` from Git tracking while leaving the local file on disk and ignored.

### Verification

- `python -m pytest tests/unit -q` -> 221 passed.
- Python compile check over all `*.py` files passed.
- `git diff --check` reported only CRLF conversion warnings, no whitespace errors.
- `python ./.trellis/scripts/get_context.py --mode packages` reports single-repo mode with backend specs.


## Session 2: Rust provider migration from upstream v0.6.0

**Date**: 2026-11-15
**Branch**: `main`

Migrated to the upstream v0.6.0 Rust runtime while preserving generic provider profiles and HTTP/HTTPS endpoint overrides. Config, model routing, installer and tool contracts have fork-specific adaptations; the user subsequently requested removal of the Python runtime, installer and tests, so rollback now uses Git history (bfdc9f1).

Validation: Rust workspace tests passed (187 executions including child probes, one SMB test skipped); strict Clippy and formatting passed; before removal, Python 222 passed. Release build, offline smoke and MCP handshake with all three actual provider profiles passed. No paid API requests were made.

Details: [validation record](../../tasks/archive/2026-11/11-15-rust-provider-migration/research/validation.md).

Implementation committed as `a252531`; task archived on 2026-11-15. At user request, cc-switch plus Codex/Claude Code were synchronized via SQLite and the Rust installer; all three stored launch configurations passed MCP checks and installed doctor passed. Existing client sessions need reconnection. No push or publication was performed. Ignored Python cache cleanup was blocked by automatic approval; product sources were removed.
