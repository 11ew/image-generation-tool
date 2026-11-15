# Workspace Index - project-maintainers

## Summary

This workspace captures project-level maintenance memory that should be available to any future AI agent, independent of a personal developer identity.

## Sessions

| Session | Date | Title | Journal |
| --- | --- | --- | --- |
| 1 | 2026-06-09 | Initialize Trellis for generic image MCP maintenance | [journal-1.md](./journal-1.md) |
| 2 | 2026-11-15 | Rust provider migration from upstream v0.6.0 | [journal-1.md](./journal-1.md) |

## Current Project Notes

- The Rust package and binary are `image-generation-tool`; the library import name remains `micu_image_mcp` for upstream compatibility.
- The repository direction is OpenAI-compatible generic image generation APIs, not a single-vendor server.
- Provider/base URL/config-file behavior is a design pillar and should not be treated as legacy.
- Primary runtime is Rust under `src/`; the Python runtime was removed at user request; Git commit bfdc9f1 is the pre-migration recovery point.
- Trellis specs under `.trellis/spec/backend/` are the first stop before runtime edits.
