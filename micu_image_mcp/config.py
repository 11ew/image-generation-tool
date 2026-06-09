"""env 配置 + config.json 加载 + 模型/size/limit/retry 等所有顶层常量。

server.py 顶部 from .config import * 让原代码引用方式不变。
支持通用环境变量名（IMAGE_API_*）和旧版变量名（MICU_*），通用优先。
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path


# 跨进程文件锁后端检测（POSIX fcntl / Windows msvcrt）
_LOCK_BACKEND: str  # "posix" | "windows" | "none"
try:
    import fcntl  # type: ignore[import-untyped]  # noqa: F401
    _LOCK_BACKEND = "posix"
except ImportError:
    try:
        import msvcrt  # type: ignore[import-untyped]  # noqa: F401
        _LOCK_BACKEND = "windows"
    except ImportError:
        _LOCK_BACKEND = "none"
_FILE_LOCK_AVAILABLE = _LOCK_BACKEND != "none"

# ---------- 配置文件 ----------
# 优先级：tool 参数 > 配置文件 > 环境变量 > 默认值

_CONFIG_PATH = Path(
    os.environ.get("IMAGE_API_CONFIG") or os.environ.get("MICU_CONFIG", str(Path(__file__).resolve().parent.parent / "config.json"))
).expanduser()

_PROVIDERS: dict[str, dict[str, str]] = {}
_DEFAULT_PROVIDER: str = ""
_CONFIG_SAVE_DIR: str = ""


def _tolerant_json_repair(text: str) -> str:
    """容错预处理：修复字符串字面量内的非法反斜杠转义。"""
    valid_escape_chars = set('"\\/bfnrtu')
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        c = text[i]
        if not in_string:
            out.append(c)
            if c == '"':
                in_string = True
            i += 1
            continue
        if c == '\\':
            if i + 1 < n and text[i + 1] in valid_escape_chars:
                out.append(c)
                out.append(text[i + 1])
                i += 2
            else:
                out.append('\\\\')
                i += 1
        elif c == '"':
            out.append(c)
            in_string = False
            i += 1
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def _load_config() -> None:
    """从配置文件加载 providers 和 save_dir。启动时调用一次。"""
    global _PROVIDERS, _DEFAULT_PROVIDER, _CONFIG_SAVE_DIR
    if not _CONFIG_PATH.is_file():
        return
    try:
        raw = _CONFIG_PATH.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError:
        try:
            cfg = json.loads(_tolerant_json_repair(raw))
        except json.JSONDecodeError:
            return
    if not isinstance(cfg, dict):
        return
    _DEFAULT_PROVIDER = cfg.get("default_provider", "") or ""
    save_dir = cfg.get("save_dir", "")
    if isinstance(save_dir, str):
        _CONFIG_SAVE_DIR = save_dir.strip()
    providers = cfg.get("providers", {})
    if isinstance(providers, dict):
        _PROVIDERS = {k: v for k, v in providers.items() if isinstance(v, dict)}


_load_config()


def _resolve_provider(provider: str | None) -> tuple[str | None, str | None, str | None]:
    """根据 provider 名称查配置文件，返回 (base_url, api_key, model)。未找到返回三个 None。"""
    name = (provider or "").strip()
    if not name:
        name = _DEFAULT_PROVIDER
    if not name or name not in _PROVIDERS:
        return None, None, None
    p = _PROVIDERS[name]
    return p.get("base_url"), p.get("api_key"), p.get("model")


# ---------- 配置（env 可覆盖）----------
# 支持通用环境变量名（IMAGE_API_*）和旧版变量名（MICU_*），通用优先
DEFAULT_BASEURL = os.environ.get("IMAGE_API_BASEURL") or os.environ.get("MICU_BASEURL", "https://www.micuapi.ai")
API_KEY = os.environ.get("IMAGE_API_KEY") or os.environ.get("MICU_API_KEY", "")
DEFAULT_MODEL = os.environ.get("IMAGE_API_MODEL") or os.environ.get("MICU_MODEL", "gpt-image-2")
GROK_BASEURL = os.environ.get("MICU_GROK_BASEURL", DEFAULT_BASEURL)
GROK_API_KEY = os.environ.get(
    "MICU_GROK_API_KEY",
    os.environ.get("XAI_API_KEY", os.environ.get("GROK_API_KEY", "")),
)
XAI_MODEL = os.environ.get("XAI_MODEL", os.environ.get("GROK_MODEL", "grok-imagine-image-lite"))
GROK_SIZE_MODE = os.environ.get("MICU_GROK_SIZE_MODE", "contain").strip().lower()
# 默认 trust_env=False（不走 shell 代理）。设 IMAGE_API_USE_PROXY=1 或 MICU_USE_SHELL_PROXY=1 启用。
_TRUST_ENV = (
    os.environ.get("IMAGE_API_USE_PROXY", "").strip() in ("1", "true", "yes")
    or os.environ.get("MICU_USE_SHELL_PROXY", "").strip() in ("1", "true", "yes")
)

_INPUT_ROOT_ENV = os.environ.get("IMAGE_API_INPUT_ROOT") or os.environ.get("MICU_INPUT_ROOT")
_INPUT_ROOT = Path(_INPUT_ROOT_ENV).expanduser().resolve() if _INPUT_ROOT_ENV else None

# save_dir 的安全根目录：tool 调用方无论传什么 save_dir，都不能写到此根之外。
# 优先级：config.json save_dir > IMAGE_API_SAVE_DIR_ROOT > MICU_SAVE_DIR_ROOT > MICU_SAVE_DIR > 默认
_SAVE_DIR_SOURCE: str  # "config" | "env_root" | "env_dir" | "default"


def _resolve_initial_save_dir() -> tuple[Path, str]:
    """解析启动期 save_dir，返回 (绝对路径, 来源标签)。"""
    if _CONFIG_SAVE_DIR:
        return Path(_CONFIG_SAVE_DIR).expanduser().resolve(), "config"
    env_root = os.environ.get("IMAGE_API_SAVE_DIR_ROOT") or os.environ.get("MICU_SAVE_DIR_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve(), "env_root"
    env_dir = os.environ.get("IMAGE_API_SAVE_DIR") or os.environ.get("MICU_SAVE_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve(), "env_dir"
    return (Path.home() / "Pictures" / "micu-out").resolve(), "default"


_SAVE_ROOT, _SAVE_DIR_SOURCE = _resolve_initial_save_dir()
DEFAULT_SAVE_DIR = _SAVE_ROOT

PRO_MODEL = "gpt-image-2-pro"
NONPRO_MODEL = "gpt-image-2"
GROK_MODEL_ALIASES = {
    "grok-imagine-image",
    "grok-imagine-image-lite",
    "grok-imagine-image-quality",
    "grok-imagine-image-quality-20260403",
    "grok-imagine-image-quality-latest",
    "grok-imagine-image-pro",
    "grok-imagine-image-edit",
}
GROK_AVAILABLE_MODELS = [
    "grok-imagine-image-lite",
    "grok-imagine-image",
    "grok-imagine-image-pro",
    "grok-imagine-image-edit",
]
GROK_ASPECT_RATIO_CHOICES = {
    "1:1": 1.0,
    "16:9": 16 / 9,
    "9:16": 9 / 16,
    "4:3": 4 / 3,
    "3:4": 3 / 4,
    "3:2": 3 / 2,
    "2:3": 2 / 3,
    "2:1": 2 / 1,
    "1:2": 1 / 2,
    "19.5:9": 19.5 / 9,
    "9:19.5": 9 / 19.5,
    "20:9": 20 / 9,
    "9:20": 9 / 20,
    "auto": 1.0,
}
GROK_SIZE_MODES = {"backend", "contain", "cover", "stretch"}

# 网页里实测出的阈值：max edge ≥1600 视为 2K/4K，必须走 pro，且图生图绕开 /v1/images/edits
HIGH_RES_EDGE = 1600
# 图生图代理后端实测：≥2K 全部 503/524，仅 1K 可用
EDITS_MAX_EDGE = 1536

VALID_SIZES_1K = {"1024x1024", "1280x720", "720x1280", "1024x1536", "1536x1024"}
# 注意：1920×1080 / 1080×1920 (2.07MP) 名义上 2K，但 ≤2.25MP 会被 origin 压到 ~1.57MP，
# 不列入"严格 1:1"推荐。想要真 2K 横屏请用 2048×1152。
VALID_SIZES_2K = {"2048x2048", "2048x1152", "1152x2048"}
VALID_SIZES_4K = {"3840x2160", "2160x3840"}

# 大小限制
MAX_N = 10
MIN_SIZE_EDGE = 256
MAX_SIZE_EDGE = 4096
SIZE_ALIGNMENT = 8  # 实测接受 8 倍数（1080/720 通过，1500 等非 8 倍 400）

MAX_INPUT_FILE_BYTES = 4 * 1024 * 1024     # 单张输入图 4MB
MAX_TOTAL_INPUT_BYTES = 8 * 1024 * 1024    # 多图总和 8MB（base64 后约 11MB，逼近代理上限）
MAX_RESPONSE_BYTES = 25 * 1024 * 1024      # 单张输出图最大 25MB（4K 实测最高 ~12MB）

# 安全 basename 字符集（保留点号给扩展名等）
_SAFE_BASENAME_RE = re.compile(r"^[A-Za-z0-9_\-.]+$")

# ---------- retry 策略常量（http_client.py 用，集中放这避免循环依赖）----------
RETRYABLE_STATUS = (0, 408, 409, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524, 525, 527)
FALLBACK_STATUS = (0, 500, 502, 503, 504, 520, 521, 522, 523, 524, 525, 527)
RETRY_AFTER_STATUSES = {408, 409, 425, 429, 500, 502, 503, 504}
BIG_SIZE_FAIL_FAST_STATUS = {524}
MAX_RETRY_AFTER_SECONDS = 120.0
NETWORK_RETRY_DELAY_SECONDS = 2.0
SMALL_RETRY_DELAYS_SECONDS = (4.0, 8.0)
BIG_RETRY_DELAY_SECONDS = 60.0
RETRY_JITTER_SECONDS = 2.0

__all__ = [
    "_LOCK_BACKEND", "_FILE_LOCK_AVAILABLE",
    "_CONFIG_PATH", "_PROVIDERS", "_DEFAULT_PROVIDER", "_CONFIG_SAVE_DIR",
    "_tolerant_json_repair", "_load_config", "_resolve_provider",
    "DEFAULT_BASEURL", "API_KEY", "DEFAULT_MODEL",
    "GROK_BASEURL", "GROK_API_KEY", "XAI_MODEL", "GROK_SIZE_MODE",
    "_TRUST_ENV", "_INPUT_ROOT", "_SAVE_ROOT", "_SAVE_DIR_SOURCE", "DEFAULT_SAVE_DIR",
    "PRO_MODEL", "NONPRO_MODEL",
    "GROK_MODEL_ALIASES", "GROK_AVAILABLE_MODELS",
    "GROK_ASPECT_RATIO_CHOICES", "GROK_SIZE_MODES",
    "HIGH_RES_EDGE", "EDITS_MAX_EDGE",
    "VALID_SIZES_1K", "VALID_SIZES_2K", "VALID_SIZES_4K",
    "MAX_N", "MIN_SIZE_EDGE", "MAX_SIZE_EDGE", "SIZE_ALIGNMENT",
    "MAX_INPUT_FILE_BYTES", "MAX_TOTAL_INPUT_BYTES", "MAX_RESPONSE_BYTES",
    "_SAFE_BASENAME_RE",
    "RETRYABLE_STATUS", "FALLBACK_STATUS", "RETRY_AFTER_STATUSES", "BIG_SIZE_FAIL_FAST_STATUS",
    "MAX_RETRY_AFTER_SECONDS", "NETWORK_RETRY_DELAY_SECONDS",
    "SMALL_RETRY_DELAYS_SECONDS", "BIG_RETRY_DELAY_SECONDS", "RETRY_JITTER_SECONDS",
]
