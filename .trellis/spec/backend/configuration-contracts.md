# Configuration Contracts

For the primary Rust runtime, also read [Rust Provider Contracts](./rust-provider-contracts.md), including exact aliases, config discovery, profile parsing, and routing modes.

## Provider Model

This project supports generic OpenAI-compatible image APIs. Preserve this precedence model when changing configuration:

```text
explicit tool arguments > provider profile from config.json > environment variables > defaults
```

The important public concepts are:

- `provider`: selects a named profile from `config.json`.
- `base_url`: overrides the upstream API root for a call.
- `api_key`: overrides the selected profile or environment key for a call.
- `model`: may come from the tool argument, provider profile, or environment.
- `config.json`: stores `default_provider`, `save_dir`, and `providers`.

Do not collapse provider profiles into a single vendor-specific environment model. Compatibility aliases such as `MICU_*` can remain, but new docs and new logic should prefer generic names like `IMAGE_API_*`.

## Config File

`config.example.json` demonstrates the shape:

```json
{
  "default_provider": "oneapi",
  "save_dir": "~/Pictures/micu-out",
  "providers": {
    "oneapi": {
      "base_url": "https://your-oneapi.example.com",
      "api_key": "sk-your-oneapi-key",
      "model": "gpt-image-2"
    }
  }
}
```

When modifying parsing behavior, keep malformed config handling at the load boundary. Internal code should consume already-normalized provider profiles.

## Environment Variables

Generic variables are the preferred public spelling:

- `IMAGE_API_CONFIG`
- `IMAGE_API_BASEURL`
- `IMAGE_API_KEY`
- `IMAGE_API_MODEL`
- `IMAGE_API_SAVE_DIR`
- `IMAGE_API_SAVE_DIR_ROOT`
- `IMAGE_API_INPUT_ROOT`
- `IMAGE_API_USE_PROXY`

Legacy variables may be preserved for migration, but avoid introducing new legacy-only names.

## Save Roots

Output paths must stay under the configured safe root. Preserve the existing edge-validation pattern: resolve requested output directories through `src/fs/sandbox.rs`, then let `OutputStore` trust the resulting directory capability.

Do not add ad hoc path checks in every tool body. If a new path-like input appears, route it through the same edge validation layer.
