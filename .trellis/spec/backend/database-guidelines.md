# Database Guidelines

This project has no database, ORM or database migrations. Editing sessions persist as files under the output root. Do not introduce database abstractions for generated images, provider profiles, or task state.

Use the existing storage concepts instead:

- Runtime configuration comes from environment variables and `config.json`.
- Generated images are saved to the configured safe filesystem root.
- Editing revisions live in `.micu-sessions` under that root and are managed by `src/tools/edit_session.rs`.
- Trellis maintenance memory lives under `.trellis/workspace/`.
- Task records live under `.trellis/tasks/`.

If a future task asks for persistence beyond these files, first write a design note explaining why the current config/file model is insufficient.
