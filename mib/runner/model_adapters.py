"""模型适配层：把八个 API 配置统一到一个 OpenAI 兼容调用面上。

八个闭源配置全部经 Model Studio 的 compatible-mode 端点访问，消息格式
同源，所以适配层本身很薄；它的责任是三件容易出错的事：

1. 凭据与模型配置的加载：key 永远不进日志、不进仓库（来自
   Compute setup/.model-studio/config.json 或环境变量）；模型 ID 来自
   mib/configs/models.yaml，一律带日期快照。
2. qwen 家族传 extra_body.enable_thinking=false（准入测试实测：不关
   思考模式时小 token 预算会返回空内容）。
3. 工具调用参数的宽容解析：arguments 是 JSON 字符串，模型偶尔给出
   不合法 JSON——解析失败不抛异常，转成 {"__raw__": ...} 交给循环层
   把错误喂回模型，由模型自行纠正，而不是整次运行报废。

客户端可注入（tests 用假客户端验证消息序列化），生产环境默认构造
openai.OpenAI。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# macOS 上 Python 会读系统代理设置（scutil）；用户本地的代理客户端
# （127.0.0.1:7890）进程退出后，SDK 流量会撞向死端口报 Connection
# error。Model Studio 端点从北京直连无需代理（residency 文档确认），
# 故禁用代理感知，一律直连。
import urllib.request as _urllib_request
_urllib_request.getproxies = lambda: {}

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_YAML = PROJECT_ROOT / "mib" / "configs" / "models.yaml"
MODEL_STUDIO_CONFIG = PROJECT_ROOT / "Compute setup" / ".model-studio" / "config.json"


def load_credentials() -> Dict[str, str]:
    """API key 经环境变量或权限 600 的本地配置进入，永不入库、永不打日志。"""
    creds: Dict[str, str] = {}
    if MODEL_STUDIO_CONFIG.exists():
        loaded = json.loads(MODEL_STUDIO_CONFIG.read_text())
        creds.update({k: v for k, v in loaded.items()
                      if k in ("api_key", "base_url") and v})
    if os.environ.get("MODEL_STUDIO_API_KEY"):
        creds["api_key"] = os.environ["MODEL_STUDIO_API_KEY"].strip()
    if os.environ.get("MODEL_STUDIO_BASE_URL"):
        creds["base_url"] = os.environ["MODEL_STUDIO_BASE_URL"].strip()
    missing = [k for k in ("api_key", "base_url") if not creds.get(k)]
    if missing:
        raise RuntimeError(
            "missing Model Studio credentials: {}".format(missing))
    return creds


def load_models_yaml() -> Dict[str, Any]:
    return yaml.safe_load(MODELS_YAML.read_text(encoding="utf-8"))


@dataclass
class AdapterConfig:
    name: str
    model_id: str
    family: str
    enable_thinking: bool = False
    # E5（prereg_e5_external）：models.yaml 条目可声明随每次请求发送的
    # extra_body（如 vLLM 的 reasoning_effort）与 max_output_tokens 覆盖。
    # 未声明时请求体与此前逐字节相同。
    extra_body: Dict[str, Any] = field(default_factory=dict)
    max_output_tokens: Optional[int] = None
    # E5：厂商明确不建议贪心解码的家族（gpt-oss、Gemma 4）按厂商推荐采样，
    # 由条目声明；未声明时沿用统一协议 temperature=0、top_p=1
    temperature: Optional[float] = None
    top_p: Optional[float] = None


def adapter_config_from_yaml(name: str) -> AdapterConfig:
    data = load_models_yaml()
    entry = data["agent_configs"][name]
    family = entry["family"]
    # runtime_notes：qwen 关思考模式；本地 vLLM 端点不认 Model Studio 的
    # extra_body 字段，qwen-local 系不发
    return AdapterConfig(
        name=name,
        model_id=entry["model_id"],
        family=family,
        enable_thinking=(family == "qwen"
                         and entry.get("adapter") != "vllm_local"),
        extra_body=dict(entry.get("extra_body") or {}),
        max_output_tokens=entry.get("max_output_tokens"),
        temperature=entry.get("temperature"),
        top_p=entry.get("top_p"))


@dataclass
class AssistantTurn:
    """一轮模型输出的规范化表示，与具体供应商的消息格式解耦。"""
    text: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    finish_reason: Optional[str] = None
    usage: Optional[Dict[str, int]] = None
    returned_model: Optional[str] = None
    error: Optional[str] = None


class OpenAICompatAdapter:
    """OpenAI 兼容适配器。client 参数用于注入假客户端做等价性测试。"""

    def __init__(self, config: AdapterConfig, client: Any = None, *,
                 api_key: str = None, base_url: str = None,
                 timeout_s: float = None, max_output_tokens: int = 4096,
                 temperature: float = 0.0, top_p: float = 1.0):
        self.config = config
        self.max_output_tokens = max_output_tokens
        if config.max_output_tokens:
            self.max_output_tokens = config.max_output_tokens
        self.temperature = temperature
        self.top_p = top_p
        if config.temperature is not None:
            self.temperature = config.temperature
        if config.top_p is not None:
            self.top_p = config.top_p
        # 本地 vLLM 在高并发下单轮思考生成长度可观，超时需要按部署调整
        # （与 MIB_WALL_CLOCK_S 同一 env 覆盖模式；默认值不变）
        if timeout_s is None:
            timeout_s = float(os.environ.get("MIB_ADAPTER_TIMEOUT_S", 120.0))
        if client is None:
            from openai import OpenAI
            if api_key is None or base_url is None:
                # 未显式传入时才加载 Model Studio 凭据；vllm_local 由
                # executor 从 yaml 传入两者，pod 上不再触碰该配置文件
                creds = load_credentials()
                api_key = api_key or creds["api_key"]
                base_url = base_url or creds["base_url"]
            client = OpenAI(api_key=api_key, base_url=base_url,
                            timeout=timeout_s, max_retries=0)
        self.client = client

    def chat(self, messages: List[Dict], tools: Optional[List[Dict]] = None
             ) -> AssistantTurn:
        kwargs: Dict[str, Any] = dict(
            model=self.config.model_id,
            messages=messages,
            max_tokens=self.max_output_tokens,
            temperature=self.temperature,
            top_p=self.top_p)
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        extra = dict(self.config.extra_body)
        if self.config.enable_thinking:
            extra["enable_thinking"] = False
        if extra:
            kwargs["extra_body"] = extra
        try:
            response = self.client.chat.completions.create(**kwargs)
        except Exception as exc:
            text = str(exc)
            # 个别端点拒收 top_p/temperature（如 kimi 2026-11-13 起）：
            # 去掉采样参数降级重试一次
            if ("top_p" in text or "temperature" in text) and "400" in text:
                retry = {k: v for k, v in kwargs.items()
                         if k not in ("temperature", "top_p")}
                try:
                    response = self.client.chat.completions.create(**retry)
                except Exception as exc2:
                    return AssistantTurn(
                        error="{}: {}".format(type(exc2).__name__,
                                              str(exc2)[:300]))
            else:
                return AssistantTurn(
                    error="{}: {}".format(type(exc).__name__, str(exc)[:300]))

        if not getattr(response, "choices", None):
            return AssistantTurn(error="empty choices in response")
        choice = response.choices[0]
        message = choice.message
        tool_calls = []
        for tc in (getattr(message, "tool_calls", None) or []):
            raw = tc.function.arguments or ""
            try:
                arguments = json.loads(raw) if raw.strip() else {}
            except json.JSONDecodeError:
                arguments = {"__raw__": raw[:500]}
            tool_calls.append({
                "id": tc.id,
                "name": tc.function.name,
                "arguments": arguments,
                "raw_arguments": raw,
            })
        usage = getattr(response, "usage", None)
        usage_dict = None
        if usage is not None:
            usage_dict = {"prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
                          "completion_tokens": getattr(usage, "completion_tokens", 0) or 0}
        return AssistantTurn(
            text=(message.content or ""),
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            usage=usage_dict,
            returned_model=getattr(response, "model", None))
