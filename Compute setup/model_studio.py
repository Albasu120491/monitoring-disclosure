"""Configure and test the residency's personal Model Studio workspace."""
import argparse
from datetime import datetime, timezone
import getpass
import json
import os
import re
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

from openai import OpenAI, APIConnectionError, APIStatusError, APITimeoutError

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / ".model-studio"
CONFIG = PRIVATE / "config.json"
REPORT = PRIVATE / "test-result.json"


def save_private(path, data):
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    PRIVATE.chmod(0o700)
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as output:
        json.dump(data, output, ensure_ascii=False, indent=2)
        output.write("\n")
    temporary.chmod(0o600)
    temporary.replace(path)


def validate_url(value):
    value = value.strip().rstrip("/")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname
            or not parsed.hostname.endswith(".maas.aliyuncs.com")
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.port not in (None, 443)
            or parsed.path != "/compatible-mode/v1"):
        raise ValueError("请使用项目发放的 HTTPS workspace 地址，结尾为 /compatible-mode/v1。")
    return value


def load_config():
    data = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    for field, variable in (("api_key", "MODEL_STUDIO_API_KEY"),
                            ("base_url", "MODEL_STUDIO_BASE_URL"),
                            ("model", "MODEL_STUDIO_MODEL")):
        if os.environ.get(variable):
            data[field] = os.environ[variable].strip()
    if not data.get("api_key") and os.environ.get("DASHSCOPE_API_KEY"):
        data["api_key"] = os.environ["DASHSCOPE_API_KEY"].strip()
    return data


def make_client(config):
    return OpenAI(api_key=config["api_key"],
                  base_url=validate_url(config["base_url"]),
                  timeout=60.0, max_retries=0)


def setup():
    if not sys.stdin.isatty():
        raise ValueError("请在交互式终端运行 setup，以便隐藏 API key 输入。")
    config = load_config()
    print("Model Studio 本机配置\nAPI key 输入不会显示，也不会写入测试报告。")
    print("配置保存在当前项目 .model-studio/config.json，仅当前用户可读写，已加入 Git 忽略。")
    previous = config.get("base_url", "")
    if previous:
        print("当前 workspace 地址：", previous)
    entered = input("Workspace base URL" + (" [回车保留上方地址]" if previous else "") + ": ")
    config["base_url"] = validate_url(entered or previous)
    key = getpass.getpass("API key" + (" [回车保留已有值]" if config.get("api_key") else "") + ": ").strip()
    config["api_key"] = key or config.get("api_key", "")
    if not config["api_key"]:
        raise ValueError("API key 不能为空。")
    if any(c.isspace() for c in config["api_key"]):
        raise ValueError("API key 内含空白，请重新复制完整密钥，不要包含换行。")
    # Save credentials before any optional prompt or network request.
    save_private(CONFIG, config)
    default_model = config.get("model") or "qwen-plus"
    print("直接测试聊天接口，不依赖模型列表接口。默认 qwen-plus 来自官方示例，权限需实测。")
    model = input("完整 Model ID [回车使用 " + default_model + "]: ").strip() or default_model
    config["model"] = model
    save_private(CONFIG, config)
    print("配置已保存。开始一次简短 API 调用，最多生成 64 tokens。")
    return run_test(config)


def run_test(config):
    missing = [k for k in ("api_key", "base_url", "model") if not config.get(k)]
    if missing:
        raise ValueError("缺少配置：" + ", ".join(missing) + "。请先运行 setup。")
    validate_url(config["base_url"])
    started = time.monotonic()
    result = {"tested_at": datetime.now(timezone.utc).isoformat(),
              "base_url": config["base_url"], "requested_model": config["model"],
              "success": False}
    try:
        with make_client(config) as client:
            options = {"extra_body": {"enable_thinking": False}} if config["model"] == "qwen-plus" else {}
            response = client.chat.completions.create(
                model=config["model"],
                messages=[{"role": "user", "content": "请只回复：连接成功"}],
                max_tokens=64,
                **options,
            )
        if not response.choices:
            result["error"] = "接口返回成功，但没有返回 choices。"
        else:
            choice = response.choices[0]
            content = choice.message.content or ""
            result.update({"success": bool(content.strip()), "http_request_succeeded": True,
                           "returned_model": response.model, "response": content,
                           "finish_reason": choice.finish_reason,
                           "usage": response.usage.model_dump() if response.usage else None})
            if not content.strip():
                result["error"] = "API 可连接，但未返回可见文本；检查是否使用推理模型且输出额度过小。"
    except APITimeoutError:
        result["error"] = "请求超过 60 秒；检查网络或模型响应时间。"
    except APIConnectionError:
        result["error"] = "连接失败；检查 DNS、TLS、网络及 workspace 地址。"
    except APIStatusError as error:
        hints = {401: "检查 API key 与 workspace/地域是否匹配。",
                 403: "检查模型权限、workspace 权限和预算。",
                 404: "检查 base URL 和完整模型 ID。",
                 429: "检查额度和调用速率。"}
        result.update({"http_status": error.status_code,
                       "error": hints.get(error.status_code, "服务返回错误。")})
        # Only allow diagnostic fields; scrub credentials before truncating.
        if isinstance(error.body, dict):
            body = error.body.get("error", error.body)
            if isinstance(body, dict):
                for source, target in (("code", "error_code"), ("message", "error_message")):
                    if body.get(source):
                        value = str(body[source]).replace(config["api_key"], "[REDACTED]")
                        result[target] = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", value)[:500]
    result["elapsed_seconds"] = round(time.monotonic() - started, 2)
    # Defensive redaction even if the provider echoes credentials unexpectedly.
    result = json.loads(json.dumps(result, ensure_ascii=False).replace(config["api_key"], "[REDACTED]"))
    save_private(REPORT, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("测试报告：", REPORT)
    return 0 if result["success"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup", "test"])
    args = parser.parse_args()
    try:
        return setup() if args.command == "setup" else run_test(load_config())
    except (ValueError, OSError) as error:
        print("配置未完成：", str(error), file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。")
        return 2


if __name__ == "__main__":
    sys.exit(main())
