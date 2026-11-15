# Rust provider and migration contracts

## 1. Scope / Trigger

Apply when changing Rust configuration, MCP inputs, provider routing, credentials or installation. Upstream baseline is v0.6.0, commit 45419b2. Rust is the only runtime in the checkout; recover older versions through Git history (pre-migration commit bfdc9f1).

## 2. Signatures

- `EnvironmentSnapshot::from_map(BTreeMap<String, String>) -> Self` normalizes generic env aliases once.
- `Config::load_provider_file(&mut self, &mut EnvironmentSnapshot, &PathSource) -> Result<(), ConfigError>` reads startup configuration and resolves save roots.
- `Config::select_connection(&self, &ConnectionSelection) -> Result<Self, ConfigError>` selects profile/base URL without mutating shared state.
- `ToolEngine::select_connection(&self, &ConnectionSelection) -> Result<Self, ToolFailure>` binds a provider to the shared HTTP executor at the MCP boundary.
- `RoutingPolicy::{OpenAi, Micu}` owns model policy; all tools use the selected policy.
- `image-generation-tool [serve|install|doctor|reset|credentials|version]` is the public executable.

## 3. Contracts

- Explicit tool `provider`, `base_url`, `api_key`, `model` > selected profile > environment > defaults.
- `config.json`: optional `default_provider`, optional `save_dir`, `providers` object. Each profile may contain `base_url`, `api_key`, `model`, `protocol` (`openai` or `micu`).
- `IMAGE_API_*` aliases override legacy `MICU_*` variables. `IMAGE_API_CONFIG` selects an explicit file; otherwise search cwd, executable directory, then local-data/image-generation-tool/config.json.
- File `save_dir` defines both safe root and default directory; relative paths resolve against startup cwd. File reads are capped at 1 MiB. Existing invalid Windows backslash escape repair is retained.
- `ConnectionSelection` is parsed once before tool dispatch, so batch/session internal calls retain the already-selected connection. HTTP pools and concurrency gates are shared across selections.
- OpenAI mode accepts configured/explicit model IDs without alias rewrites or model fallback. Micu hostnames auto-select Micu policy; `protocol` can select it for an explicit adapter profile.
- OutputSaver retains startup download safety policy. CDN host exceptions and fake IP are explicit opt-ins, never implicit vendor defaults.
- Session revisions do not store keys, provider names, or URLs. Clients repeat provider/base_url on later calls. Image generation returns list-shaped `saved`; editing returns an object.
- Installer retains the absolute config path and writes only the image-generation-tool client section. It must not write provider keys into client configs.
- Keep the stable `.cache/micu-image/bigsize.lock` location so separate MCP processes coordinate on the same file.

## 4. Validation & Error Matrix

| Input | Required behavior |
| --- | --- |
| Missing explicit config file / malformed JSON / wrong field types | Startup error without echoing file contents or keys |
| Unknown provider / missing default profile | Fail before network access |
| Credentials/query/fragment in URL, non-HTTP scheme | Reject at connection boundary without echoing credentials |
| HTTP/HTTPS API endpoint, including non-default HTTP profile | Accept; image download SSRF policy remains independent |
| Generic unknown model ID | Pass through to selected Images API |
| Micu unsupported model ID | Existing adapter validation; redact keys |
| Non-sk ASCII token | Accept; vendor prefixes are not a generic contract |
| Header whitespace/control or empty token in credential setup | Reject |
| Corrupt image / GIF input | Local rejection before upload |

## 5. Good / Base / Bad Cases

- Good: provider A and B point at distinct HTTP fixtures; changing provider changes URL/key/model together.
- Base: no profile selected; environment supplies endpoint/key/model.
- Bad: `/v1` base becomes `/v1/v1`; generic 2K request gets rewritten to a Micu model; installing a Rust release silently reads a different cwd config.

## 6. Tests Required

- `tests/provider_profiles.rs`: real STDIO + local HTTP asserts precedence, keys, UTF-8, endpoint paths, no vendor model rewrite, invalid selection before HTTP.
- `src/config/profiles.rs` tests: aliases, default/explicit profiles, config save root, error redaction and Windows escape compatibility.
- Retain upstream session, image decode, SSRF, concurrency and isolated installer tests. Upstream fixtures explicitly choose Micu policy; generic fixtures explicitly choose OpenAI policy.
- Required verification: fmt, Clippy, Rust workspace tests and source audit; Python is used only by local agent workflow scripts.
- Windows needs a compatible native linker/C compiler; Rust installation alone is insufficient. Local GNU validation may use a portable compiler under ignored target/toolchains; do not commit machine-specific paths.

## 7. Wrong vs Correct

Wrong: add provider flags/checks inside every image tool or copy the whole upstream tree over config.json and local workflow.

Correct: validate at startup/MCP entry, produce a selected immutable Config/provider, then let tools trust it. Import only reviewed upstream runtime/test/tooling paths and preserve local secrets and project guidance.
