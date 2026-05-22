# 米醋画图 MCP

把 [米醋](https://www.micuapi.ai) 的图像接口包装成 MCP server，让 Claude Code / Codex / Cursor 等 MCP 客户端直接生图、改图、批处理、多图参考。

默认使用 `gpt-image-2` / `gpt-image-2-pro`。可选配置 `MICU_GROK_API_KEY` 后，也能走米醋 Grok 图像通道，当前实测模型包括：

- `grok-imagine-image-lite`
- `grok-imagine-image`
- `grok-imagine-image-pro`
- `grok-imagine-image-edit`

---

## 功能

| Tool | 说明 |
|---|---|
| `image_generate` | 文生图。米醋 image2 支持 1K / 2K / 4K；Grok 支持 1K / 2K 路由 |
| `image_edit` | 单图参考/编辑。image2 走 edits 或 `reference_image`；Grok 走 `reference_image` |
| `image_batch_edit` | 多张图逐张同指令处理 |
| `image_multi_reference` | 2-10 张参考图融合成 1 张新图；Grok 走 `image_urls` |
| `server_info` | 查看 base URL、模型、size 规则、重试策略、安全约束 |

第一次使用前，让 LLM 调一次 `server_info`，可以看到当前运行时配置和可用能力。

---

## Grok 与 GPT Image2 功能差异

| 能力 | `gpt-image-2` / `gpt-image-2-pro` | 米醋 Grok 图像模型 |
|---|---|---|
| 默认用途 | 主通道，覆盖文生图、图生图、批量编辑、多图参考 | 可选通道，适合快速文生图、单图参考、多图参考 |
| 可选模型 | `gpt-image-2`, `gpt-image-2-pro` | `grok-imagine-image-lite`, `grok-imagine-image`, `grok-imagine-image-pro`, `grok-imagine-image-edit` |
| `image_generate` 文生图 | 支持 1K / 2K / 4K；2K/4K 自动切 pro，强制 `n=1` | 支持 1K / 2K 路由；`n` 会传给后端，实际返回张数以响应为准 |
| `image_edit` 单图参考/编辑 | 1K 走 `/v1/images/edits`；2K 走 `reference_image`；4K 参考图入口拒绝 | 走 `/v1/images/generations` + `reference_image`；4K 会映射到 `resolution=2k` |
| 局部 mask | 仅 1K edits multipart 支持 alpha mask；2K 不支持 | 当前不支持 mask，传入会忽略并写入 `notes` |
| `image_multi_reference` 多图参考 | 2-10 张参考图；1K 稳定，2K 可能 fallback，4K 入口拒绝 | 2-10 张参考图走 `image_urls`；实测可用，按 `resolution` + `aspect_ratio` 映射 |
| `image_batch_edit` 批量逐张编辑 | 支持 1K；non-pro 5 并发，pro 串行 | 当前不支持 Grok 批量逐张编辑 |
| size 校验 | `WxH`，边长 256-4096，W/H 必须是 8 的倍数 | 只校验 `WxH` 正整数，不强制 8 倍数和 4096 边长 |
| 实际输出尺寸 | ≥4MP 通常严格 1:1；≤2.25MP 会被代理处理到约 1.57MP | 不保证等于请求 `WxH`，以 `saved.actual_size` 为准 |
| 重试/限流 | 2K/4K 使用跨进程锁，避免多个 MCP 同时打 pro 队列 | 不走高分辨率锁；可恢复错误仍自动重试并记录到 `notes` |
| 配置变量 | `MICU_API_KEY`, `MICU_MODEL`, `MICU_BASEURL` | `MICU_GROK_API_KEY`, `XAI_MODEL`；默认复用 `MICU_BASEURL` |

---

## 一键安装

```bash
git clone https://github.com/Subaru486desuwa/micu-image-mcp.git
cd micu-image-mcp
python install.py
```

脚本会：

1. 检查 Python >= 3.10
2. 安装依赖
3. 交互配置米醋 API key、输出目录
4. 可选配置米醋 Grok 生图 token
5. 写入 `~/.claude.json` 和 `~/.codex/config.toml`
6. 启动 server 做一次 initialize 握手

非交互安装：

```bash
MICU_API_KEY=sk-... \
MICU_GROK_API_KEY=sk-... \
MICU_SAVE_DIR=~/Pictures/micu-out \
python install.py --yes
```

常用选项：

```bash
python install.py --no-codex
python install.py --no-claude
python install.py --mirror tsinghua
python install.py --baseurl https://www.micuapi.ai
```

安装完成后重启 Claude Code / Codex，让 LLM 调 `server_info` 验证。

---

## Grok 路径

Grok 走米醋中转，base URL 默认仍是：

```text
https://www.micuapi.ai
```

只需要额外配置：

```bash
MICU_GROK_API_KEY=sk-...
XAI_MODEL=grok-imagine-image-lite
MICU_GROK_SIZE_MODE=contain
```

Grok 的 `size` 不套用 image2 的 8 倍数和 4096 边长约束。本地只检查 `WxH` 格式，然后映射为：

- `resolution`: `1k` 或 `2k`
- `aspect_ratio`: 最接近的比例，如 `1:1`、`16:9`、`9:16`

注意：Grok 后端返回像素不保证严格等于请求的 `WxH`。MCP 默认会在保存前用 Pillow 把 Grok 输出归一化到请求尺寸，`MICU_GROK_SIZE_MODE` 可选：

| 值 | 行为 |
|---|---|
| `contain` | 默认。等比缩放，补边到请求尺寸，不裁主体 |
| `cover` | 等比缩放并居中裁切，铺满请求尺寸 |
| `stretch` | 直接拉伸到请求尺寸，可能变形 |
| `backend` | 不做本地后处理，保留 Grok 后端原始像素 |

建议仍优先用常见比例和不太小的边长，例如 `1024x1024`、`1536x1024`、`1024x1536`、`1501x1001`。过小或很奇异的比例可能被米醋 Grok 后端返回 500，MCP 会自动重试并在 `notes` 里记录。

---

## Size 规则

image2 路径：

- W/H 必须是 8 的倍数
- W/H 必须在 256 到 4096 范围内
- 1K 福利档可能被代理处理到约 1.57MP
- 2K/4K 自动切 `gpt-image-2-pro`
- 2K/4K 强制 `n=1` 并加跨进程锁，避免多个 MCP 同时打爆 pro 队列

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

原因：CF 这条路径的 read timeout 是 120s 硬上限，origin 处理 4K + 参考图（编码/解码 + 调 OpenAI image edit + 16 MB base64 文本回传）稳定 > 120s，撞 524 物理上限。MCP 内部 60s 重试无解。

**4K 文生图（`image_generate`）不受影响**，因为没有参考图编码开销，单张 50-80s 能过。

要 4K 图生图，两步法：

```
1) image_edit(size="2048x2048", image_path=...)        # 真 2K 写实/风格转换
2) image_generate(size="3840x2160", prompt="<描述同场景>")  # 真 4K 文生
```

人物 ID 不保证一致，但场景/构图可控。

---

## ≥2K 并发自动串行（重要）

`gpt-image-2-pro` 在底层是**串行队列**，单张 4K 渲染 ~50-80s。客户端如果并发 N 张 ≥2K 请求，队列会堆成 N×60s，超过 Cloudflare 120s read timeout → CF 524 雪球。

多窗口开发是常态：每开一个 Claude Code / Codex 会话就 spawn 一个独立 MCP 子进程，仅靠 in-process 锁不够（用户实测 5 进程并发就稳撞 524）。所以本 server 用**双层锁**：

| 层 | 类型 | 作用范围 | 实现 |
|---|---|---|---|
| 1 | `asyncio.Semaphore(1)` | 同 MCP 进程内 | 零系统调用本地排队 |
| 2 | 跨进程文件锁 | 整机（同 user）所有 MCP 进程 | `~/.cache/image-generation-tool/bigsize.lock`<br/>POSIX：`fcntl.flock(LOCK_EX)`<br/>Windows：`msvcrt.locking(LK_LOCK)` 循环 |

```
窗口 A ─→ MCP 进程 A ─┐
窗口 B ─→ MCP 进程 B ─┼─→ flock(~/.cache/...) ─→ origin pro 队列（串行）
窗口 C ─→ MCP 进程 C ─┘
```

进程崩溃 → 内核自动关 fd → 锁立即释放，不会留死锁。

Windows 自动用 `msvcrt.locking` 实现等价跨进程互斥，无新依赖。

1K 请求不走锁，可任意并发（`image_generate` N>1 自动 5 并发，`image_batch_edit` 同理）。

---

## 安全约束（默认开启）

`server.py` 自带轻量沙箱，防 key 外泄 / 任意文件外传 / burn quota：

- **输出目录强制在安全根目录之下**（默认 `~/Pictures/micu-out`），传 root 之外路径直接拒
- **`basename` 仅允许 `[A-Za-z0-9_-.]`**，禁含 `/` 和 `..`（防路径穿越）
- **输入图按 magic bytes 校验**为 PNG/JPEG/WebP/GIF，单图 ≤ 4 MB，`image_multi_reference` 总和 ≤ 8 MB
- **`image_generate` 的 n ∈ [1, 10]**，超出立即拒（防 burn quota）
- **响应 ≤ 25 MB**，超过中断不落盘

---

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MICU_API_KEY` | 空 | 米醋 image2 token |
| `MICU_BASEURL` | `https://www.micuapi.ai` | 米醋 base URL |
| `MICU_MODEL` | `gpt-image-2` | image2 默认模型 |
| `MICU_GROK_API_KEY` | 空 | 米醋 Grok 图像 token |
| `XAI_MODEL` | `grok-imagine-image-lite` | Grok 默认模型 |
| `MICU_GROK_SIZE_MODE` | `contain` | Grok 保存前尺寸归一化策略：`contain` / `cover` / `stretch` / `backend` |
| `MICU_SAVE_DIR` | `~/Pictures/micu-out` | 默认输出目录 |
| `MICU_SAVE_DIR_ROOT` | 同输出目录 | 输出安全根目录 |
| `MICU_USE_SHELL_PROXY` | `0` | 设为 `1` 才读取 shell 代理 |

兼容旧 Grok 变量 `XAI_API_KEY` / `GROK_API_KEY`，但推荐新配置统一使用 `MICU_GROK_API_KEY`。

---

## 手动配置

Claude Code (`~/.claude.json`):

```json
{
  "mcpServers": {
    "image-generation-tool": {
      "command": "/path/to/python",
      "args": ["/absolute/path/to/image-generation-tool-mcp/server.py"],
      "env": {
        "MICU_API_KEY": "sk-...",
        "MICU_GROK_API_KEY": "sk-...",
        "MICU_SAVE_DIR": "/Users/you/Pictures/micu-out",
        "MICU_SAVE_DIR_ROOT": "/Users/you/Pictures/micu-out",
        "XAI_MODEL": "grok-imagine-image-lite"
      }
    }
  }
}
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.image-generation-tool]
command = "/path/to/python"
args = ["/absolute/path/to/image-generation-tool-mcp/server.py"]

[mcp_servers.image-generation-tool.env]
MICU_API_KEY = "sk-..."
MICU_GROK_API_KEY = "sk-..."
MICU_SAVE_DIR = "/Users/you/Pictures/micu-out"
MICU_SAVE_DIR_ROOT = "/Users/you/Pictures/micu-out"
XAI_MODEL = "grok-imagine-image-lite"
```

要换 key / 输出目录，重跑 `python install.py` 即可（自动覆盖旧 image-generation-tool 节，先备份）。

---

## 故障排查

| 症状 | 排查 |
|---|---|
| Claude Code 里看不到工具 | 重启客户端；检查 `~/.claude.json` 里 `mcpServers.image-generation-tool` 是否写入 |
| `API_KEY 未配置` | 重跑 `install.py`，或手动改配置文件里 `env.MICU_API_KEY` |
| 4K 图返回 ~1254×1254 / 1672×940 | 命中 1.57 MP 福利档；要真 4K 必须 ≥ 4 MP（`2048²` / `3840×2160`） |
| `image_edit` 4K 直接报 "已禁用" | 设计如此（CF 524 物理上限）；改 2K 或两步法（见上） |
| `image_multi_reference` 4K 直接报 "已禁用" | 同上 |
| ≥2K 多图并发出现 CF 524 | 已通过跨进程锁自动串行，不应再出现；若仍命中，origin 真的挂了，等 1-2 分钟 |
| Windows pip install 慢/失败 | 国内换源：`python install.py --mirror tsinghua` |
| 图生不出来还卡很久 | origin 排队；server 自动 60s 重试一次（≥2K）/ 4s+8s 重试两次（1K） |

---

## 许可

如需引用 / 修改请先联系。
