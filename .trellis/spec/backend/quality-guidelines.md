# Quality Guidelines

## Strict Design Rules

Apply the rules from `AGENTS.md` before writing code:

- Names must disambiguate; banned defaults include `data`, `info`, `result`, `handler`, `manager`, `process`, `utils`, `helper`, `do_*`, and `*_impl`.
- Validate once at system edges and trust explicit invariants inside.
- Comments explain why, not what.
- No flag or bool parameter to handle a special case.
- Keep interfaces narrow and implementations thick.

## Required Patterns

- Prefer existing modules and helper APIs over introducing new files.
- Keep public MCP signatures stable unless the task is explicitly a breaking API change.
- Update `server_info` when runtime capability changes.
- Keep provider/base_url/config behavior generic and OpenAI-compatible.
- Preserve legacy compatibility only where already supported; new naming should use generic `IMAGE_API_*` concepts.

## Forbidden Patterns

- Catch-all utility modules or pass-through wrappers.
- Repeating the same validation check across tool, routing, and save layers.
- Vendor-specific docs or code paths presented as the default generic behavior.
- Logging secrets, image payloads, or local file contents.
- Adding broad refactors while another thread has unrelated runtime edits.

## Testing

Run the smallest test set that covers the changed behavior. Typical commands:

```bash
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace --all-targets
```

The Windows SMB-share capability test is explicitly ignored by default because it creates an operating-system share and requires elevation. Run it separately on a prepared Windows test host with `cargo test --test sandbox_paths windows_unc_share -- --ignored`; report this platform coverage limit.

Use smoke tests only when credentials, network behavior, or MCP startup is in scope. If tests cannot run because credentials are absent, say that explicitly.

## Review Checklist

- Does the change preserve provider profile selection and explicit overrides?
- Are edge inputs validated once with clear messages?
- Are returned dictionaries using descriptive field names?
- Are comments explaining external constraints or design intent?
- Did docs and tests move together with behavior?
