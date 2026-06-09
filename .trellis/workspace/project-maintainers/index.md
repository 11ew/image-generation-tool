# Workspace Index - project-maintainers

## Summary

This workspace captures project-level maintenance memory that should be available to any future AI agent, independent of a personal developer identity.

## Sessions

| Session | Date | Title | Journal |
| --- | --- | --- | --- |
| 1 | 2026-06-09 | Initialize Trellis for generic image MCP maintenance | [journal-1.md](./journal-1.md) |

## Current Project Notes

- The package directory is named `micu_image_mcp` for compatibility, but the product is now `image-generation-tool`.
- The repository direction is OpenAI-compatible generic image generation APIs, not a single-vendor server.
- Provider/base URL/config-file behavior is a design pillar and should not be treated as legacy.
- Main runtime entry points are `server.py` and modules under `micu_image_mcp/`.
- Trellis specs under `.trellis/spec/backend/` are the first stop before runtime edits.
