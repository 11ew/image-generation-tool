# Directory Structure

## Repository Shape

```text
server.py                 # MCP entry point and public tool definitions
micu_image_mcp/           # Internal implementation package
tests/                    # Unit and smoke tests
install.py                # Client configuration helper
config.example.json       # Provider-profile example
.trellis/                 # Workflow, specs, tasks, and workspace memory
```

The package directory name is a compatibility artifact. Do not use it as a reason to make new behavior vendor-specific.

## Runtime Module Boundaries

- `server.py` owns MCP tool signatures, public docstrings, and response shape.
- `micu_image_mcp/config.py` owns environment variables, `config.json` loading, provider resolution, and constants.
- `micu_image_mcp/sizes.py` owns size parsing, validation, tiering, and alignment.
- `micu_image_mcp/routing.py` owns model choice, endpoint routing decisions, aspect ratio mapping, and prompt size inference.
- `micu_image_mcp/io_safety.py` owns local path validation, basename validation, image and mask validation, and safe save-root checks.
- `micu_image_mcp/http_client.py` owns upstream HTTP calls, retry policy, stream handling, and response status interpretation.
- `micu_image_mcp/extract.py` owns response payload extraction.
- `micu_image_mcp/save.py` owns image normalization and filesystem writes.
- `micu_image_mcp/locks.py` owns high-resolution request serialization.

Keep code near the module that owns the invariant. For example, a new provider resolution rule belongs in `config.py`, while a new high-resolution lock condition belongs near routing or lock policy, not in a detached pass-through module.

## Naming

Names must describe the specific value or action. Avoid generic defaults from `AGENTS.md`, especially in shared functions, returned dictionaries, and retry or routing code. Prefer names such as `provider_profile`, `image_payload`, `retry_status`, `save_root`, `requested_size`, and `effective_model`.

## Adding Files

Add a module only when it owns a real concept with multiple related operations or an external dependency boundary. Do not create a catch-all utility module. If the file would mostly forward calls to existing modules, extend the owning module instead.
