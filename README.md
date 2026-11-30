# EvoAgent PR Reviewer

EvoAgent PR Reviewer 是一个面向 Pull Request（拉取请求）代码变更的 Agent Review（智能体审查）实验项目。
它接收 Unified Diff（统一差异格式），定位新增代码，再通过确定性扫描、Agent 协作、质量门禁和持久化任务状态生成结构化审查报告。

> **项目定位**：这是一个用于源码学习、流程复现和二次实践的项目快照，不代表从零独立开发的生产系统。
> README 以当前源码为准；没有实际运行或配置的能力不会被描述为已验证。

## 项目解决什么问题

传统代码审查需要开发者逐行查看 Pull Request。这个项目尝试把审查过程拆成可以观察和验证的步骤：

1. 接收仓库标识、PR 编号和完整 Diff；
2. 用确定性 Python 逻辑解析文件路径、新增行号和新增内容；
3. 对新增代码执行规则扫描，或在配置模型后运行 `agentic` 多 Agent 审查；
4. 通过证据、定位、置信度和发布规则过滤审查结论；
5. 保存任务状态、执行轨迹、checkpoint（检查点）和最终 Report（报告）。

输入是代码变更，输出不是一段普通聊天文本，而是带有文件、行号、证据、严重程度、修复建议和测试建议的结构化 Finding（问题发现）。

## 当前核心架构

```mermaid
flowchart LR
    Client[浏览器或 API 客户端] --> API[ApiHandler\nHTTP API]
    API --> Service[ReviewService\n参数校验与任务编排]
    Service --> Queue[TaskQueue\n同步或异步]
    Service --> Harness[ReviewHarness\n工作流与状态推进]
    Harness --> Parser[parse_unified_diff\n确定性 Diff 解析]
    Harness --> Reviewer[Reviewer\n规则扫描或 Agent 协作]
    Reviewer --> Agents[Lead / Security Worker /\nCorrectness-Reliability Worker / Critic]
    Reviewer --> Gates[Finding Gates\n格式 / 证据 / 置信度 / 发布]
    Service --> Store[TaskStore\nSQLite 或 PostgreSQL]
    Store --> Report[ReviewReport\nJSON / Markdown]
```

### 真实入口和关键模块

| 作用 | 文件与关键符号 |
| --- | --- |
| 程序启动 | `/evoagent/__main__.py` 的 `run()` |
| HTTP API | `/evoagent/api.py` 的 `ApiHandler.do_POST()`、`ApiHandler.do_GET()` |
| 服务编排 | `/evoagent/service.py` 的 `ReviewService` |
| Diff 解析 | `/evoagent/diff_parser.py` 的 `parse_unified_diff()` |
| 工作流与状态 | `/evoagent/harness.py` 的 `ReviewHarness` |
| Agent 审查 | `/evoagent/reviewer.py`、`/evoagent/agentic_core.py` |
| 任务队列 | `/evoagent/task_queue.py` |
| 状态持久化 | `/evoagent/store.py`、`/evoagent/postgres_store.py` |
| Finding 质量门禁 | `/evoagent/gates.py` |
| Web 管理台 | `/web/index.html`、`/web/app.js`、`/web/app.css` |

### 离线评测边界

- `evoagent/evaluation/dataset.py`：加载、校验评分用例并生成数据集指纹。
- `evoagent/evaluation/matching.py`：确定性匹配预期发现和审查结果。
- `evoagent/evaluation/comparison.py`：比较已生成的指标和门禁结果。
- `evoagent/evaluation_harness.py`：组织评测运行，保留旧的导入入口。现有 API、审查执行路径和依赖不变。

## 从 `POST /v1/reviews` 到 Report

### 同步模式

```text
POST /v1/reviews
  -> ApiHandler.do_POST()
  -> 校验 repository、pull_request、mode、diff
  -> ReviewService.create_review()
  -> ReviewHarness.run()
  -> parse_unified_diff()
  -> Reviewer 执行扫描或 Agent 审查
  -> Critic 与 Gate 整理和过滤 Finding
  -> TaskStore 保存 SUCCESS 与 Report
  -> 返回 JSON Report
```

### 异步模式

页面中的“放入异步队列”或 API 的 `?async=true` 会走异步路径：

```text
POST /v1/reviews?async=true
  -> ReviewService.enqueue_review()
  -> 创建 PENDING 任务
  -> TaskQueue.submit()
  -> 返回 task_id
  -> 后台 Worker 取出任务
  -> ReviewHarness 执行审查
  -> SUCCESS / FAILED / CANCELLED
  -> 通过任务接口获取 Report
```

异步提交成功时，返回结果类似：

```json
{
  "task_id": "任务唯一编号",
  "state": "PENDING",
  "queue": "memory-acked"
}
```

`task_id` 是系统内部的任务编号，不等于 PR 编号。`PENDING` 表示任务已经接收并等待或正在处理，不是最终审查结论。

## Diff 如何变成 Finding

`parse_unified_diff()` 负责处理格式和位置，不让 LLM 猜文件路径和行号：

- `+++ b/app.py` 提供新文件路径；
- `@@ -1 +1,3 @@` 提供新文件行号起点；
- 单个 `+` 开头的行进入 `added_lines`；
- 单个 `-` 开头的删除行当前不会进入 `added_lines`；
- 每条新增行至少包含 `path`、`line` 和 `content`。

解析后的结果再交给规则扫描器或 Agent，让它判断新增代码是否存在安全、正确性、可靠性或质量问题。

## 快速开始

### 环境要求

- Python 3.11（Dockerfile 使用 `python:3.11-slim`）；
- 可选：Docker Compose，用于 PostgreSQL 和 Redis 组合环境；
- 真实 `agentic` 审查需要配置一个兼容的 LLM（大语言模型）提供方；没有模型时可以启动服务和访问健康检查，但不能执行需要模型的审查。

### 本地启动

```bash
git clone https://github.com/ZhuoS62/evoagent-pr-reviewer.git
cd evoagent-pr-reviewer

python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

cp .env.example .env
python -m evoagent
```

默认监听：

```text
http://127.0.0.1:8080
```

健康检查：

```bash
curl http://127.0.0.1:8080/health
```

本地默认关闭登录，服务公开到网络前必须启用认证并配置强密码和随机密钥。不要把 `.env`、API Key（接口密钥）、GitHub Token 或数据库文件提交到仓库。

### Docker Compose

```bash
cp .env.example .env
# 在 .env 中设置至少一个安全的管理员密码和认证密钥
docker compose up --build
```

`docker-compose.yml` 会启动 PostgreSQL、Redis 和 EvoAgent。这个方式适合了解生产依赖装配；首次学习最短调用链时，建议先使用 SQLite 和进程内队列。

## 配置 LLM

配置项示例位于项目根目录的 `.env.example`，当前源码支持以下类型：

- `local`：本地规则审查，不配置远程模型；
- `deepseek`：DeepSeek 官方 API；
- `openrouter-deepseek-free` / `openrouter-free`：通过 OpenRouter 调用免费路由；
- `custom`：其他 OpenAI Chat Completions 兼容接口。

示例：

```env
EVOAGENT_LLM_PROVIDER=custom
EVOAGENT_LLM_BASE_URL=https://example.com/v1
EVOAGENT_LLM_API_KEY=<your-api-key>
EVOAGENT_LLM_MODEL=<model-name>
```

上面的地址、密钥和模型名只是配置格式示例，不是可直接使用的凭据。

## API 示例

以下请求提交一个同步审查任务。`pull_request` 必须是整数；`diff` 是完整的 Unified Diff 文本。

```bash
curl -X POST http://127.0.0.1:8080/v1/reviews \
  -H 'Content-Type: application/json' \
  -d @- <<'JSON'
{
  "repository": "demo/api",
  "pull_request": 13,
  "mode": "agentic",
  "diff": "diff --git a/app.py b/app.py\nnew file mode 100644\n--- /dev/null\n+++ b/app.py\n@@ -0,0 +1,3 @@\n+def validate(value):\n+    # TODO finish validation\n+    return True\n"
}
JSON
```

查询任务和 Markdown 报告：

```bash
curl http://127.0.0.1:8080/v1/tasks/<task-id>
curl http://127.0.0.1:8080/v1/tasks/<task-id>/report
```

如果启用了认证，需要先登录并在请求中携带 Bearer Token（Bearer 令牌）。

## GitHub Webhook

源码包含 `/webhooks/github` 入口，用于接收 `pull_request` 事件，并支持 `opened`、`reopened` 和 `synchronize` 等动作。

启用前需要配置：

- `EVOAGENT_GITHUB_WEBHOOK_SECRET`；
- GitHub Token 或 GitHub App 配置；
- 公网可访问的 Webhook 地址；
- 根据风险决定是否开启自动评论回写。

本仓库没有配置生产 GitHub 凭据，也没有验证公网 Webhook 部署。不要把 Token、Webhook Secret 或私钥提交到 GitHub。

## 测试

运行全部单元测试：

```bash
python -m unittest discover -s tests -v
```

运行最小核心链路测试：

```bash
PYTHONPATH=tests python -m unittest \
  tests.test_diff_parser \
  tests.test_harness \
  tests.test_reviewer \
  tests.test_service
```

### 当前快照的验证边界

在本地 Python 3.14 虚拟环境中运行全部测试时，当前快照实际结果为：70 个测试中 64 个通过、1 个失败、5 个错误。

- 5 个错误与缺少 `evaluation_data/` 下的评测数据文件有关；
- 1 个失败来自现有安全修复测试对引号格式的严格断言；
- 这不代表整个项目测试通过，也不代表真实 LLM、GitHub Webhook 或公网部署已经验证。

评测数据集没有随本次源码快照上传。相关评测脚本位于 `/scripts/`，需要准备对应数据后再运行。

## 不在本次上传范围内的内容

- 本地 `.venv/`、`.env`、数据库和日志；
- `/Users/sw/Desktop/EvoAgent/EvoAgent学习文档.md` 等学习材料；
- 临时 Fake 演示服务启动脚本；
- 真实 API Key、GitHub Token、Webhook Secret 和私钥；
- PostgreSQL、Redis 的实际生产数据；
- 任何生产环境配置和公网部署状态。

## 学习和面试表达建议

可以基于这个项目诚实地表达为：

> 我对 EvoAgent 进行了源码学习和本地复现，重点理解了从 Pull Request Diff 到结构化 Finding 的调用链，并独立完成了本地实验、流程复述和后续小修改。这个项目原始代码并非我从零独立开发，因此我会区分源码理解、实际运行验证和我自己完成的修改。

不要把仓库中的全部功能、测试数量、评测指标或生产能力直接包装成个人独立贡献。
