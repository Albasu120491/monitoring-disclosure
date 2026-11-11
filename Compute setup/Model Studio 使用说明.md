# Model Studio 本机使用

本目录使用独立的 `.venv` Python 环境，通过个人 workspace 的 OpenAI 兼容接口调用模型。

首次配置：双击 `Setup Model Studio.command`，依次输入完整 base URL、API key 和模型 ID。API key 输入不显示；地址与 key 在输入完成后立即保存。模型 ID 留空时，使用官方示例模型 `qwen-plus` 直接测试聊天接口，不依赖模型列表接口；是否拥有该模型权限以实际结果为准。输入完成后自动执行一次短调用，输出上限为 64 tokens，不自动重试。测试 `qwen-plus` 时关闭思考模式。

凭据保存在 `.model-studio/config.json` 中，目录权限为 700、文件权限为 600，已添加 Git 忽略规则。该文件是本机明文配置；不要分享或上传整个隐藏目录。测试报告不包含 API key。

后续在此目录的终端执行：

```bash
./.venv/bin/python model_studio.py test
```

重新配置：

```bash
./.venv/bin/python model_studio.py setup
```

也支持环境变量 `MODEL_STUDIO_API_KEY`（或 `DASHSCOPE_API_KEY`）、`MODEL_STUDIO_BASE_URL` 和 `MODEL_STUDIO_MODEL`，优先于本地配置。

研究代码中可复用：

```python
from model_studio import load_config, make_client

config = load_config()
with make_client(config) as client:
    response = client.chat.completions.create(
        model=config["model"],
        messages=[{"role": "user", "content": "你好"}],
        max_tokens=64,
    )
    print(response.choices[0].message.content)
```

测试结果保存在 `.model-studio/test-result.json`。`success: true` 表示实际请求已返回非空模型文本；只有本地环境和脚本准备完成不能视为 API 测试通过。

接口参考：[阿里云 OpenAI 兼容接口](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope)。
