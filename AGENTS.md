# Project Instructions

This repository is `image-generation-tool`, a Python MCP server for OpenAI-compatible image generation APIs. Keep the project generic: provider selection, `base_url` overrides, and `config.json` provider profiles are first-class design concepts. Do not narrow new documentation or code back to one vendor unless a task explicitly targets a vendor-specific adapter.

## Design Rules (strict)

Before changing code, check the design rules below. If a requested change would violate one, stop and explain the smaller redesign needed first.

1. **Names must disambiguate.** Banned defaults: `data`, `info`, `result`, `handler`, `manager`, `process`, `utils`, `helper`, `do_*`, `*_impl`. If you reach for one, rename to describe the specific thing/action.
2. **Validate once at system edges; trust explicit invariants inside.** Do not scatter defensive checks across trusted internal boundaries. No repeated `if x is None: return` / `if (!ptr) return -1;`. If the same check appears 3+ times, redesign the boundary first; do not introduce new wrapper types as the default fix.
3. **Comments say WHY, not WHAT.** Explain intent, constraints, rejected alternatives, non-obvious external requirements. Never paraphrase code.
4. **No flag/bool parameter to handle a special case.** If tempted, stop and propose a redesign before writing code. Prefer separate concepts or separate methods when the variation is real.
5. **Narrow interfaces, thick implementations.** Before adding a public function/method/parameter, justify why an existing abstraction cannot absorb the complexity. Do not create pass-through layers unless they hide complexity, enforce an invariant, or adapt an external dependency.

## Trellis Instructions

This project is managed by Trellis. The working knowledge you need lives under `.trellis/`:

- `.trellis/workflow.md` - development phases, task lifecycle, and skill routing.
- `.trellis/spec/` - project coding guidelines. Read the relevant index before writing code.
- `.trellis/workspace/` - cross-session maintenance memory and journals.
- `.trellis/tasks/` - active and archived task records.

If a Trellis command is available on your platform, prefer it over manual bookkeeping. Codex helpers live in `.agents/skills/` and `.codex/agents/`; Claude helpers live in `.claude/`.

Before modifying runtime files, read `.trellis/spec/backend/index.md`. For this repository, "backend" means the Python MCP server package and its tool boundary, not a database-backed web application.
