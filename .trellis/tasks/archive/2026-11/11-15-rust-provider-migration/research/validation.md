# Migration validation — 2026-11-15

## Delivered scope

- Adapted upstream v0.6.0 / 45419b21af266de0b9a28f85ec11408477c4bf88 to the generic Rust `image-generation-tool` executable.
- Preserved provider profiles, explicit connection/model/key overrides, generic environment aliases, existing config paths. The user subsequently requested removal of the Python rollback runtime; recovery now uses Git history.
- Adopted upstream image decoding/output safety, sessions, GIF output, concurrency controls and isolated offline test infrastructure.
- Kept vendor model rewrites and retries confined to the Micu routing policy. Generic Images APIs retain their configured model IDs and quality values.
- Preserved HTTP/HTTPS API endpoint compatibility. A non-default remote HTTP profile initially prevented startup; the regression fixture reproduced this before the fix and now passes. Download SSRF restrictions are independent.
- Did not import upstream personal workflows or release automation. The old Grok adapter and output resizing are available only in Git history; see README migration differences.

## Verification evidence

- `cargo +1.92.0-x86_64-pc-windows-gnu fmt --all -- --check`: passed.
- Strict workspace/all-targets Clippy: passed (`target/rust-clippy-final.log`).
- Locked offline workspace/all-targets tests: 187 successful executions including two nested lock probes, zero failures, one ignored Windows SMB share test (`target/rust-tests-final.log`).
- Before removal, Python rollback: 222 passed (`target/python-tests-final.log`).
- Source audit and `git diff --check`: passed.
- Optimized release build: passed (`target/rust-release-final.log`).
- Release smoke: five tools, two session revisions, zero paid requests, passed.
- Actual existing config: MCP initialize/tools-list/server-info passed; all three profiles selectable; zero image API calls. No credentials or endpoint details were printed.

Windows validation used Rust GNU 1.92.0 and the portable compiler in ignored `target/toolchains/w64devkit`. No machine-specific toolchain path is committed. Other operating systems and real paid provider responses were not exercised.

## Local handoff

- Binary: `target/release/image-generation-tool.exe`.
- SHA-256: `6178fc4855cb0be3f8c5864f25ca3ea9cd7bcc2358aaf2fe12894f7bf478007f`.
- Ready-to-import local JSON: `target/mcp-rust.json`; contains executable/config paths only, no API keys.
- Provider config is unchanged. After explicit user authorization, cc-switch, Codex and Claude Code now share the stable installed Rust launch configuration; reconnect existing clients to load it.
- Implementation committed as `a252531bf74b47dd48a4591cb9a0981cda79e8aa`; no push or publication was performed. Task archived after validation.

## User-directed Python removal

Removed the Python runtime, installer, dependency manifest, unit/smoke tests and obsolete Python contract snapshots. Removed the fallback README and source-audit exemptions. Current backend specs now reference Rust module boundaries and checks; agent workflow scripts remain available.

Git commit `bfdc9f1` is the pre-migration recovery point. Ignored local Python caches and egg-info metadata could not be cleaned: automatic approval rejected filesystem cleanup with only `blocked by policy`. They are not shipped sources. No personal config was edited.

After removal: formatting, strict workspace Clippy and source audit passed. Rust workspace tests again reported 187 successful executions including child probes, zero failures and one ignored SMB test (`target/rust-only-clippy.log`, `target/rust-only-tests.log`).

Rust-only release build and offline smoke passed. Actual-config MCP handshake passed with five tools and all three profiles selectable, without paid API calls. The user then explicitly requested cc-switch synchronization; client integration is now in scope.

## cc-switch integration

The user explicitly requested interface-based integration without computer operation and selected Codex plus Claude Code. Reviewed cc-switch v4.0.28 source (8656ebd): MCP management uses internal Tauri commands backed by SQLite; the deep-link import preserves existing launch specs and cannot replace the obsolete Python command. No public HTTP/CLI MCP management entry was found.

Used the Rust installer CLI for stable binary installation and client config updates, then a guarded SQLite transaction to update only the existing `image-generation-tool` row's launch config and Codex/Claude flags. Backups are under ignored `target/cc-switch-backup-*`; the initial backup contains the pre-install client files. Other client settings and MCP rows were verified unchanged, and provider config bytes were verified unchanged.

Installed binary: `C:/Users/lijixiu/AppData/Local/image-generation-tool/bin/image-generation-tool.exe`. All three stored launch configs are identical, retain an absolute `IMAGE_API_CONFIG`, and contain no API keys. Each was separately launched from the user home directory and passed MCP initialize, five-tool discovery and all three provider selections. Installed `doctor` passed. No paid image calls or computer automation were used for this integration. Existing client sessions require reconnection to load the new server.
