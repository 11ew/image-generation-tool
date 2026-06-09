# Database Guidelines

This project has no database, ORM, migrations, or persisted application records. Do not introduce database abstractions for generated images, provider profiles, or task state.

Use the existing storage concepts instead:

- Runtime configuration comes from environment variables and `config.json`.
- Generated images are saved to the configured safe filesystem root.
- Trellis maintenance memory lives under `.trellis/workspace/`.
- Task records live under `.trellis/tasks/`.

If a future task asks for persistence beyond these files, first write a design note explaining why the current config/file model is insufficient.
