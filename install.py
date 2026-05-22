#!/usr/bin/env python3
"""image-generation-tool MCP 一键安装脚本。

跨平台（macOS / Linux / Windows）：
- 自动 pip install 依赖（实时输出 / 可选国内镜像）
- 交互问 API key / base_url / model / 输出目录（脱敏二次确认）
- 写入仓库根目录 config.json（单 provider 极简模式）
- 自动写入 Claude Code / Codex CLI 客户端配置（已存在则备份再合并）
- 自检 server 能不能起来 + 给出脱敏摘要
- 检测 Claude Code / Codex 进程并提示先关再启
- 可选顺带配置 Grok 图像通道 token

用法：
    python install.py
    python install.py --mirror tsinghua            # 用清华镜像装 pip 包
    python install.py --no-codex                   # 不写 Codex 配置
    python install.py --no-claude                  # 不写 Claude 配置
    python install.py --yes                        # 非交互, 全用环境变量
        IMAGE_API_KEY=... IMAGE_API_BASEURL=... python install.py --yes
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PY_MIN = (3, 10)

PIP_MIRRORS = {
    "tsinghua": "https://pypi.tuna.tsinghua.edu.cn/simple",
    "aliyun": "https://mirrors.aliyun.com/pypi/simple/",
    "tencent": "https://mirrors.cloud.tencent.com/pypi/simple",
    "ustc": "https://pypi.mirrors.ustc.edu.cn/simple/",
    "default": None,
}

DEFAULT_BASEURL = "https://www.micuapi.ai"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_GROK_MODEL = "grok-imagine-image-lite"
DEFAULT_GROK_SIZE_MODE = "contain"
GROK_SIZE_MODES = {"backend", "contain", "cover", "stretch"}


# ---------- 日志输出 ----------

def _print(tag: str, msg: str) -> None:
    print(f"[{tag}] {msg}")


def info(msg: str) -> None:
    _print("..", msg)


def ok(msg: str) -> None:
    _print("OK", msg)


def warn(msg: str) -> None:
    _print("!!", msg)


def err(msg: str) -> None:
    _print("ERR", msg)
    sys.exit(1)


def step(msg: str) -> None:
    print(f"\n>>> {msg}")


def mask_key(key: str) -> str:
    if len(key) <= 8:
        return "***"
    return f"{key[:5]}...{key[-4:]}"


# ---------- 环境检查 ----------

def check_python() -> None:
    if sys.version_info < PY_MIN:
        cur = ".".join(str(v) for v in sys.version_info[:3])
        print(f"[ERR] 需要 Python >= {PY_MIN[0]}.{PY_MIN[1]}, 当前 {cur}")
        print("      下载: https://www.python.org/downloads/")
        sys.exit(1)
    ok(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")


def check_pip() -> None:
    p = subprocess.run([sys.executable, "-m", "pip", "--version"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        err("pip 不可用. 请先装 pip: https://pip.pypa.io/en/stable/installation/")
    ok(f"pip 可用: {p.stdout.strip()}")


def check_running_clients() -> None:
    """提示 Claude Code / Codex 在跑就先关掉."""
    if sys.platform == "win32":
        return
    matched: list[str] = []
    for pat in ("Claude", "codex"):
        try:
            p = subprocess.run(["pgrep", "-l", "-i", pat],
                               capture_output=True, text=True, timeout=3)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return
        for line in p.stdout.strip().splitlines():
            parts = line.split(maxsplit=1)
            if len(parts) != 2:
                continue
            comm = parts[1].lower()
            if any(skip in comm for skip in ("node", "npm", "npx", "python", "install.py")):
                continue
            matched.append(line)
    if matched:
        pids = [line.split()[0] for line in matched]
        warn(f"检测到 Claude Code / Codex 相关进程 ({len(pids)} 个, PID: {', '.join(pids[:8])})")
        warn("装完后请重启客户端使新配置生效.")


# ---------- 依赖安装 ----------

def install_deps(repo_root: Path, mirror_url: str | None) -> None:
    step("安装依赖")
    extra = ["-i", mirror_url] if mirror_url else []
    if mirror_url:
        info(f"使用镜像: {mirror_url}")
    cmd = [sys.executable, "-m", "pip", "install", *extra, "-e", str(repo_root)]
    info(" ".join(cmd))
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        warn("editable install 失败, 改装顶层依赖")
        cmd2 = [sys.executable, "-m", "pip", "install", *extra,
                "mcp[cli]>=1.0.0", "httpx>=0.27.0", "Pillow>=10.0.0"]
        info(" ".join(cmd2))
        rc2 = subprocess.run(cmd2).returncode
        if rc2 != 0:
            err("pip install 失败. 国内用户可加 --mirror tsinghua 重试")
    ok("依赖就绪")


# ---------- 交互工具 ----------

def ask(prompt: str, default: str | None = None, secret: bool = False) -> str:
    suffix = f" [{default}]" if default else ""
    if secret:
        from getpass import getpass
        v = getpass(f"{prompt}{suffix}: ").strip()
    else:
        v = input(f"{prompt}{suffix}: ").strip()
    return v or (default or "")


def ask_yes_no(prompt: str, default: bool = True) -> bool:
    hint = "[Y/n]" if default else "[y/N]"
    while True:
        v = input(f"{prompt} {hint}: ").strip().lower()
        if not v:
            return default
        if v in ("y", "yes"):
            return True
        if v in ("n", "no"):
            return False


# ---------- PLACEHOLDER_COLLECT_CONFIG ----------


def _clean_grok_size_mode(value: str) -> str:
    mode = (value or DEFAULT_GROK_SIZE_MODE).strip().lower()
    if mode not in GROK_SIZE_MODES:
        warn(f"未知 size_mode={value!r}，已使用 {DEFAULT_GROK_SIZE_MODE}")
        return DEFAULT_GROK_SIZE_MODE
    return mode


def collect_grok_config(non_interactive: bool) -> dict:
    """收集 Grok 通道配置，返回 dict 片段（可能为空）。"""
    if non_interactive:
        grok_key = os.environ.get(
            "MICU_GROK_API_KEY",
            os.environ.get("XAI_API_KEY", os.environ.get("GROK_API_KEY", "")),
        ).strip()
        if not grok_key:
            return {}
        return {
            "grok_api_key": grok_key,
            "grok_model": os.environ.get("XAI_MODEL", DEFAULT_GROK_MODEL).strip() or DEFAULT_GROK_MODEL,
            "grok_size_mode": _clean_grok_size_mode(os.environ.get("MICU_GROK_SIZE_MODE", DEFAULT_GROK_SIZE_MODE)),
        }

    if not ask_yes_no("同时配置 Grok 生图通道?", default=False):
        return {}
    print("\n=== 配置 Grok 生图通道 ===")
    info("Grok token 在后台获取；base_url 与主通道共用")
    while True:
        grok_key = ask("Grok token (sk-...)", secret=True)
        if not grok_key:
            warn("Grok token 为空，已跳过")
            return {}
        preview = mask_key(grok_key)
        if not grok_key.startswith("sk-"):
            warn(f"Grok token 不以 sk- 开头，可能粘错: {preview}")
        else:
            info(f"输入的 Grok token: {preview}")
        if ask_yes_no("确认这个 Grok token?", default=True):
            break
    grok_model = ask("Grok model", default=DEFAULT_GROK_MODEL)
    grok_size_mode = ask("Grok size mode (contain/cover/stretch/backend)", default=DEFAULT_GROK_SIZE_MODE)
    return {
        "grok_api_key": grok_key,
        "grok_model": grok_model or DEFAULT_GROK_MODEL,
        "grok_size_mode": _clean_grok_size_mode(grok_size_mode),
    }


def collect_config(non_interactive: bool) -> dict:
    """收集所有配置，返回 config.json 结构体。"""
    home = Path.home()
    default_save = str(home / "Pictures" / "micu-out")

    if non_interactive:
        api_key = (os.environ.get("IMAGE_API_KEY") or os.environ.get("MICU_API_KEY", "")).strip()
        base_url = (os.environ.get("IMAGE_API_BASEURL") or os.environ.get("MICU_BASEURL", DEFAULT_BASEURL)).strip()
        model = (os.environ.get("IMAGE_API_MODEL") or os.environ.get("MICU_MODEL", DEFAULT_MODEL)).strip()
        save_dir = (os.environ.get("IMAGE_API_SAVE_DIR") or os.environ.get("MICU_SAVE_DIR", default_save)).strip()
        if not api_key:
            err("--yes 模式需要环境变量 IMAGE_API_KEY=sk-... (或 MICU_API_KEY)")
    else:
        print("\n=== 配置图像生成 API ===")
        info("支持任意 OpenAI 兼容中转 API（DGB、CloseAI 等）")
        while True:
            api_key = ask("API key (sk-...)", secret=True)
            if not api_key:
                warn("API key 不能为空")
                continue
            preview = mask_key(api_key)
            if not api_key.startswith("sk-"):
                warn(f"API key 不以 sk- 开头, 可能粘错: {preview}")
            else:
                info(f"输入的 key: {preview}")
            if ask_yes_no("确认这个 key?", default=True):
                break
        base_url = ask("API base URL", default=DEFAULT_BASEURL)
        model = ask("默认模型", default=DEFAULT_MODEL)
        save_dir = ask("输出目录 (生成的图存这里)", default=default_save)

    save_path = Path(save_dir).expanduser().resolve()
    try:
        save_path.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        err(f"创建输出目录失败: {save_path}\n{e}")

    ok(f"输出目录: {save_path}")

    cfg: dict = {
        "default_provider": "default",
        "save_dir": str(save_path),
        "providers": {
            "default": {
                "base_url": base_url or DEFAULT_BASEURL,
                "api_key": api_key,
                "model": model or DEFAULT_MODEL,
            }
        },
    }

    grok = collect_grok_config(non_interactive)
    if grok:
        cfg["grok_api_key"] = grok["grok_api_key"]
        cfg["grok_model"] = grok["grok_model"]
        cfg["grok_size_mode"] = grok["grok_size_mode"]

    return cfg


# ---------- 写 config.json ----------

def _backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    bak = path.with_name(path.name + f".bak.{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(path, bak)
    info(f"备份: {path.name} -> {bak.name}")
    return bak


def write_config_json(repo_root: Path, cfg: dict) -> Path:
    step("写入 config.json")
    cfg_path = repo_root / "config.json"
    if cfg_path.exists():
        _backup(cfg_path)
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                existing_providers = existing.get("providers", {})
                if isinstance(existing_providers, dict):
                    for name, prov in cfg["providers"].items():
                        existing_providers[name] = prov
                    existing["providers"] = existing_providers
                existing["default_provider"] = cfg["default_provider"]
                existing["save_dir"] = cfg["save_dir"]
                if "grok_api_key" in cfg:
                    existing["grok_api_key"] = cfg["grok_api_key"]
                    existing["grok_model"] = cfg["grok_model"]
                    existing["grok_size_mode"] = cfg["grok_size_mode"]
                cfg = existing
        except (json.JSONDecodeError, KeyError):
            pass
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    ok(f"写入 {cfg_path}")
    return cfg_path


# ---------- PLACEHOLDER_CLIENT_CONFIG ----------


def write_claude(server_path: str, cfg: dict) -> Path:
    step("配置 Claude Code")
    claude_cfg = Path.home() / ".claude.json"
    data: dict = {}
    if claude_cfg.exists():
        _backup(claude_cfg)
        try:
            data = json.loads(claude_cfg.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            warn(f"现有 ~/.claude.json 不是合法 JSON: {e}")
            warn("备份已留, 你可以手动修复后重跑, 或加 --no-claude 跳过.")
            err("退出, 避免破坏现有配置")
        if not isinstance(data, dict):
            err("~/.claude.json 顶层不是 object, 备份已留, 请手动检查")
    servers = data.setdefault("mcpServers", {})
    if "image-generation-tool" in servers:
        info("已存在 image-generation-tool 配置, 覆盖")
    env_dict = _build_env_dict(cfg)
    servers["image-generation-tool"] = {
        "command": sys.executable,
        "args": [server_path],
        "env": env_dict,
    }
    claude_cfg.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    ok(f"写入 {claude_cfg}")
    return claude_cfg


def write_codex(server_path: str, cfg: dict) -> Path:
    step("配置 Codex CLI")
    cfg_dir = Path.home() / ".codex"
    codex_cfg = cfg_dir / "config.toml"
    cfg_dir.mkdir(parents=True, exist_ok=True)

    def tstr(s: str) -> str:
        return json.dumps(s, ensure_ascii=False)

    env_dict = _build_env_dict(cfg)
    env_lines = "\n".join(f"{k} = {tstr(v)}" for k, v in env_dict.items())
    block = (
        "\n[mcp_servers.image-generation-tool]\n"
        f"command = {tstr(sys.executable)}\n"
        f"args = [{tstr(server_path)}]\n"
        "\n[mcp_servers.image-generation-tool.env]\n"
        f"{env_lines}\n\n"
    )

    if codex_cfg.exists():
        existing = codex_cfg.read_text(encoding="utf-8")
        if "[mcp_servers.image-generation-tool]" in existing:
            _backup(codex_cfg)
            pattern = re.compile(
                r"(?m)^\[mcp_servers\.image-generation-tool\]\n"
                r"(?:(?!^\[)[^\n]*\n)*"
                r"(?:^\[mcp_servers\.image-generation-tool\.env\]\n(?:(?!^\[)[^\n]*\n)*)?"
            )
            updated, count = pattern.subn(block.lstrip(), existing, count=1)
            if count != 1:
                warn("已存在 [mcp_servers.image-generation-tool]，但自动定位旧节失败，跳过以免破坏配置")
                warn(f"请手动编辑 {codex_cfg}")
                return codex_cfg
            codex_cfg.write_text(updated, encoding="utf-8")
            ok(f"更新 {codex_cfg}")
            return codex_cfg
        _backup(codex_cfg)
        with codex_cfg.open("a", encoding="utf-8") as f:
            f.write(block)
    else:
        codex_cfg.write_text(block.lstrip(), encoding="utf-8")
    ok(f"写入 {codex_cfg}")
    return codex_cfg


def _build_env_dict(cfg: dict) -> dict[str, str]:
    """从 config.json 结构构建客户端 env 字典（向后兼容）。"""
    provider = cfg.get("providers", {}).get(cfg.get("default_provider", ""), {})
    env: dict[str, str] = {}
    if provider.get("api_key"):
        env["MICU_API_KEY"] = provider["api_key"]
    if provider.get("base_url") and provider["base_url"] != DEFAULT_BASEURL:
        env["MICU_BASEURL"] = provider["base_url"]
    if cfg.get("save_dir"):
        env["MICU_SAVE_DIR"] = cfg["save_dir"]
        env["MICU_SAVE_DIR_ROOT"] = cfg["save_dir"]
    if cfg.get("grok_api_key"):
        env["MICU_GROK_API_KEY"] = cfg["grok_api_key"]
    if cfg.get("grok_model") and cfg["grok_model"] != DEFAULT_GROK_MODEL:
        env["XAI_MODEL"] = cfg["grok_model"]
    if cfg.get("grok_size_mode") and cfg["grok_size_mode"] != DEFAULT_GROK_SIZE_MODE:
        env["MICU_GROK_SIZE_MODE"] = cfg["grok_size_mode"]
    return env


# ---------- 自检 ----------

def smoke_test(server_path: str, env_dict: dict) -> None:
    step("自检 server 启动")
    env = os.environ.copy()
    env.update(env_dict)
    init_msg = (
        b'{"jsonrpc":"2.0","id":1,"method":"initialize",'
        b'"params":{"protocolVersion":"2024-11-05","capabilities":{},'
        b'"clientInfo":{"name":"installer","version":"1"}}}\n'
    )
    try:
        p = subprocess.Popen(
            [sys.executable, server_path],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as e:
        warn(f"启动失败: {e}")
        return
    try:
        out, errout = p.communicate(input=init_msg, timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()
        out, errout = p.communicate()
    if b'"result"' in out and b'"protocolVersion"' in out:
        ok("server initialize 握手成功")
    else:
        warn("server 没正常握手, 但依赖装好了, 可以重启客户端再试")
        if errout:
            tail = errout[-300:].decode(errors="replace")
            info(f"stderr 末 300 字:\n{tail}")


# ---------- 摘要 ----------

def summary(cfg: dict, claude_cfg: Path | None, codex_cfg: Path | None,
            server_path: str, config_json_path: Path) -> None:
    provider = cfg.get("providers", {}).get(cfg.get("default_provider", ""), {})
    print("\n=== 完成 ===")
    print(f"  python      : {sys.executable}")
    print(f"  server.py   : {server_path}")
    print(f"  config.json : {config_json_path}")
    print(f"  api key     : {mask_key(provider.get('api_key', ''))}")
    print(f"  base_url    : {provider.get('base_url', DEFAULT_BASEURL)}")
    print(f"  model       : {provider.get('model', DEFAULT_MODEL)}")
    print(f"  save_dir    : {cfg.get('save_dir', '')}")
    if cfg.get("grok_api_key"):
        print(f"  grok key    : {mask_key(cfg.get('grok_api_key', ''))}")
        print(f"  grok model  : {cfg.get('grok_model', '')}")
        print(f"  grok size   : {cfg.get('grok_size_mode', DEFAULT_GROK_SIZE_MODE)}")
    if claude_cfg:
        print(f"  Claude 配置 : {claude_cfg}")
    if codex_cfg:
        print(f"  Codex  配置 : {codex_cfg}")
    print()
    print("下一步:")
    print("  1. 重启 Claude Code / Codex CLI")
    print("  2. 让 LLM 说: \"调用 server_info\"")
    print("  3. 看到 base_url / 路由规则就装好了")
    print()
    print(f"后续修改配置直接编辑: {config_json_path}")
    print("  支持多 provider 切换，详见 config.example.json")


# ---------- main ----------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="image-generation-tool MCP 一键安装")
    p.add_argument("--no-claude", action="store_true", help="不写 Claude Code 配置")
    p.add_argument("--no-codex", action="store_true", help="不写 Codex CLI 配置")
    p.add_argument("--no-smoke", action="store_true", help="跳过自检")
    p.add_argument("--yes", action="store_true",
                   help="非交互模式 (从环境变量读 IMAGE_API_KEY / IMAGE_API_SAVE_DIR 等)")
    p.add_argument("--mirror", choices=list(PIP_MIRRORS.keys()), default="default",
                   help=f"pip 镜像 (默认: 官方源). 可选: {', '.join(k for k in PIP_MIRRORS if k != 'default')}")
    p.add_argument("--pypi-index", default=None, help="自定义 pip index URL (覆盖 --mirror)")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    print("=== image-generation-tool MCP 一键安装 ===\n")
    check_python()
    check_pip()
    check_running_clients()

    repo_root = Path(__file__).resolve().parent
    server_path = repo_root / "server.py"
    if not server_path.exists():
        err(f"找不到 server.py: {server_path}")
    info(f"仓库: {repo_root}")

    mirror_url = args.pypi_index or PIP_MIRRORS.get(args.mirror)
    install_deps(repo_root, mirror_url)

    cfg = collect_config(args.yes)
    config_json_path = write_config_json(repo_root, cfg)

    env_dict = _build_env_dict(cfg)
    claude_cfg = write_claude(str(server_path), cfg) if not args.no_claude else None
    codex_cfg = write_codex(str(server_path), cfg) if not args.no_codex else None

    if not args.no_smoke:
        smoke_test(str(server_path), env_dict)

    summary(cfg, claude_cfg, codex_cfg, str(server_path), config_json_path)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[!!] 用户取消. 已写入的备份文件 (.bak.*) 保留供回滚.")
        sys.exit(130)
