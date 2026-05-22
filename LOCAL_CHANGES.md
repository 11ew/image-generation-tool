# 本地改动意图文档

> 基于 commit `a6730aa` (fix: improve image retry handling) 的未提交修改。
> 用途：拉取上游最新代码后，按此文档在新结构上重新应用改动。

---

## 总体改造目标

1. **去米醋绑定**：项目从"米醋画图 MCP"扩展为通用的"OpenAI 兼容图像生成 MCP"
2. **多 provider 支持**：通过 config.json 配置多个中转服务商，运行时按名称切换
3. **环境变量重命名**：统一到 `IMAGE_API_*` 前缀，保留 `MICU_*` 作为 fallback
4. **MCP 服务名改名**：`micu-image` → `image-generation-tool`
5. **base_url 解锁**：从"启动期锁定"改为"运行时可通过 tool 参数覆盖"
6. **config.json 驱动**：新增配置文件加载机制，支持多 provider + save_dir

---

## 文件级改动详情

### 1. server.py（核心，改动最大）

#### 1.1 模块 docstring 改写
```
旧: """米醋 gpt-image-2 MCP server. 把 米醋画图 网页里跑通的代理路由策略移植到 MCP..."""
新: """gpt-image-2 MCP server — 支持任意 OpenAI 兼容中转 API。支持米醋、OpenAI 官方、以及任何兼容..."""
```
**意图**：去米醋绑定，项目定位为通用工具。

#### 1.2 新增 config.json 加载机制（第 38-136 行区域）
新增内容：
- `_CONFIG_PATH`：配置文件路径，默认 `server.py 同目录/config.json`，可通过 `MICU_CONFIG` 环境变量覆盖
- `_tolerant_json_repair()`：容错处理 Windows 单反斜杠路径
- `_load_config()`：启动时加载 providers 和 save_dir
- `_resolve_provider()`：按名称查 provider 配置，返回 (base_url, api_key, model)

**意图**：让用户通过编辑 config.json 管理多个中转服务商，无需改环境变量。

#### 1.3 环境变量优先级改造
```python
# 旧
DEFAULT_BASEURL = os.environ.get("MICU_BASEURL", "https://www.micuapi.ai")
API_KEY = os.environ.get("MICU_API_KEY", "")
DEFAULT_MODEL = os.environ.get("MICU_MODEL", "gpt-image-2")
_TRUST_ENV = os.environ.get("MICU_USE_SHELL_PROXY", "").strip() in ("1", "true", "yes")

# 新（IMAGE_API_* 优先，MICU_* 兜底）
DEFAULT_BASEURL = os.environ.get("IMAGE_API_BASEURL") or os.environ.get("MICU_BASEURL", "https://www.micuapi.ai")
API_KEY = os.environ.get("IMAGE_API_KEY") or os.environ.get("MICU_API_KEY", "")
DEFAULT_MODEL = os.environ.get("IMAGE_API_MODEL") or os.environ.get("MICU_MODEL", "gpt-image-2")
_TRUST_ENV = (
    os.environ.get("IMAGE_API_USE_PROXY", "").strip() in ("1", "true", "yes")
    or os.environ.get("MICU_USE_SHELL_PROXY", "").strip() in ("1", "true", "yes")
)
```
**意图**：向后兼容旧配置，同时提供通用变量名。

#### 1.4 save_dir 解析重构
```python
# 旧：直接从 MICU_SAVE_DIR_ROOT / MICU_SAVE_DIR 读
_SAVE_ROOT = Path(os.environ.get("MICU_SAVE_DIR_ROOT", str(Path.home() / "Pictures" / "micu-out")))
DEFAULT_SAVE_DIR = Path(os.environ.get("MICU_SAVE_DIR", str(_SAVE_ROOT)))

# 新：多来源优先级 + 来源标签
def _resolve_initial_save_dir() -> tuple[Path, str]:
    # 优先级：config.json save_dir > MICU_SAVE_DIR_ROOT > MICU_SAVE_DIR > 默认
    ...
_SAVE_ROOT, _SAVE_DIR_SOURCE = _resolve_initial_save_dir()
DEFAULT_SAVE_DIR = _SAVE_ROOT  # 同源，避免静默重定向
```
**意图**：config.json 的 save_dir 优先级最高；`_SAVE_DIR_SOURCE` 标签让 server_info 能告诉用户当前 save_dir 来自哪里。

#### 1.5 `_get_key()` + `_get_baseurl()` → `_resolve_connection()`
```python
# 旧：两个独立函数
def _get_key(override): ...
def _get_baseurl(): ...  # 锁定在启动期 env

# 新：统一连接解析
def _resolve_connection(provider, api_key, base_url, model) -> (key, baseurl, model_override):
    # 优先级：显式参数 > provider 配置 > 环境变量
```
**意图**：
- 支持 provider 切换（按名称查 config.json）
- base_url 从"锁定"改为"运行时可覆盖"（用户可能有多个中转）
- model 也可从 provider 配置继承

#### 1.6 所有 tool 函数签名新增 `base_url` + `provider` 参数
涉及：`image_generate`, `image_edit`, `image_batch_edit`, `image_multi_reference`

每个 tool 内部调用从：
```python
key = _get_key(api_key)
baseurl = _get_baseurl()
```
改为：
```python
key, baseurl, model_from_provider = _resolve_connection(provider, api_key, base_url, model)
if model_from_provider and not model:
    model = model_from_provider
```
**意图**：LLM 可以在调用时指定 `provider="DGB"` 或 `base_url="https://..."` 切换服务商。

#### 1.7 MCP 服务名改名
```python
# 旧
mcp = FastMCP("micu-image")
# 新
mcp = FastMCP("image-generation-tool")
```

#### 1.8 跨进程锁文件路径改名
```python
# 旧
_BIG_SIZE_FILE_LOCK_PATH = Path.home() / ".cache" / "micu-image" / "bigsize.lock"
# 新
_BIG_SIZE_FILE_LOCK_PATH = Path.home() / ".cache" / "image-generation-tool" / "bigsize.lock"
```

#### 1.9 server_info() 输出增强
新增字段：
- `save_dir_source`：当前 save_dir 来自哪里（config/env_root/env_dir/default）
- `save_dir_priority`：优先级说明
- `config_file`：配置文件路径
- `providers`：可用 provider 列表 + 用法说明
- `base_url_override`：替代旧的 `base_url_locked`

#### 1.10 docstring 文案更新
所有 tool 的 docstring 中：
- `"覆盖 MICU_API_KEY"` → `"覆盖 IMAGE_API_KEY / MICU_API_KEY 环境变量。一般留空。"`
- `"base_url 已锁在启动期 env，运行期不接受"` → `"覆盖默认 API 地址，可切换到任意 OpenAI 兼容中转。"`
- `"米醋代理 + gpt-image-2 系列"` → `"支持任意 OpenAI 兼容中转 API"`

---

### 2. install.py

#### 改动范围
仅改了 MCP 服务注册名：`micu-image` → `image-generation-tool`

涉及位置：
- `write_claude()`：`servers["image-generation-tool"] = {...}`
- `write_codex()`：`[mcp_servers.image-generation-tool]`

**意图**：和 server.py 的 `FastMCP("image-generation-tool")` 保持一致。

> **注意**：install.py 的大改造（单 provider 极简模式、交互问 4 项配置写 config.json）尚未实施，属于后续计划。

---

### 3. pyproject.toml

```diff
-name = "micu-image-mcp"
+name = "image-generation-tool"
-description = "MCP server for 米醋 (micuapi.ai) gpt-image-2 / gpt-image-2-pro"
+description = "MCP server for OpenAI-compatible image generation APIs (gpt-image-2 / gpt-image-2-pro)"
-micu-image-mcp = "server:main"
+image-generation-tool = "server:main"
```
**意图**：包名、描述、入口脚本全部去米醋绑定。

---

### 4. README.md

仅 4 处小改（大改造尚未实施）：
1. 跨进程锁路径：`~/.cache/micu-image/` → `~/.cache/image-generation-tool/`
2. 故障排查表：`mcpServers.micu-image` → `mcpServers.image-generation-tool`
3. 卸载说明：`旧 micu-image 节` → `旧 image-generation-tool 节`
4. 手动配置示例：`"micu-image"` → `"image-generation-tool"`

---

### 5. 新增文件

#### config.json（用户实际配置，含真实 key，不应提交）
```json
{
  "default_provider": "DGB",
  "save_dir": "E:\\注册机",
  "providers": {
    "micu": { "base_url": "https://www.micuapi.ai", "api_key": "sk-...", "model": "gpt-image-2" },
    "DGB": { "base_url": "https://freeapi.dgbmc.top", "api_key": "sk-...", "model": "gpt-image-2" }
  }
}
```
**意图**：多 provider 配置，server.py 启动时加载。

#### config.example.json（示例配置，可提交）
```json
{
  "default_provider": "DGB",
  "save_dir": "~/Pictures/micu-out",
  "providers": {
    "micu": { "base_url": "https://www.micuapi.ai", "api_key": "sk-your-micu-key", "model": "gpt-image-2" },
    "DGB": { "base_url": "https://freeapi.dgbmc.top", "api_key": "sk-your-dgb-key", "model": "gpt-image-2" },
    "closeai": { "base_url": "https://api.closeai-proxy.xyz", "api_key": "sk-your-closeai-key", "model": "gpt-image-2" },
    "oneapi": { "base_url": "https://your-oneapi.example.com", "api_key": "sk-your-oneapi-key", "model": "gpt-image-2" }
  }
}
```

---

## 尚未实施但已规划的改动

以下是和 Claude 讨论确认但还没动手的计划：

1. **install.py 大改造**：
   - 交互式问 api_key / base_url / model / save_dir 四项
   - 写入仓库根目录 config.json（单 provider 极简模式）
   - 完成后提示"后续改 config.json 即可"
   
2. **环境变量完整统一**：
   - `MICU_CONFIG` → `IMAGE_API_CONFIG`（优先）+ `MICU_CONFIG`（兜底）
   - `MICU_SAVE_DIR_ROOT` → `IMAGE_API_SAVE_DIR_ROOT`（优先）+ 旧名兜底
   - `MICU_SAVE_DIR` → `IMAGE_API_SAVE_DIR`（优先）+ 旧名兜底

3. **README.md 全面重写**：
   - 项目名/描述去米醋绑定
   - clone 链接换成 `https://github.com/11ew/image-generation-tool`
   - 新增致谢原作者 `https://github.com/Subaru486desuwa/micu-image-mcp`
   - 环境变量表改为 IMAGE_API_* 为主

4. **.env.example 更新**：变量名改成 IMAGE_API_*

5. **.gitignore 加 config.json**：避免真实 key 泄露

6. **server.py 残留文案**：
   - `"米醋实测约束"` → `"代理实测约束"` 或 `"实测约束"`
   - `"米醋 origin"` → `"origin"` 或 `"代理后端"`
   - `save_dir_priority` 字符串里的 `MICU_*` → 加上 `IMAGE_API_*`
   - `safety_constraints.save_dir_root` 里的 `MICU_SAVE_DIR_ROOT` → 通用表述

---

## 在上游新结构（micu_image_mcp/ 子包）上重新应用的指导

上游 commit `742dab2` 把 server.py 拆成了 8 个子模块：

| 子模块 | 对应本地改动 |
|--------|-------------|
| `micu_image_mcp/config.py` | 环境变量优先级改造 + _resolve_initial_save_dir() |
| `micu_image_mcp/routing.py` | model 路由（可能涉及 provider 逻辑） |
| `micu_image_mcp/io_safety.py` | save_dir 校验 + 错误文案 |
| `micu_image_mcp/locks.py` | 锁文件路径改名 |
| `micu_image_mcp/http_client.py` | _TRUST_ENV + httpx 客户端 |
| `server.py`（瘦身后） | tool 函数签名 + _resolve_connection() + server_info() |

**重新应用步骤**：
1. 先 `git pull origin main` 拿到新结构
2. 把 `micu_image_mcp/` 目录重命名为 `image_gen_mcp/`（或你喜欢的名字）
3. 在 `config.py` 里应用环境变量优先级改造
4. 在 `locks.py` 里改锁文件路径
5. 在瘦身后的 `server.py` 里加 `_resolve_connection()` + tool 签名改造
6. 全局替换 MCP 服务名和文案

---

## 部署信息

- 二开仓库：`https://github.com/11ew/image-generation-tool`
- 原项目致谢：`https://github.com/Subaru486desuwa/micu-image-mcp`


