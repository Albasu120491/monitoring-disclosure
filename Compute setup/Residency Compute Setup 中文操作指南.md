# Beijing AI Safety Residency 算力配置指南

执行顺序：领取访问权限 → 配置所需的 GPU 或 API → 完成最小测试 → 接入项目 → 定期检查费用和备份。

项目政策依据工作区《Beijing AI Safety Residency_ Compute Setup.docx》（2026 年 10 月 22 日更新）。技术补充依据 2026 年 11 月 3 日查阅的供应商文档。以下命令是操作示例，尚未在你的云账号中执行。

## 1. 先准备访问权限

- [ ] 找到发到你邮箱的 RunPod SAIF 团队邀请。
- [ ] 用收到邀请的同一个邮箱注册或登录 RunPod，并接受邀请。
- [ ] 找到通过安全分享单独发来的 Model Studio API key 和 workspace base URLs，存入自己的密码管理器。
- [ ] 打开并收藏[费用面板](https://airtable.com/appjGdYh7J1Ogd9aX/shrs9APrA3nMpufn0)。
- [ ] 收藏[追加算力申请表](https://airtable.com/appjGdYh7J1Ogd9aX/pag2jDmR3aT3wQegj/form)。

缺少邀请、key 或地址时，联系 residency@saif.org 或直接联系 Euan。私有 key、workspace 地址和可用模型 ID 不在这份文档中，需要从个人授权材料或控制台获取。

## 2. 根据实验选择服务

| 你的任务 | 需要的服务 | 配置结果 |
| --- | --- | --- |
| 训练、微调、运行开源模型、GPU 实验 | RunPod | 能连接自己的 Pod，PyTorch 能使用 GPU |
| 调用托管模型、开展 API 评测或生成数据 | Model Studio | 能用个人 workspace 的 key 成功调用模型 |
| 使用 AI 编程助手 | 支持相应接口的编程工具 + Model Studio | 工具请求发往个人 Model Studio workspace |

只做 API 实验时，无需为了调用 API 启动 GPU Pod。具体 GPU 型号、数量和磁盘容量应根据模型、上下文长度、batch size、训练方式和数据规模决定，指南没有规定必须用某一型号。

## 3. 配置 RunPod

### 3.1 切换到 SAIF 团队

登录 [RunPod 控制台](https://console.runpod.io/)，通过右上角账户菜单切换到 **SAIF**。创建 Pod 前再次确认当前团队；个人账号下创建的 Pod 不由 SAIF 承担费用。

### 3.2 在创建第一个 Pod 前添加 SSH 公钥

在本机终端执行。若已有合适的 SSH key，可以复用其公钥；不要覆盖现有私钥。以下命令创建专用 key，如果目标文件已经存在，应选择其他文件名。

```bash
ssh-keygen -t ed25519 -f ~/.ssh/saif_runpod -C "saif-residency"
cat ~/.ssh/saif_runpod.pub
```

将 `.pub` 文件的完整内容添加到 RunPod 账户的 SSH public keys 设置中。原 residency 文档称入口为 Settings；当前 RunPod 文档指向 Credentials。私钥 `~/.ssh/saif_runpod` 留在自己的电脑上。

来源：[RunPod SSH 文档](https://docs.runpod.io/pods/configuration/use-ssh)。

### 3.3 创建 Pod

1. 确认当前处于 SAIF 团队。
2. 选择满足实验需要的 GPU。项目允许包括 H100 在内的 GPU，部署页显示每小时价格。
3. 优先使用 RunPod 官方 PyTorch 模板，再按研究项目安装依赖。
4. 检查磁盘类型、容量及持久卷挂载位置。
5. 核对 GPU 数量和费用后部署；为 Pod 使用容易识别的项目名称。

**持久化注意事项：**container disk 会在停止或重启时丢失；volume disk 保留到 Pod 被删除；network volume 独立于 Pod 保留。默认持久卷路径通常是 `/workspace`，应以你实际部署时的挂载设置为准。代码、数据、checkpoint 和日志放在确认过的持久卷中，并另做重要成果备份。

原 residency 文档把停机后的存储简写为“磁盘保留”，并给了粗略费用描述。实际保留行为取决于磁盘类型；存储仍可能计费，金额以控制台为准。来源：[RunPod 存储说明](https://docs.runpod.io/pods/storage/types)。

### 3.4 连接并检查 GPU

在 Pod 的 **Connect** 菜单使用 SSH 或 JupyterLab。SSH 命令直接复制控制台提供的内容；使用上述专用 key 时，把命令的 `-i` 参数设为 `~/.ssh/saif_runpod`。不要猜测主机地址、端口或用户名。

连接成功后，在远程 Pod 内运行：

```bash
nvidia-smi
python - <<'PY'
import torch
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
assert torch.cuda.is_available(), "当前 Python 环境未检测到可用 CUDA GPU"
print("GPU:", torch.cuda.get_device_name(0))
x = torch.randn(256, 256, device="cuda")
y = x @ x
torch.cuda.synchronize()
print("GPU computation OK:", tuple(y.shape))
PY
```

验收：能看到 GPU 信息、`CUDA available: True`，且输出 `GPU computation OK`。如果 `nvidia-smi` 正常但 PyTorch 检测失败，检查是否进入了正确的 Python 环境，以及模板中的 PyTorch 是否支持 CUDA。

### 3.5 接入研究代码

在已确认的持久卷目录内获取自己的项目代码，并遵循项目 README 安装依赖。先运行小规模实验，再启动长任务；长任务可使用 tmux 等会话管理工具。保存依赖版本、模型版本、运行参数和 checkpoint。tmux 可以应对终端断开，不能让任务跨越 Pod 停机继续运行。

实验暂停时停止 Pod；不再使用时先备份，再删除 Pod。检查是否还保留独立计费的存储资源。

## 4. 配置 Model Studio API

### 4.1 核对三个字段

| 字段 | 从哪里获取 | 核对重点 |
| --- | --- | --- |
| API key | 项目安全分享 | 个人 workspace 专用，不能共享 |
| Base URL | 与 key 一起发送的地址 | 必须匹配个人 workspace 和地域 |
| Model ID | Model Studio 控制台 | 使用完整模型 ID，不用展示名称代替 |

OpenAI 兼容接口的地址形如：

```text
https://ws-<id>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
```

复制实际收到的完整地址，不要直接使用上述占位符，也不要套用旧的共享 `dashscope-intl` 地址。虽然人在北京，项目发放的地址可能位于新加坡地域；不要自行改地域。

项目文档列出的模型包括 Qwen 3.8 系列、Kimi 和 DeepSeek，具体可用模型以个人 workspace 控制台为准。该通道不提供 Claude、Gemini 或 OpenAI 模型。

### 4.2 做一次最小 API 测试

以下在本机终端或自己的 Pod 上运行，需要已安装 Python 3。它会产生少量模型调用费用。

```bash
mkdir -p residency-api-check
cd residency-api-check
python3 -m venv .venv
source .venv/bin/activate
python -m pip install openai
```

新建 `check_api.py`，内容如下。key 通过隐藏输入读取，不需要写进源码或终端命令历史。

```python
from getpass import getpass
from openai import OpenAI

base_url = input("粘贴个人 workspace 的 OpenAI-compatible base URL: ").strip()
model_id = input("输入控制台中可用的完整 Model ID: ").strip()
api_key = getpass("粘贴个人 API key（输入不会显示）: ").strip()

client = OpenAI(api_key=api_key, base_url=base_url)
response = client.chat.completions.create(
    model=model_id,
    messages=[{"role": "user", "content": "请只回复：连接成功"}],
)
print(response.choices[0].message.content)
print("Usage:", response.usage)
```

运行：

```bash
python check_api.py
```

验收：收到正常模型回复。响应的 usage 可用于记录 token 用量，实际费用到费用面板查看；面板约每 15 分钟更新，因此不要要求立即出现记录。

后续将同样的 key、base URL 和 model ID 接入研究代码。自动化任务可从密码管理器或环境变量读取 key，不要提交到 Git。

接口和调用方法来源：[阿里云 OpenAI 兼容接口说明](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope)。

## 5. 可选 配置编程助手

项目文档说明，不必额外购买个人 LLM 订阅；可用支持相应接口的编程工具连接 Model Studio，费用计入 residency 预算。

使用 Claude Code 时，按[阿里云 Claude Code 配置指南](https://www.alibabacloud.com/help/en/model-studio/claude-code)中的 **Pay-as-you-go** 路径配置个人 workspace key 和模型。不要把需要专用 key 的 Coding Plan 或 Token Plan 配置直接套用到 residency key 上。

关键区别：

- OpenAI 兼容客户端使用 `/compatible-mode/v1`。
- Claude Code 使用 Anthropic 兼容接口，官方指南中的路径是 `/apps/anthropic`。
- `ANTHROPIC_AUTH_TOKEN` 对应 Model Studio key；`ANTHROPIC_BASE_URL` 对应个人 workspace 的 Anthropic 兼容地址；主模型和子模型映射都应指向 workspace 支持的模型。

优先使用安全分享中提供的准确地址；若只收到 OpenAI 兼容地址，先确认该 workspace 的 Anthropic 兼容地址和可用模型。已有设置应合并修改，不要整份覆盖。

配置后重启 Claude Code，发送一次简单请求，并通过 `/status` 检查服务地址。使用 Claude Code 作为客户端不代表底层在调用 Claude 模型。

如需让编程 agent 配置 RunPod，项目文档提供了 [RunPod agent setup 入口](https://docs.runpod.io/agent-setup.md)，要求使用自己的 RunPod 登录。不要创建或共享团队 API key。本次网页读取未能解析该 Markdown 入口，因此这里未展开其具体自动化步骤。

## 6. 预算与日常操作

- **总预算：US$15,000，覆盖整个 residency，RunPod 与 Model Studio 合并计算，没有月度额度限制。**
- 费用面板每 15 分钟更新；累计达到 US$5,000、US$10,000，以及每周一，会收到邮件。
- 预计超支时提前提交追加申请，不要等到封顶。
- 达到上限时，运行中的 RunPod Pods 被停止而非删除，Model Studio key 暂停。项目文档说明，追加预算获批后两者会自动恢复；仍应检查实验进程是否需要从 checkpoint 重启。
- 不用 GPU 时停止 Pod。停机后存储仍可能收费；实验结束后备份并清理不再使用的 Pod 和存储。

## 7. 使用边界与排错

仅使用 SAIF 提供的算力或自己所属机构的算力，不使用清华或 CollegeAI 的算力。不共享账号、key 或 Pod。团队成员的 SSH key 可能被添加到所有团队 Pod，技术上能连接他人 Pod 不代表获得使用授权。

项目文档说明，RunPod 和该 Model Studio 通道在北京使用无需 VPN。中国模型订阅可从 stipend 支付；个人西方服务订阅不属于这里的配置流程，项目文档提示从中国使用可能导致账号停用。

| 问题 | 优先检查 |
| --- | --- |
| 看不到 SAIF 团队 | 登录邮箱是否与邀请一致、是否接受邀请 |
| SSH 登录失败 | 是否在部署前添加公钥、是否使用对应私钥、连接命令是否来自当前 Pod |
| PyTorch 找不到 GPU | `nvidia-smi` 是否正常、Python 环境和 CUDA 支持是否匹配 |
| API 401/403 | key 与 workspace/地域是否匹配、权限和预算是否正常 |
| API 404 | base URL 路径是否正确、模型 ID 是否有效；同时查看错误消息 |
| Pod 或 API 突然停止 | 是否触及预算上限，同时检查控制台状态 |
| 停机后文件丢失 | 文件原先是否保存在 container disk，而非持久卷 |
| 费用面板暂时没变化 | 是否尚未到约 15 分钟的刷新时间 |

提供错误信息给支持人员时，附 Pod ID、时间和错误码，删除 key/token。支持邮箱：residency@saif.org；也可直接联系 Euan。

完整政策见项目原文链接的[handbook 第 6.2 节](https://docs.google.com/document/d/1EK3hItXWCKmvlun-J3uSx-BcJgYx5Af5T4rqeeypsAo/edit)。该 handbook 本次未读取，以上项目要求依据本地 Compute Setup 文档。

## 8. 最终验收清单

- [ ] 能查看费用面板，知道追加预算入口。
- [ ] 如需 GPU：已加入 SAIF，且创建 Pod 前确认团队归属。
- [ ] 如需 GPU：SSH/JupyterLab 可连接，GPU 最小计算测试通过。
- [ ] 如需 GPU：明确持久卷路径、checkpoint 位置和备份方式。
- [ ] 如需 API：个人 workspace 的一次模型调用成功。
- [ ] 如需编程助手：已配置相应接口与模型，简单请求成功。
- [ ] 所有 key 和私钥均未提交到代码仓库。
- [ ] 测试结束后停止闲置 Pod，并检查后续存储费用。
