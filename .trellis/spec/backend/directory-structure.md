# Directory Structure

## Runtime Boundaries

The package and executable are `image-generation-tool`. The Rust library name `micu_image_mcp` preserves upstream import compatibility; it does not imply vendor-specific behavior.

- `src/main.rs` owns CLI commands and STDIO startup.
- `src/mcp_server.rs` owns MCP dispatch; `src/contracts/` contains embedded tool schemas and capability templates.
- `src/config/` owns environment normalization, provider profiles, connection selection and startup paths.
- `src/domain/` owns size, basename and model routing rules.
- `src/providers/` adapts Images API requests; `src/http/` owns HTTP execution, retries and safe downloads.
- `src/fs/` owns validated image inputs, output directory capabilities, atomic saves and cross-process locks.
- `src/tools/` owns tool behavior and persistent editing sessions.
- `src/installer/` owns client configuration and binary installation; `scripts/install.ps1` and `scripts/install.sh` build the local checkout before installation.
- `tests/*.rs` and `devtools/` provide offline behavioral verification.
- `config.example.json` documents generic provider profiles; personal `config.json` remains ignored.
- `.trellis/` and platform agent directories contain maintenance workflows. Their Python scripts are independent of the product runtime.

Only the Rust runtime is maintained in the checkout. Older implementations are recoverable from Git history. See [Rust Provider Contracts](./rust-provider-contracts.md).

## Placement and Naming

Keep code near the module that owns the invariant. Provider selection belongs in `src/config/`; lock coordination belongs in `src/fs/lock.rs` and request execution, not in a pass-through module.

Names describe the specific value or action. Apply `AGENTS.md`; prefer `provider_profile`, `image_payload`, `retry_status`, `save_root`, `requested_size`, and `effective_model`.

Add a module only when it owns a real concept or external dependency boundary. Extend the owning module when a new file would only forward calls.
