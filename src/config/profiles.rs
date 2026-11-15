use std::{collections::BTreeMap, io::Read, path::PathBuf};

use secrecy::{ExposeSecret, SecretString};
use serde::{Deserialize, Deserializer};
use url::Url;

use super::{
    Config, ConfigError, CredentialStatus, EnvironmentSnapshot, PathSource, RoutingPolicy,
    is_safe_base_url,
};

#[derive(Clone, Debug, Deserialize)]
pub(crate) struct ProviderProfile {
    #[serde(default, deserialize_with = "deserialize_base_url")]
    base_url: Option<Url>,
    #[serde(default, deserialize_with = "deserialize_key")]
    api_key: Option<SecretString>,
    model: Option<String>,
    protocol: Option<RoutingPolicy>,
}

#[derive(Default, Deserialize)]
pub(crate) struct ConnectionSelection {
    pub provider: Option<String>,
    pub base_url: Option<String>,
}

#[derive(Deserialize)]
struct ProviderFile {
    default_provider: Option<String>,
    save_dir: Option<String>,
    #[serde(default)]
    providers: BTreeMap<String, ProviderProfile>,
}

fn deserialize_key<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> Result<Option<SecretString>, D::Error> {
    Option::<String>::deserialize(deserializer).map(|key| key.map(Into::into))
}

fn deserialize_base_url<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> Result<Option<Url>, D::Error> {
    Option::<String>::deserialize(deserializer)?
        .map(|raw| parse_base_url(&raw).map_err(serde::de::Error::custom))
        .transpose()
}

pub(crate) fn parse_base_url(raw: &str) -> Result<Url, ConfigError> {
    let base_url =
        Url::parse(raw.trim()).map_err(|_| ConfigError::Profile("base_url 不是合法 URL".into()))?;
    if !is_safe_base_url(&base_url) {
        return Err(ConfigError::Profile(
            "base_url 仅允许 HTTP/HTTPS，且不能包含用户名、密码、查询参数或 fragment".into(),
        ));
    }
    Ok(base_url)
}

impl Config {
    pub(crate) fn load_provider_file(
        &mut self,
        environment: &mut EnvironmentSnapshot,
        source: &PathSource,
    ) -> Result<(), ConfigError> {
        let explicit_path = environment.get("MICU_CONFIG");
        let path = match explicit_path {
            Some(raw) => expand_config_path(raw, source)?,
            None => {
                let candidates = [
                    source.startup_cwd.join("config.json"),
                    source
                        .executable
                        .parent()
                        .unwrap_or(&source.startup_cwd)
                        .join("config.json"),
                    source.data_local.join("image-generation-tool/config.json"),
                ];
                let Some(path) = candidates.into_iter().find(|path| path.is_file()) else {
                    return Ok(());
                };
                path
            }
        };
        let file = std::fs::File::open(&path).map_err(|_| {
            ConfigError::Profile("无法读取 provider 配置文件；请检查 IMAGE_API_CONFIG".into())
        })?;
        let mut contents = String::new();
        file.take(1024 * 1024 + 1)
            .read_to_string(&mut contents)
            .map_err(|_| ConfigError::Profile("provider 配置必须是 UTF-8 JSON".into()))?;
        if contents.len() > 1024 * 1024 {
            return Err(ConfigError::Profile("provider 配置超过 1 MiB 上限".into()));
        }
        // Preserve the Python fork's tolerance for unescaped Windows path separators.
        let provider_file: ProviderFile =
            serde_json::from_str(contents.trim_start_matches('\u{feff}'))
                .or_else(|_| {
                    serde_json::from_str(&repair_windows_escapes(
                        contents.trim_start_matches('\u{feff}'),
                    ))
                })
                .map_err(|error| {
                    ConfigError::Profile(format!(
                        "provider 配置无效（第 {} 行，第 {} 列）；请检查 JSON 字段类型和 URL",
                        error.line(),
                        error.column()
                    ))
                })?;
        let default_provider = provider_file
            .default_provider
            .filter(|name| !name.trim().is_empty());
        if default_provider
            .as_ref()
            .is_some_and(|name| !provider_file.providers.contains_key(name))
        {
            return Err(ConfigError::Profile(
                "default_provider 未在 providers 中定义".into(),
            ));
        }
        if let Some(save_dir) = provider_file
            .save_dir
            .filter(|path| !path.trim().is_empty())
        {
            let resolved = expand_config_path(save_dir.trim(), source)?;
            let resolved = resolved
                .to_str()
                .ok_or_else(|| ConfigError::Profile("save_dir 必须是 Unicode 路径".into()))?;
            environment.insert("MICU_SAVE_DIR_ROOT", resolved);
            environment.insert("MICU_SAVE_DIR", resolved);
        }
        self.config_path = Some(
            std::fs::canonicalize(path)
                .map_err(|_| ConfigError::Profile("无法定位 provider 配置文件".into()))?,
        );
        self.default_provider = default_provider;
        self.providers = provider_file.providers;
        Ok(())
    }

    pub(crate) fn select_connection(
        &self,
        selection: &ConnectionSelection,
    ) -> Result<Self, ConfigError> {
        let selected_name = selection
            .provider
            .as_deref()
            .map(str::trim)
            .filter(|name| !name.is_empty())
            .or(self.default_provider.as_deref());
        let profile = selected_name
            .map(|name| {
                self.providers.get(name).ok_or_else(|| {
                    ConfigError::Profile("指定 provider 未在 config.json 中定义".into())
                })
            })
            .transpose()?;
        let mut selected = self.clone();
        if let Some(profile) = profile {
            if let Some(base_url) = &profile.base_url {
                selected.base_url = base_url.clone();
            }
            if let Some(api_key) = &profile.api_key {
                selected.api_key = api_key.clone();
                selected.credential_status = if api_key.expose_secret().is_empty() {
                    CredentialStatus::Missing
                } else {
                    CredentialStatus::ProviderProfile
                };
            }
        }
        selected.routing_policy = profile
            .and_then(|profile| profile.protocol)
            .or(self.protocol_override)
            .unwrap_or_else(|| {
                if selected.base_url == self.base_url {
                    self.routing_policy
                } else {
                    RoutingPolicy::for_url(&selected.base_url)
                }
            });
        if let Some(raw) = selection
            .base_url
            .as_deref()
            .filter(|raw| !raw.trim().is_empty())
        {
            let base_url = parse_base_url(raw)?;
            if base_url != selected.base_url {
                selected.routing_policy = RoutingPolicy::for_url(&base_url);
            }
            selected.base_url = base_url;
        }
        let model = profile
            .and_then(|profile| profile.model.as_deref())
            .or(self.environment_model.as_deref())
            .map(|model| match selected.routing_policy {
                RoutingPolicy::OpenAi => model,
                RoutingPolicy::Micu => crate::domain::routing::canonical_model(model),
            });
        let (generate_default, edit_default) = match selected.routing_policy {
            RoutingPolicy::OpenAi => ("gpt-image-2", "gpt-image-2"),
            RoutingPolicy::Micu => (
                crate::domain::routing::FLARE_2_6_MODEL,
                crate::domain::routing::SUNBURST_2_6_MODEL,
            ),
        };
        selected.default_model = model.unwrap_or(generate_default).to_owned();
        selected.default_edit_model = model.unwrap_or(edit_default).to_owned();
        Ok(selected)
    }
}

fn expand_config_path(raw: &str, source: &PathSource) -> Result<PathBuf, ConfigError> {
    let path = if raw == "~" {
        source.home.clone()
    } else if let Some(tail) = raw.strip_prefix("~/").or_else(|| raw.strip_prefix("~\\")) {
        source.home.join(tail)
    } else if raw.starts_with('~') {
        return Err(ConfigError::Profile("路径仅支持 ~ 或 ~/ 前缀".into()));
    } else {
        PathBuf::from(raw)
    };
    Ok(if path.is_absolute() {
        path
    } else {
        source.startup_cwd.join(path)
    })
}

fn repair_windows_escapes(contents: &str) -> String {
    let mut repaired = String::with_capacity(contents.len());
    let mut characters = contents.chars().peekable();
    let mut in_string = false;
    while let Some(character) = characters.next() {
        match character {
            '"' => {
                in_string = !in_string;
                repaired.push(character);
            }
            '\\' if in_string => {
                repaired.push('\\');
                if characters
                    .peek()
                    .is_some_and(|next| "\"\\/bfnrtu".contains(*next))
                {
                    repaired.push(characters.next().expect("peeked escape character"));
                } else {
                    repaired.push('\\');
                }
            }
            _ => repaired.push(character),
        }
    }
    repaired
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn configuration_precedence_and_path_normalization_are_frozen_at_startup() {
        let root = tempfile::tempdir().unwrap();
        let config_path = root.path().join("config.json");
        std::fs::write(&config_path, r#"{
            "default_provider": "primary",
            "save_dir": "./images",
            "providers": {
                "primary": {"base_url": "https://first.example/v1", "api_key": "profile-secret", "model": "profile-model"},
                "secondary": {"base_url": "http://second.example"}
            }
        }"#).unwrap();
        let mut environment = EnvironmentSnapshot::from_map(BTreeMap::from([
            ("IMAGE_API_KEY".into(), "generic-secret".into()),
            ("MICU_API_KEY".into(), "legacy-secret".into()),
            ("IMAGE_API_MODEL".into(), "environment-model".into()),
            (
                "IMAGE_API_BASEURL".into(),
                "https://environment.example".into(),
            ),
        ]));
        let source = PathSource::new(
            root.path().into(),
            root.path().into(),
            root.path().join("server.exe"),
            root.path().join("local"),
        );
        let mut config = Config::from_env(&environment).unwrap();
        config
            .load_provider_file(&mut environment, &source)
            .unwrap();
        let primary = config
            .select_connection(&ConnectionSelection::default())
            .unwrap();
        assert_eq!(primary.api_key.expose_secret(), "profile-secret");
        assert_eq!(primary.default_model, "profile-model");
        assert_eq!(primary.base_url.as_str(), "https://first.example/v1");
        assert_eq!(primary.routing_policy, RoutingPolicy::OpenAi);
        let remote_http = config
            .select_connection(&ConnectionSelection {
                provider: Some("secondary".into()),
                base_url: None,
            })
            .unwrap();
        assert_eq!(remote_http.base_url.as_str(), "http://second.example/");
        assert_eq!(remote_http.routing_policy, RoutingPolicy::OpenAi);
        assert_eq!(
            PathBuf::from(environment.get("MICU_SAVE_DIR_ROOT").unwrap()),
            root.path().join("images")
        );
        let secondary = config
            .select_connection(&ConnectionSelection {
                provider: Some("secondary".into()),
                base_url: Some("https://override.example/v1".into()),
            })
            .unwrap();
        assert_eq!(secondary.api_key.expose_secret(), "generic-secret");
        assert_eq!(secondary.default_model, "environment-model");
        assert_eq!(secondary.base_url.as_str(), "https://override.example/v1");
        let diagnostic = format!("{config:?}");
        for secret in ["profile-secret", "generic-secret", "legacy-secret"] {
            assert!(!diagnostic.contains(secret));
        }
    }

    #[test]
    fn malformed_profiles_fail_without_echoing_secrets() {
        let root = tempfile::tempdir().unwrap();
        let source = PathSource::new(
            root.path().into(),
            root.path().into(),
            root.path().join("server.exe"),
            root.path().join("local"),
        );
        for contents in [
            r#"{"providers":{"bad":{"base_url":"https://user:secret@example.test"}}}"#,
            r#"{"providers":{"bad":{"api_key":{"secret":"value"}}}}"#,
            r#"{"default_provider":"missing","providers":{}}"#,
        ] {
            std::fs::write(root.path().join("config.json"), contents).unwrap();
            let mut environment = EnvironmentSnapshot::default();
            let mut config = Config::from_env(&environment).unwrap();
            let failure = config
                .load_provider_file(&mut environment, &source)
                .unwrap_err()
                .to_string();
            assert!(!failure.contains("secret"));
        }
    }

    #[test]
    fn windows_path_repair_matches_the_legacy_loader() {
        let repaired = repair_windows_escapes(r#"{"save_dir":"D:\images\output"}"#);
        let parsed: serde_json::Value = serde_json::from_str(&repaired).unwrap();
        assert_eq!(parsed["save_dir"], r"D:\images\output");
    }

    #[test]
    fn environment_protocol_selects_an_adapter_for_a_profile_proxy() {
        let root = tempfile::tempdir().unwrap();
        std::fs::write(root.path().join("config.json"), r#"{"default_provider":"proxy","providers":{"proxy":{"base_url":"https://proxy.example"}}}"#).unwrap();
        let source = PathSource::new(
            root.path().into(),
            root.path().into(),
            root.path().join("server.exe"),
            root.path().join("local"),
        );
        let mut environment = EnvironmentSnapshot::from_map(BTreeMap::from([(
            "IMAGE_API_PROTOCOL".into(),
            "micu".into(),
        )]));
        let mut config = Config::from_env(&environment).unwrap();
        config
            .load_provider_file(&mut environment, &source)
            .unwrap();
        assert_eq!(
            config
                .select_connection(&Default::default())
                .unwrap()
                .routing_policy,
            RoutingPolicy::Micu
        );
    }
}
