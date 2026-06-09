# Bootstrap Trellis Guidelines

## Goal

Initialize Trellis for this repository so future maintainers can quickly recover the project structure, coding rules, and current product direction.

## Scope

Allowed write paths for this bootstrap were limited to:

- `.trellis/`
- `.agents/`
- `.claude/`
- `.codex/`
- `AGENTS.md`

Runtime files were intentionally excluded because another work thread is modifying them.

## Project Direction Captured

`image-generation-tool` is a generic OpenAI-compatible image MCP server. It should retain:

- Provider profiles loaded from `config.json`.
- Runtime `provider`, `base_url`, `api_key`, and `model` overrides.
- Generic `IMAGE_API_*` environment naming for new work.
- Compatibility with existing package/module names where needed.

## Acceptance Criteria

- `AGENTS.md` contains the strict design rules requested by the user.
- `.trellis/spec/backend/` contains repository-specific guidance, not template placeholders.
- `.trellis/workspace/` records project-level maintenance memory.
- Upstream micu-specific task/archive memory is removed.
- Trellis context scripts can load the package/spec index.

## Completion Notes

Completed on 2026-06-09. See `.trellis/workspace/project-maintainers/journal-1.md`.
