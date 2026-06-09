# Workspace Index

This directory stores project maintenance memory for AI-assisted work on `image-generation-tool`.

## Project Direction

`image-generation-tool` is a generic OpenAI-compatible image MCP server. The current maintenance direction is:

- Keep provider profiles in `config.json` as a core feature.
- Preserve explicit `provider`, `base_url`, `api_key`, and `model` overrides on tool calls.
- Prefer generic `IMAGE_API_*` configuration names for new work while keeping existing legacy aliases compatible.
- Do not rewrite docs or specs as a single-vendor MCP.

## Active Developers

| Developer | Last Active | Sessions | Active File |
| --- | --- | ---: | --- |
| project-maintainers | 2026-06-09 | 1 | [project-maintainers/index.md](./project-maintainers/index.md) |

## How To Resume

1. Read `AGENTS.md`.
2. Run `python ./.trellis/scripts/get_context.py --mode packages`.
3. Read `.trellis/spec/backend/index.md` and any linked guide relevant to the task.
4. Check `git status --short` before editing; this repo may have concurrent runtime-code work.
