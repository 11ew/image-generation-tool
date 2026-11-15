# Backend Guidelines

These guidelines cover the Rust MCP server in `src/`. The Rust library import name remains `micu_image_mcp` to ease upstream maintenance; the package and executable are `image-generation-tool`. The product direction is generic: an OpenAI-compatible image MCP server with provider profiles, `base_url` overrides, and `config.json` support.

## Pre-Development Checklist

- Read `AGENTS.md` and apply the five strict design rules before editing code.
- Check the relevant local guide in this directory before modifying runtime behavior.
- Inspect current files instead of relying on old upstream memory. Runtime code may be in active user edits.
- Preserve the generic provider model: explicit `provider`, `base_url`, `api_key`, and `model` parameters must stay usable.
- Treat `src/mcp_server.rs` as the Rust MCP boundary. Old implementations are available through Git history only.

## Guides

| Guide | Use When |
| --- | --- |
| [Directory Structure](./directory-structure.md) | Adding or moving modules, deciding where logic belongs |
| [Configuration Contracts](./configuration-contracts.md) | Changing provider, environment, path, or `config.json` behavior |
| [Rust Provider Contracts](./rust-provider-contracts.md) | Rust configuration, connection selection, routing, install and verification |
| [Tool Contracts](./tool-contracts.md) | Changing MCP tool inputs, outputs, routing, or save semantics |
| [Error Handling](./error-handling.md) | Returning tool errors, retrying upstream calls, validating inputs |
| [Quality Guidelines](./quality-guidelines.md) | Reviewing naming, validation placement, tests, comments, and abstractions |
| [Logging Guidelines](./logging-guidelines.md) | Adding observability without leaking keys or image payloads |
| [Database Guidelines](./database-guidelines.md) | Confirming that database patterns are not part of this project |

## Quality Check

- Run `cargo fmt --all -- --check`, `cargo clippy --locked --workspace --all-targets -- -D warnings`, and `cargo test --locked --workspace --all-targets` for Rust changes.
- Run a smoke path only when credentials and network behavior are intentionally part of the task.
- Search for stale vendor-specific wording when touching docs, install flow, config, or tool help.
- Ensure generated files and saved images stay under configured safe roots.
