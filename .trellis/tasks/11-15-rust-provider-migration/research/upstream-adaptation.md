# Upstream adaptation findings

Source: Subaru486desuwa/micu-image-mcp at 45419b21af266de0b9a28f85ec11408477c4bf88 (v0.6.0).

- Rust uses AppState -> Config/AppPaths -> ToolEngine -> ImageProvider/OutputSaver. Configuration is frozen at startup. Five tools use serde request structs and an embedded JSON schema.
- Config currently reads MICU_* only; no provider profiles. EnvironmentSnapshot is the shared normalization boundary used by runtime and installer. AppPaths already handles tilde/relative paths and safe roots.
- ToolEngine already shares HTTP/output infrastructure. Bind provider overrides once at MCP dispatch rather than adding checks to four tools.
- ModelRoute currently rejects unknown model IDs and rewrites gpt-image-2 at large sizes. Generic routes must preserve IDs; retain the existing vendor policy only for the Micu host.
- Image2Provider constructs endpoint URLs and retries legacy aliases. Generic bases may already end in /v1; do not append /v1 twice. Automatic vendor alias retries must not apply to generic providers.
- Upstream Rust validates actual image decodes, bounded GIF outputs, SSRF-safe downloads, cancellation-safe cross-process locks and session revisions.
- The Rust implementation supports PNG/JPEG/WebP inputs, unlike the old Python magic-byte acceptance of GIF. Document this migration difference rather than claiming exact parity.
- Upstream tests include STDIO/local HTTP fixtures and installer tests in isolated roots. Keep these; never use personal credentials for verification.
- Existing local Python baseline: 222 passed. Python 3.10 download timeout bug and ASCII JSON encoding remain isolated to the rollback runtime.
