use std::{
    collections::BTreeMap,
    ffi::OsString,
    path::{Path, PathBuf},
};

use micu_image_mcp::installer::{
    ClientLaunchSpec,
    claude::{
        merge_config as merge_claude_config, parse_config_launch as parse_claude_launch,
        reset_config as reset_claude_config,
    },
    codex::{merge_config, parse_config_launch, reset_config},
};

fn launch(command: impl Into<PathBuf>) -> ClientLaunchSpec {
    ClientLaunchSpec::new(
        command.into(),
        Vec::new(),
        BTreeMap::from([
            (
                "MICU_SAVE_DIR".into(),
                "C:\\Users\\张三\\Pictures\\米醋 图像".into(),
            ),
            (
                "MICU_SAVE_DIR_ROOT".into(),
                "C:\\Users\\张三\\Pictures\\米醋 图像".into(),
            ),
        ]),
    )
}

fn assert_codex_round_trip(path: &str) {
    let expected = launch(PathBuf::from(path));
    let rendered = merge_config("", &expected).unwrap_or_else(|error| panic!("{path}: {error}"));
    let parsed = parse_config_launch(&rendered)
        .unwrap_or_else(|error| panic!("{path}: {error}"))
        .unwrap_or_else(|| panic!("{path}: image-generation-tool missing"));
    assert_eq!(parsed, expected, "serialized TOML must preserve {path:?}");
}

#[test]
fn codex_config_windows_backslash_regression_issue_4() {
    let expected = ClientLaunchSpec::new(
        PathBuf::from(r"C:\Python313\python.exe"),
        vec![OsString::from(r"E:\image-generation-tool-main\server.py")],
        BTreeMap::from([
            (
                "MICU_SAVE_DIR".into(),
                r"C:\Users\Neo\Pictures\micu-out".into(),
            ),
            (
                "MICU_SAVE_DIR_ROOT".into(),
                r"C:\Users\Neo\Pictures\micu-out".into(),
            ),
        ]),
    );
    let rendered = merge_config("", &expected).unwrap_or_else(|error| panic!("{error}"));

    // This is the actual failure mode reported in #4: a parser must accept the serialized
    // document and recover the original Windows paths exactly. Quote style is irrelevant.
    let parsed = parse_config_launch(&rendered)
        .unwrap_or_else(|error| panic!("{error}"))
        .unwrap_or_else(|| panic!("image-generation-tool missing"));
    assert_eq!(parsed, expected);
}

#[test]
fn codex_config_round_trips_windows_path_matrix() {
    for path in [
        r"C:\Python313\python.exe",
        r"C:\Program Files\Micu MCP\image-generation-tool.exe",
        r"C:\Users\Neo\Pictures\micu-out",
        r"C:\Users\张三\Pictures\米醋 图像",
        r"D:\dev\image-generation-tool\target\release\image-generation-tool.exe",
        r"\\server\share\micu image\image-generation-tool.exe",
        r"\\?\C:\very long directory\image-generation-tool.exe",
        r"C:\Users\O'Brien\Pictures\micu-out",
        "C:\\path with \"double quote\"\\image-generation-tool.exe",
        r"C:\path with # hash\image-generation-tool.exe",
        r"C:\path=with=equals\image-generation-tool.exe",
        "C:\\trailing\\",
        "C:\\",
    ] {
        assert_codex_round_trip(path);
    }
}

#[test]
fn codex_config_round_trips_posix_path_matrix() {
    for path in [
        "/Users/neo/Micu Image/image-generation-tool",
        "/home/neo/图片/米醋",
        "/tmp/a'b/image-generation-tool",
        "/tmp/a\"b/image-generation-tool",
        "/tmp/a#b/image-generation-tool",
        "/tmp/a=b/image-generation-tool",
    ] {
        assert_codex_round_trip(path);
    }
}

#[test]
fn codex_merge_is_idempotent_and_preserves_comments_unknown_fields_and_other_servers() {
    let existing = r#"# keep this comment
model = 'gpt-test'

[mcp_servers.other]
command = 'other'
unknown = 'keep'

[mcp_servers.image-generation-tool]
command = 'old'
custom = 'preserve-me'

[mcp_servers.image-generation-tool.env]
MICU_API_KEY = 'remove-me'
IMAGE_API_KEY = 'remove-generic-key'
IMAGE_API_MODEL = 'stale-generic-model'
CUSTOM_ENV = 'keep-env'
"#;
    let expected = launch(r"C:\Program Files\Micu MCP\image-generation-tool.exe");
    let first = merge_config(existing, &expected).unwrap_or_else(|error| panic!("{error}"));
    let second = merge_config(&first, &expected).unwrap_or_else(|error| panic!("{error}"));

    assert_eq!(second, first);
    assert!(first.contains("# keep this comment"));
    assert!(first.contains("[mcp_servers.other]"));
    assert!(first.contains("unknown = 'keep'"));
    assert!(first.contains("custom = 'preserve-me'"));
    assert!(first.contains("CUSTOM_ENV = 'keep-env'"));
    assert!(!first.contains("MICU_API_KEY"));
    assert!(!first.contains("IMAGE_API_KEY"));
    assert!(!first.contains("stale-generic-model"));
    let parsed = parse_config_launch(&first)
        .unwrap_or_else(|error| panic!("{error}"))
        .unwrap_or_else(|| panic!("image-generation-tool missing"));
    assert_eq!(parsed.command(), expected.command());
    assert_eq!(parsed.args(), expected.args());
    for (name, value) in expected.env() {
        assert_eq!(parsed.env().get(name), Some(value));
    }
    assert_eq!(
        parsed.env().get("CUSTOM_ENV").map(String::as_str),
        Some("keep-env")
    );
}

#[test]
fn codex_reset_removes_only_micu_image_sections() {
    let existing = merge_config(
        "model = 'gpt-test'\n\n[mcp_servers.other]\ncommand = 'other'\n",
        &launch("/opt/image-generation-tool"),
    )
    .unwrap_or_else(|error| panic!("{error}"));
    let reset = reset_config(&existing)
        .unwrap_or_else(|error| panic!("{error}"))
        .unwrap_or_else(|| panic!("expected a changed document"));
    assert!(reset.contains("model = 'gpt-test'"));
    assert!(reset.contains("[mcp_servers.other]"));
    assert!(!reset.contains("mcp_servers.image-generation-tool"));
}

#[test]
fn installers_remove_stale_managed_environment_but_preserve_unknown_environment() {
    let launch = ClientLaunchSpec::new(
        PathBuf::from("/stable/image-generation-tool"),
        Vec::new(),
        BTreeMap::from([("MICU_SAVE_DIR".into(), "/new/output".into())]),
    );
    let codex_existing = r#"[mcp_servers.image-generation-tool]
command = 'old'
args = []

[mcp_servers.image-generation-tool.env]
MICU_BASEURL = 'https://old.example'
MICU_INPUT_ROOT = '/old/input'
CUSTOM_ENV = 'keep'
"#;
    let codex = merge_config(codex_existing, &launch).unwrap_or_else(|error| panic!("{error}"));
    assert!(!codex.contains("MICU_BASEURL"));
    assert!(!codex.contains("MICU_INPUT_ROOT"));
    assert!(codex.contains("CUSTOM_ENV = 'keep'"));

    let claude_existing = r#"{
      "mcpServers": {
        "image-generation-tool": {
          "command": "old",
          "args": [],
          "env": {
            "MICU_BASEURL": "https://old.example",
            "MICU_INPUT_ROOT": "/old/input",
            "CUSTOM_ENV": "keep"
          }
        }
      }
    }"#;
    let claude =
        merge_claude_config(claude_existing, &launch).unwrap_or_else(|error| panic!("{error}"));
    assert!(!claude.contains("MICU_BASEURL"));
    assert!(!claude.contains("MICU_INPUT_ROOT"));
    assert!(claude.contains("CUSTOM_ENV"));
}

#[cfg(unix)]
#[test]
fn codex_config_rejects_non_unicode_paths_instead_of_lossy_rewriting() {
    use std::os::unix::ffi::OsStringExt;

    let path = PathBuf::from(OsString::from_vec(b"/tmp/micu-\xff".to_vec()));
    let error = merge_config("", &launch(path)).expect_err("non-Unicode path must fail");
    assert!(error.to_string().contains("Unicode"));
}

#[test]
fn client_launch_spec_command_is_a_path_and_args_are_separate() {
    let spec = launch("/opt/Micu MCP/image-generation-tool");
    assert_eq!(
        spec.command(),
        Path::new("/opt/Micu MCP/image-generation-tool")
    );
    assert!(spec.args().is_empty());
}

#[test]
fn claude_json_round_trips_windows_paths_and_preserves_unknown_fields() {
    let existing = r#"{
      "theme": "dark",
      "mcpServers": {
        "other": {"command": "other"},
        "image-generation-tool": {"command": "old", "custom": "keep", "env": {"CUSTOM_ENV": "keep"}}
      }
    }"#;
    let expected = ClientLaunchSpec::new(
        PathBuf::from(r"C:\Program Files\Micu MCP\image-generation-tool.exe"),
        Vec::new(),
        BTreeMap::from([
            ("MICU_API_KEY".into(), "must-not-persist".into()),
            (
                "MICU_SAVE_DIR".into(),
                r"C:\Users\O'Brien\Pictures\米醋 图像".into(),
            ),
        ]),
    );
    let first = merge_claude_config(existing, &expected).unwrap_or_else(|error| panic!("{error}"));
    let second = merge_claude_config(&first, &expected).unwrap_or_else(|error| panic!("{error}"));
    assert_eq!(second, first);

    let raw: serde_json::Value =
        serde_json::from_str(&first).unwrap_or_else(|error| panic!("{error}"));
    assert_eq!(raw["theme"], "dark");
    assert_eq!(raw["mcpServers"]["other"]["command"], "other");
    assert_eq!(raw["mcpServers"]["image-generation-tool"]["custom"], "keep");
    assert_eq!(
        raw["mcpServers"]["image-generation-tool"]["env"]["CUSTOM_ENV"],
        "keep"
    );
    assert!(first.contains(r"C:\\Program Files\\Micu MCP"));
    assert!(!first.contains("must-not-persist"));
    assert!(!first.contains("MICU_API_KEY"));

    let parsed = parse_claude_launch(&first)
        .unwrap_or_else(|error| panic!("{error}"))
        .unwrap_or_else(|| panic!("image-generation-tool missing"));
    assert_eq!(parsed.command(), expected.command());
    assert_eq!(parsed.args(), expected.args());
    assert_eq!(
        parsed.env().get("MICU_SAVE_DIR"),
        expected.env().get("MICU_SAVE_DIR")
    );
}

#[test]
fn claude_reset_removes_only_micu_image() {
    let existing = merge_claude_config(
        r#"{"theme":"dark","mcpServers":{"other":{"command":"other"}}}"#,
        &launch("/opt/image-generation-tool"),
    )
    .unwrap_or_else(|error| panic!("{error}"));
    let reset = reset_claude_config(&existing)
        .unwrap_or_else(|error| panic!("{error}"))
        .unwrap_or_else(|| panic!("expected a changed document"));
    let raw: serde_json::Value =
        serde_json::from_str(&reset).unwrap_or_else(|error| panic!("{error}"));
    assert_eq!(raw["theme"], "dark");
    assert_eq!(raw["mcpServers"]["other"]["command"], "other");
    assert!(raw["mcpServers"].get("image-generation-tool").is_none());
}

#[test]
fn installers_remove_retired_channel_fields_only_from_the_managed_server() {
    let input = r#"
[mcp_servers.other.env]
GROK_MODEL = "shared-other-app"
MICU_GROK_API_KEY = "other-app-fixture"
[mcp_servers.image-generation-tool]
command = "/old/server"
[mcp_servers.image-generation-tool.env]
MICU_GROK_BASEURL = "https://retired.example.test"
MICU_GROK_SIZE_MODE = "cover"
XAI_MODEL = "old"
GROK_MODEL = "old"
MICU_GROK_API_KEY = "retired-fixture"
KEEP_ME = "custom"
"#;
    let expected = launch("/new/server");
    let rendered = merge_config(input, &expected).unwrap();
    let parsed = parse_config_launch(&rendered).unwrap().unwrap();
    assert_eq!(
        parsed.env().get("KEEP_ME").map(String::as_str),
        Some("custom")
    );
    assert!(
        !parsed
            .env()
            .keys()
            .any(|key| key.contains("GROK") || key.contains("XAI"))
    );
    assert!(rendered.contains("other-app-fixture"));
    assert!(rendered.contains("shared-other-app"));
    assert!(!rendered.contains("retired-fixture"));
}

#[test]
fn codex_launch_allows_omitted_args_but_rejects_wrong_types() {
    let parsed = parse_config_launch("[mcp_servers.image-generation-tool]\ncommand='/server'\n")
        .unwrap()
        .unwrap();
    assert!(parsed.args().is_empty());
    assert_eq!(parsed.command(), Path::new("/server"));
    for args in ["'not-an-array'", "[1]"] {
        let config =
            format!("[mcp_servers.image-generation-tool]\ncommand='/server'\nargs={args}\n");
        assert!(parse_config_launch(&config).is_err());
    }
}
