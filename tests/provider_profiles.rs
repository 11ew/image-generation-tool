use std::path::Path;

use micu_devtools::{Result, mock::MockMicu, stdio::Session};
use serde_json::json;

fn binary() -> &'static Path {
    Path::new(env!("CARGO_BIN_EXE_image-generation-tool"))
}

#[test]
fn provider_selection_and_explicit_overrides_reach_the_selected_endpoint() -> Result<()> {
    let root = tempfile::tempdir()?;
    let first_api = MockMicu::new()?;
    let second_api = MockMicu::new()?;
    let config_path = root.path().join("providers.json");
    let first_environment = first_api.env();
    let fixture_key = first_environment
        .iter()
        .find(|(name, _)| *name == "MICU_API_KEY")
        .unwrap()
        .1;
    std::fs::write(
        &config_path,
        serde_json::to_vec(&json!({
            "default_provider": "first",
            "providers": {
                "first": {"base_url": first_api.http.url.as_str(), "api_key": fixture_key, "model": "custom-image-alpha", "protocol": "openai"},
                "second": {"base_url": format!("{}/v1", second_api.http.url.as_str()), "api_key": fixture_key, "model": "custom-image-beta", "protocol": "openai"}
            }
        }))?,
    )?;
    let config_text = config_path.to_str().unwrap();
    let mut server = Session::new(
        binary(),
        root.path(),
        &[
            ("IMAGE_API_CONFIG", config_text),
            ("IMAGE_API_PROTOCOL", "openai"),
            ("IMAGE_API_MODEL", "environment-model"),
            ("IMAGE_API_KEY", "wrong-environment-key"),
        ],
    )?;
    server.initialize()?;
    let first_reply = server.call(
        "image_generate",
        json!({"prompt": "中文小猫 café", "size": "2048x2048"}),
    )?;
    assert_eq!(first_reply["ok"], true, "{first_reply}");
    assert_eq!(first_reply["model"], "custom-image-alpha");
    assert_eq!(first_api.requests().len(), 1);
    assert!(first_api.requests()[0].authorization_valid);
    assert_eq!(first_api.requests()[0].fields["prompt"], "中文小猫 café");
    assert!(second_api.requests().is_empty());

    let second_reply = server.call("image_generate", json!({
        "prompt": "second", "provider": "second", "model": "explicit-model", "quality": "provider-specific"
    }))?;
    assert_eq!(second_reply["ok"], true, "{second_reply}");
    assert_eq!(second_api.requests()[0].fields["model"], "explicit-model");
    assert_eq!(second_api.requests()[0].path, "/v1/images/generations");
    assert_eq!(
        second_api.requests()[0].fields["quality"],
        "provider-specific"
    );

    let override_reply = server.call("image_generate", json!({
        "prompt": "override", "provider": "first", "base_url": second_api.http.url.as_str(), "api_key": fixture_key
    }))?;
    assert_eq!(override_reply["ok"], true, "{override_reply}");
    assert_eq!(second_api.requests().len(), 2);
    assert_eq!(
        second_api.requests()[1].fields["model"],
        "custom-image-alpha"
    );
    let manifest = server.call("server_info", json!({"provider": "second"}))?;
    assert_eq!(manifest["default_model"], "custom-image-beta");
    assert_eq!(manifest["routing_protocol"], "openai");
    assert!(!manifest.to_string().contains(fixture_key));

    let input_path = root.path().join("input.png");
    std::fs::write(&input_path, micu_devtools::mock::png(32, 24, 1)?)?;
    for (tool, arguments) in [
        (
            "image_edit",
            json!({"prompt":"edit", "provider":"second", "image_path":input_path}),
        ),
        (
            "image_batch_edit",
            json!({"prompt":"batch", "provider":"second", "image_paths":[input_path]}),
        ),
        (
            "image_multi_reference",
            json!({"prompt":"combine", "provider":"second", "image_paths":[input_path, input_path]}),
        ),
    ] {
        let reply = server.call(tool, arguments)?;
        assert_eq!(reply["ok"], true, "{tool}: {reply}");
        let captures = second_api.requests();
        let sent = captures.last().unwrap();
        assert_eq!(sent.path, "/v1/images/edits");
        assert_eq!(sent.fields["model"], "custom-image-beta");
        assert!(sent.authorization_valid);
    }
    assert_eq!(first_api.requests().len(), 1);
    Ok(())
}

#[test]
fn generic_large_images_and_sessions_preserve_explicit_model_ids() -> Result<()> {
    let root = tempfile::tempdir()?;
    let api = MockMicu::new()?;
    let mut environment = api.env();
    environment.push(("IMAGE_API_PROTOCOL", "openai"));
    let mut server = Session::new(binary(), root.path(), &environment)?;
    server.initialize()?;
    let created = server.call(
        "image_generate",
        json!({
            "prompt":"create", "model":"gpt-image-2", "size":"2048x2048", "session_id":"new"
        }),
    )?;
    assert_eq!(created["ok"], true, "{created}");
    assert_eq!(api.requests()[0].fields["model"], "gpt-image-2");
    let edited = server.call(
        "image_edit",
        json!({"prompt":"edit", "session_id":created["session"]["id"]}),
    )?;
    assert_eq!(edited["ok"], true, "{edited}");
    assert_eq!(api.requests()[1].fields["model"], "gpt-image-2");
    assert_eq!(api.requests()[1].path, "/v1/images/edits");
    Ok(())
}

#[test]
fn invalid_connection_selection_fails_before_any_upstream_call() -> Result<()> {
    let root = tempfile::tempdir()?;
    let api = MockMicu::new()?;
    let mut environment = api.env();
    environment.push(("IMAGE_API_PROTOCOL", "openai"));
    let mut server = Session::new(binary(), root.path(), &environment)?;
    server.initialize()?;
    for arguments in [
        json!({"prompt": "x", "provider": "missing"}),
        json!({"prompt": "x", "base_url": "file:///tmp/payload"}),
        json!({"prompt": "x", "base_url": "https://user:secret@example.test"}),
        json!({"prompt": "x", "base_url": "https://example.test?api_key=secret"}),
    ] {
        let reply = server.call("image_generate", arguments);
        assert!(reply.is_err() || reply.as_ref().is_ok_and(|value| value["ok"] != true));
    }
    assert!(api.requests().is_empty());
    Ok(())
}
