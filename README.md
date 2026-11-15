# image-generation-tool

基于 [micu-image-mcp v0.6.0](https://github.com/Subaru486desuwa/micu-image-mcp/tree/v0.6.0) 的 **Rust MCP 图片服务**，面向 OpenAI-compatible Images API，保留本二开项目的多服务商配置与调用时覆盖。

## 构建与启动

需要 Rust 1.88+ 和本机 C/C++ 构建工具。Windows 推荐 Visual Studio Build Tools 的「使用 C++ 的桌面开发」及 Windows SDK；GNU Rust 工具链需兼容的 x64 MinGW。

```sh
cargo build --locked --release --bin image-generation-tool
./target/release/image-generation-tool serve
```

Windows 可执行文件为 `target\release\image-generation-tool.exe`。无参数也启动 STDIO MCP；日志只写 stderr。

## 兼容现有 config.json

现有 `config.json` 无须改名。优先级：**调用参数 > 所选 provider 配置 > 环境变量 > 默认值**。

```json
{
  "default_provider": "my-api",
  "save_dir": "~/Pictures/micu-out",
  "providers": {
    "my-api": {
      "base_url": "https://your-api.example.com/v1",
      "api_key": "your-api-key",
      "model": "gpt-image-2"
    }
  }
}
```

`base_url` 可含 `/v1` 或网关路径；只接受 HTTP/HTTPS，不能包含用户名、密码、查询参数或 fragment。`save_dir` 同时定义输出安全根；相对路径相对于启动目录。Windows JSON 路径推荐 `/` 或 `\\`，兼容旧版非法反斜杠转义修复。

推荐显式设置 `IMAGE_API_CONFIG` 为配置文件绝对路径。省略时依次查找启动目录、可执行文件旁、系统本地数据目录下 `image-generation-tool/config.json`。配置在启动时读取，修改后重连 MCP；错误配置会明确报错，不会悄悄使用另一服务商。

环境变量支持 `IMAGE_API_KEY`、`IMAGE_API_BASEURL`、`IMAGE_API_MODEL`、`IMAGE_API_SAVE_DIR`、`IMAGE_API_SAVE_DIR_ROOT`、`IMAGE_API_INPUT_ROOT`、`IMAGE_API_USE_PROXY`、`IMAGE_API_RESPONSE_FORMAT`。旧 `MICU_*` 名称仍支持，通用名称优先。`.env` 是变量示例，程序不会自动读取 `.env` 文件。

通用服务商保留模型 ID，不因大尺寸自动换模型；非空 `quality` 原样透传。Micu 官方域名启用上游专属路由及 Image 2.6 默认模型；其他网关需要该策略时，可在 provider 中设置 `"protocol": "micu"`，或设置 `IMAGE_API_PROTOCOL=micu`。`protocol=openai` 强制使用通用策略。

## MCP 客户端

Codex 示例（将路径替换为本机实际绝对路径）：

```toml
[mcp_servers.image-generation-tool]
command = 'C:\path\image-generation-tool.exe'
args = ['serve']

[mcp_servers.image-generation-tool.env]
IMAGE_API_CONFIG = 'C:\path\config.json'
```

Claude Code / 通用 JSON 客户端：

```json
{
  "mcpServers": {
    "image-generation-tool": {
      "command": "C:/path/image-generation-tool.exe",
      "args": ["serve"],
      "env": {"IMAGE_API_CONFIG": "C:/path/config.json"}
    }
  }
}
```

cc-switch 可导入上述 JSON。自动安装入口为 `image-generation-tool install`，支持 `--no-codex`、`--no-claude`、`--yes`、`--save-dir`、`--baseurl`；也可在源码目录运行 `scripts/install.ps1` / `scripts/install.sh`，先构建再安装。安装器仅替换 `image-generation-tool` 配置节并备份旧文件，保留其他 MCP；将 binary 复制到稳定用户目录并记录 `IMAGE_API_CONFIG` 的绝对路径。密钥留在 provider 文件或系统凭据库，不写入客户端配置。

`doctor` 检查安装；`reset` 仅移除该 MCP 配置，不删除图片和会话。已有 Python 客户端不会自动切换，需运行安装器或修改 command 后重连。

## 工具

| 工具 | 用途 |
| --- | --- |
| `image_generate` | 文生图、quality、output_format，可创建或继续会话 |
| `image_edit` | 图片编辑、PNG alpha 蒙版，可继续会话 |
| `image_batch_edit` | 逐张编辑 1–20 张图 |
| `image_multi_reference` | 2–10 张参考图融合 |
| `server_info` | 实际配置、路由模式与安全约束，不查询远端 |

图像工具均支持 `provider`、`base_url`、`api_key`、`model`；`server_info` 可通过 provider/base_url 查看所选连接。示例：

```json
{"prompt":"画一只猫","provider":"my-api","model":"gpt-image-2","quality":"high","size":"1024x1024"}
```

`output_format` 可为 png/jpeg/webp/gif，但实际支持取决于服务商。Micu GIF 仅限 2.6 模型，提示词应明确要求动画。以返回 `saved[].format`、`actual_size` 和 GIF 的 `frame_count` 为准。

## 多轮编辑

首次生成或编辑传 `session_id="new"`；后续传返回的 `session.id`，可省略输入图路径。`context` 保存长期约束，新值覆盖旧值，null 删除约束；`parent_revision` 从旧版本分支。新主题创建新会话。

```json
{"prompt":"红衣女孩站在海边","provider":"my-api","session_id":"new","context":{"identity":"保持人物身份"}}
```

后续持续传同一 provider（显式覆盖地址时也需重复传入），连接信息和密钥不会写入会话。会话存在输出根的 `.micu-sessions` 下，重启可恢复；失败调用不会推进版本。生成的 saved 是列表，编辑的 saved 是对象。

## 迁移差异与安全边界

- Rust 输入支持 PNG/JPEG/WebP，完整解码验证；GIF 可输出但不能作为编辑输入。单图最多 4 MiB，多参考图总量最多 8 MiB，远端响应最多 25 MiB。
- 通用模式只调用 Images API，不自动改模型或退到 chat/completions。模型、quality、格式、实际分辨率最终由服务商决定。
- 大尺寸串行并通过跨进程锁协调，取消释放锁。输出受安全根和原子写约束；URL 下载阻止内网、限制大小与总时间。
- 不默认信任任何厂商 CDN 或 fake IP。确需代理 fake-IP 时，同时显式设置 `IMAGE_API_TRUSTED_DOWNLOAD_HOSTS` 与 `IMAGE_API_ALLOW_FAKE_IP_DOWNLOAD=1`。
- 当前版本不包含旧版的 Grok 专属适配器和输出缩放策略。
- 仓库仅维护 Rust 运行时。需要恢复旧版时通过 Git 历史回退；迁移前版本为 `bfdc9f1`。

## 开发与验证

```sh
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace --all-targets
```

Rust 测试通过本地 HTTP fixture 和隔离客户端目录覆盖协议、配置、图片安全、会话、并发与安装器，不调用付费生图接口。`devtools` 的在线探测是上游厂商专用维护工具，须显式开启；不要用于通用服务商验收。

Windows 的真实 UNC/SMB 共享测试需管理员权限，默认忽略；在专用测试机上用 `cargo test --test sandbox_paths windows_unc_share -- --ignored` 单独运行。普通测试不创建系统共享。

上游来源固定于 `45419b21af266de0b9a28f85ec11408477c4bf88`。本项目保留独立配置和品牌，不整体合并上游的个人工作流与发布配置。
