# image-generation-tool MCP

支持任意 OpenAI 兼容中转 API 的图像生成 MCP server，让 Claude Code / Codex / Cursor 等 MCP 客户端直接生图、改图、批处理、多图参考。

默认使用 `gpt-image-2` / `gpt-image-2-pro`。可选配置 Grok 图像通道，当前实测模型包括：

- `grok-imagine-image-lite`
- `grok-imagine-image`
- `grok-imagine-image-pro`
- `grok-imagine-image-edit`

---

## 功能

| Tool | 说明 |
|---|---|
| `image_generate` | 文生图。支持 1K / 2K / 4K；Grok 支持 1K / 2K 路由 |
| `image_edit` | 单图参考/编辑。image2 走 edits 或 `reference_image`；Grok 走 `reference_image` |
| `image_batch_edit` | 多张图逐张同指令处理 |
| `image_multi_reference` | 2-10 张参考图融合成 1 张新图；Grok 走 `image_urls` |
| `server_info` | 查看 base URL、模型、size 规则、重试策略、安全约束 |

第一次使用前，让 LLM 调一次 `server_info`，可以看到当前运行时配置和可用能力。

---

## 一键安装

```bash
git clone https://github.com/11ew/image-generation-tool.git
cd image-generation-tool
python install.py
```

脚本会：

1. 检查 Python >= 3.10
2. 安装依赖
3. 交互配置 API key、base URL、模型、输出目录
4. 可选配置 Grok 生图 token
5. 写入 `config.json`（后续修改直接编辑此文件）
6. 写入 `~/.claude.json` 和 `~/.codex/config.toml`
7. 启动 server 做一次 initialize 握手

非交互安装：

```bash
IMAGE_API_KEY=sk-... \
IMAGE_API_BASEURL=https://your-proxy.com \
IMAGE_API_SAVE_DIR=~/Pictures/output \
python install.py --yes
```

常用选项：

```bash
python install.py --no-codex          # 不写 Codex 配置
python install.py --no-claude         # 不写 Claude 配置
python install.py --mirror tsinghua   # 国内用清华镜像装 pip 包
```

安装完成后重启 Claude Code / Codex，让 LLM 调 `server_info` 验证。

---

## cc-switch 用户额外步骤

如果你用 [cc-switch](https://github.com/farion1231/cc-switch) 管理 Claude / Codex provider，install.py 写入 `~/.claude.json` 后，cc-switch 不会自动同步，需要手动导入一次：

1. 跑完 `python install.py` 后，打开 cc-switch
2. 进入 **MCP 管理** → 点击 **导入**（从 `~/.claude.json` 扫描）
3. 在列表里勾选 `image-generation-tool`，确认入库

之后切换 provider 时这个 MCP 都会被保留。如果跳过这一步，cc-switch 后续重写 `~/.claude.json` 时可能把 install.py 写入的条目覆盖掉，导致 Claude Code 启动时报 `MCP client failed to start`。

---

## 配置文件

安装后会在仓库根目录生成 `config.json`，支持多 provider 切换：

```json
{
  "default_provider": "DGB",
  "save_dir": "~/Pictures/output",
  "providers": {
    "micu": { "base_url": "https://www.micuapi.ai", "api_key": "sk-...", "model": "gpt-image-2" },
    "DGB": { "base_url": "https://freeapi.dgbmc.top", "api_key": "sk-...", "model": "gpt-image-2" },
    "closeai": { "base_url": "https://api.closeai-proxy.xyz", "api_key": "sk-...", "model": "gpt-image-2" }
  }
}
```

LLM 调用时可通过 `provider` 参数切换：`image_generate(prompt="...", provider="micu")`

后续修改配置直接编辑 `config.json`，无需重跑安装脚本。

---

## Grok 图像通道

Grok 走中转，base URL 默认与主通道共用。额外配置（在 config.json 顶层）：

```json
{
  "grok_api_key": "sk-...",
  "grok_model": "grok-imagine-image-lite",
  "grok_size_mode": "contain"
}
```

或通过环境变量：

```bash
MICU_GROK_API_KEY=sk-...
XAI_MODEL=grok-imagine-image-lite
MICU_GROK_SIZE_MODE=contain
```

Grok 的 `size` 不套用 image2 的 8 倍数和 4096 边长约束。本地只检查 `WxH` 格式，然后映射为：

- `resolution`: `1k` 或 `2k`
- `aspect_ratio`: 最接近的比例，如 `1:1`、`16:9`、`9:16`

Grok 后端返回像素不保证严格等于请求的 `WxH`。MCP 默认会在保存前用 Pillow 归一化到请求尺寸，`grok_size_mode` 可选：

| 值 | 行为 |
|---|---|
| `contain` | 默认。等比缩放，补边到请求尺寸，不裁主体 |
| `cover` | 等比缩放并居中裁切，铺满请求尺寸 |
| `stretch` | 直接拉伸到请求尺寸，可能变形 |
| `backend` | 不做本地后处理，保留 Grok 后端原始像素 |

---

## Size 规则

image2 路径：

- W/H 必须是 8 的倍数，范围 256-4096
- 1K 福利档可能被代理处理到约 1.57MP
- 2K/4K 自动切 `gpt-image-2-pro`，强制 `n=1` 并加跨进程锁

推荐 size：

| 档位 | 推荐值 |
|---|---|
| 1K | `1024x1024`, `1280x720`, `720x1280`, `1024x1536`, `1536x1024` |
| 2K | `2048x2048`, `2048x1152`, `1152x2048` |
| 4K | `3840x2160`, `2160x3840` |

Grok 路径：

- 不强制 8 倍数
- 当前按 1K / 2K 路由
- 4K 请求会映射到 `resolution=2k`

---

## image2 4K 限制

**`image_edit` / `image_multi_reference` 入口直接拒 4K size**（3840×2160 / 2160×3840）。

原因：CF read timeout 120s 硬上限，4K + 参考图稳定 > 120s，撞 524 物理上限。

**4K 文生图（`image_generate`）不受影响**，单张 50-80s 能过。

要 4K 图生图，两步法：

```text
1) image_edit(size="2048x2048", image_path=...)        # 真 2K 写实/风格转换
2) image_generate(size="3840x2160", prompt="<描述同场景>")  # 真 4K 文生
```

---

## ≥2K 并发自动串行

`gpt-image-2-pro` 在底层是串行队列，单张 4K 渲染 ~50-80s。并发 N 张 ≥2K 请求会堆成 N×60s，超过 CF 120s timeout → 524 雪球。

本 server 用双层锁：

| 层 | 类型 | 作用范围 | 实现 |
|---|---|---|---|
| 1 | `asyncio.Semaphore(1)` | 同 MCP 进程内 | 零系统调用本地排队 |
| 2 | 跨进程文件锁 | 整机所有 MCP 进程 | `~/.cache/image-generation-tool/bigsize.lock` |

进程崩溃 → 内核自动关 fd → 锁立即释放，不会留死锁。

1K 请求不走锁，可任意并发。

---

## 安全约束

- **输出目录强制在安全根目录之下**，传 root 之外路径直接拒
- **`basename` 仅允许 `[A-Za-z0-9_-.]`**，禁含 `/` 和 `..`
- **输入图按 magic bytes 校验**为 PNG/JPEG/WebP/GIF，单图 ≤ 4 MB，多图总和 ≤ 8 MB
- **`image_generate` 的 n ∈ [1, 10]**，超出立即拒
- **响应 ≤ 25 MB**，超过中断不落盘

---

## 环境变量

优先级：`IMAGE_API_*` > `MICU_*`（向后兼容）。config.json 优先级高于环境变量。

| 变量 | 旧名（兼容） | 默认值 | 说明 |
|---|---|---|---|
| `IMAGE_API_KEY` | `MICU_API_KEY` | 空 | API token |
| `IMAGE_API_BASEURL` | `MICU_BASEURL` | `https://www.micuapi.ai` | API base URL |
| `IMAGE_API_MODEL` | `MICU_MODEL` | `gpt-image-2` | 默认模型 |
| `IMAGE_API_SAVE_DIR` | `MICU_SAVE_DIR` | `~/Pictures/micu-out` | 默认输出目录 |
| `IMAGE_API_SAVE_DIR_ROOT` | `MICU_SAVE_DIR_ROOT` | 同输出目录 | 输出安全根目录 |
| `IMAGE_API_USE_PROXY` | `MICU_USE_SHELL_PROXY` | `0` | 设为 `1` 才读取 shell 代理 |
| `IMAGE_API_CONFIG` | `MICU_CONFIG` | `<repo>/config.json` | 配置文件路径 |
| — | `MICU_GROK_API_KEY` | 空 | Grok 图像 token |
| — | `XAI_MODEL` | `grok-imagine-image-lite` | Grok 默认模型 |
| — | `MICU_GROK_SIZE_MODE` | `contain` | Grok 尺寸归一化策略 |

---

## 手动配置

Claude Code (`~/.claude.json`):

```json
{
  "mcpServers": {
    "image-generation-tool": {
      "command": "/path/to/python",
      "args": ["/absolute/path/to/image-generation-tool/server.py"],
      "env": {
        "MICU_API_KEY": "sk-..."
      }
    }
  }
}
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.image-generation-tool]
command = "/path/to/python"
args = ["/absolute/path/to/image-generation-tool/server.py"]

[mcp_servers.image-generation-tool.env]
MICU_API_KEY = "sk-..."
```

推荐使用 `config.json` 管理配置，客户端 env 只需最小配置即可。

---

## 故障排查

| 症状 | 排查 |
|---|---|
| Claude Code 里看不到工具 | 重启客户端；检查 `~/.claude.json` 里 `mcpServers.image-generation-tool` |
| `API_KEY 未配置` | 检查 config.json 或重跑 `install.py` |
| 4K 图返回 ~1254×1254 | 命中 1.57 MP 福利档；要真 4K 必须 ≥ 4 MP |
| `image_edit` 4K 报 "已禁用" | 设计如此（CF 524 上限）；改 2K 或两步法 |
| ≥2K 并发出现 CF 524 | 已通过跨进程锁自动串行；若仍命中，origin 挂了，等 1-2 分钟 |
| Windows pip install 慢 | 国内换源：`python install.py --mirror tsinghua` |

---

## 致谢

本项目基于 [micu-image-mcp](https://github.com/Subaru486desuwa/micu-image-mcp) 二次开发。

---

## 许可

如需引用 / 修改请先联系。
