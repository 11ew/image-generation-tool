# Rust migration with generic provider compatibility

## Goal

Follow upstream v0.6.0 (45419b2) onto Rust while preserving this fork's OpenAI-compatible, multi-provider product direction. The user explicitly selected Rust migration after reviewing selective Python fixes.

## Requirements

- Reuse the upstream Rust runtime, image safety, sessions, and offline test infrastructure.
- Preserve `config.json` provider profiles, default_provider, save_dir, IMAGE_API_* variables and legacy MICU_* aliases.
- Preserve explicit provider/base_url/api_key/model tool overrides with precedence: explicit arguments > selected profile > environment > defaults.
- Generic endpoints accept configured model IDs without vendor-specific renaming or switching. Isolate Micu routing to Micu endpoints.
- Keep five image MCP tools; expose new quality/output/session capabilities accurately.
- Keep secrets out of diagnostics and session metadata. Validate connection inputs at configuration/tool boundaries.
- Provide a generic Rust binary and installation documentation. Remove the Python runtime, installer and tests; use Git history for rollback as explicitly requested by the user.
- User subsequently authorized updating the cc-switch record and enabling Codex and Claude Code via non-UI configuration interfaces. Preserve other settings; do not call paid APIs, publish releases or push commits.

## Acceptance criteria

- Rust builds on this Windows host; formatting, Clippy and applicable offline tests pass.
- Provider precedence, explicit overrides, generic model routing, UTF-8 prompts, input/output safety and MCP STDIO are covered by offline tests.
- No Python product runtime, packaging or test suite remains; local agent workflow Python scripts are preserved.
- Documentation and server_info describe actual Rust behavior and migration limitations.

## Decision

Import the upstream Rust implementation and adapt its existing configuration, routing, MCP dispatch and installer boundaries. A from-scratch port duplicates upstream security/session work; a wholesale merge loses local provider contracts and workflow. The user subsequently requested removal of the Python fallback; the final checkout ships Rust only and refers to Git history for recovery.

## Research references

- research/upstream-adaptation.md

## Scope exclusions

- No wholesale import of upstream workflows, personal journals, vendor-specific marketing or dependency changes unrelated to compilation.
- Rust migration targets OpenAI-compatible Images endpoints; Grok's old nonstandard adapter is available only in Git history.
