# MetricLens · 多智能体数据分析工作台

[![CI](https://github.com/GaoleDai/MetricLens-MultiAgent-Analytics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GaoleDai/MetricLens-MultiAgent-Analytics/actions/workflows/ci.yml) [![Python 3.11–3.13](https://img.shields.io/badge/Python-3.11--3.13-3776AB?logo=python&logoColor=white)](pyproject.toml) [![License MIT](https://img.shields.io/badge/License-MIT-247A60)](LICENSE)

MetricLens 让用户在网页或飞书里查询数据、核对计算口径，并把结果做成可修订的 HTML 或 Excel 报告。数据可以来自 CSV、Excel、静态 HTML 或授权的 PostgreSQL 表。

**Deep Agents** 负责日常分析，复杂任务可启用 **LangGraph** 编排。每份报告保留分析结果与来源的关联，方便复核数字和对比版本。

> **“按客户所在州，列出 2017 年已交付商品成交额前五名，同时列出这些州的支付额。”**
>
> **“把结果做成 HTML 报告。再出一版，只保留前三名，其他部分不变。”**

这两轮对话里有两个容易出错的地方。计算时，同一笔订单可能有多件商品和多次付款。修订时，用户希望缩小排名范围，同时保留第一版报告。

| 环节 | MetricLens 如何处理 |
| --- | --- |
| 确认口径 | Olist 示例按购买时间筛选已交付订单，按客户州分组，用商品成交额排序。支付额只作对照。 |
| 分别计算 | 商品成交额汇总商品行的 `price`，不含运费。支付额汇总支付记录的 `payment_value`。两条路径分别关联订单，避免重复计数。 |
| 交付与修订 | 报告引用已登记的分析结果。已有完整排名且授权仍有效时，可据此缩小范围。新版单独保存，原版仍可下载。 |

<details>
<summary>观看报告修订演示 · 26 秒</summary>

在对话中打开月度收入报告，放大图表，再基于版本 2 修改标题。新附件标明「版本 3 · 基于版本 2」，方便回到上一版核对。

![预览收入图表并将报告从版本 2 修订为版本 3](docs/screenshots/report-revision.gif)

本次录屏使用合成数据。工作台、API 和报告服务实际运行，离线测试脚本按预设流程处理修订请求，未调用在线模型。

</details>

<details>
<summary>查看完整工作台截图</summary>

![数据对话、报告附件与任务状态](docs/screenshots/workbench-chat.png)

网页端显示名为 DS Studio。图中展示一次文件分析的报告交付，右侧可展开数据来源、耗时和运行记录。

</details>

## Agent 如何协作

React 工作台经 FastAPI 提交请求。飞书连接器和 MCP 的 `run_analysis` 工具复用同一个任务服务。服务先写入任务账本并返回任务 ID，独立 Worker 再领取任务。网页通过 SSE 接收进度，刷新页面后也能按任务 ID 查询状态。

```mermaid
flowchart TD
    Web["React · FastAPI"] --> S["任务账本与 Worker"]
    Feishu["飞书机器人"] --> S
    MCP["MCP 客户端"] --> S
    S -->|规则命中| F["指标快查 / 局部修订"]
    S -->|需要模型| M["主控 Agent"]
    M -->|默认 · Deep Agents| A["分析 Agent"]
    M -->|可选 · LangGraph| P["规划 Agent"]
    A --> B["登记指标与分析结果"]
    B --> R["直接回答 / 报告 Agent"]
    P --> X["按需调度检索、SQL、统计"]
    X --> V["规则检查与校验 Agent"]
    F --> E["交付答案或版本化报告"]
    R --> E
    V -->|通过| E
    classDef entry fill:#f1f5f9,stroke:#94a3b8,color:#1e293b
    classDef core fill:#e8efff,stroke:#6585cf,color:#19366e
    classDef result fill:#e3f5ed,stroke:#50a389,color:#124b3b
    class Web,Feishu,MCP,F entry
    class S,M,A,P,X,B core
    class E,R,V result
```

图中展示新建分析的主要路径。已有结果满足复用条件时，主控可以跳过分析阶段。DAG 中的报告由报告角色在校验通过后生成。

### 默认三角色

`Deep Agents` 按任务创建主控、分析和报告三个角色。主控判断需要查询、澄清还是修订。分析角色调用文件、数据库或沙箱工具，登记计算结果。报告角色读取这些结果，缺少必要指标时可以请求补算。角色按需调用，一次提问不一定经过三个模型。

例如，用户刚查完均值，接着要求把已有结果整理成标准报告。满足复用条件时，系统重新核对文件版本与访问权限，直接调用报告渲染工具，省去一次报告文案生成。若输入文件已变更，旧结果不能直接沿用。

### 可选七角色工作流

在本机 `.env` 中设置 `WORKFLOW_V2_ENABLED=true` 和 `WORKFLOW_ROLE_PROFILE=seven`，重启 API 与 Worker。主控保留任务入口，规划角色提交结构化依赖图，调度器只执行本次计划需要的节点。

| 角色 | 输入与输出 | 执行约束 |
| --- | --- | --- |
| 主控 | 用户请求、当前会话 → 任务类型或澄清问题 | 选源受当前授权范围约束 |
| 规划 | 任务目标 → 带依赖和验收条件的 `PlanSpec` | 拒绝循环依赖、非法授权和缺失校验的计划 |
| 知识检索 | 业务术语 → 可定位的原文片段 | 只接受本次检索实际返回的引用 |
| SQL 分析 | 授权表、指标口径 → 查询快照 | 只读身份与 SQL 语法树检查共同限制执行 |
| 统计分析 | 文件或上游结果 → 指标、表格和图表 | 生成的 Python 在 Docker 沙箱内执行 |
| 结果校验 | 上游证据 → 通过、澄清或指定修复节点 | 模型不能覆盖程序判定的硬性错误 |
| 报告生成 | 通过校验的分析结果 → HTML 或 Excel | 发布前再次检查证据，修订另存为新版本 |

**谁负责调度？** LangGraph 的外层状态图循环执行 `schedule_wave`。应用调度器从业务依赖图中选出前置条件已满足的节点。统计和报告沿用 Deep Agents，规划、检索、SQL 和校验通过 LangChain 的 `create_agent` 装配各自允许的工具。默认最多 8 个业务节点，最多 2 个节点并行，每个节点最多尝试 2 次。

**失败后从哪里继续？** 假设知识检索和 SQL 查询互相独立，校验发现 SQL 选错了分组维度。若校验返回合法的修复目标且预算允许，调度器只重跑 SQL 和依赖它的后续节点。重新发起任务时，还要比对输入哈希、授权范围与实现指纹。恢复以业务节点为单位，工具调用中途无法逐步续跑。

## 怎么核对一个数字

假设一笔订单有两件商品，单价分别为 60 和 40，另有两笔付款，金额分别为 70 和 35。直接将商品行与支付行按订单号连接，会得到四行，汇总后错误地得到成交额 200、支付额 210。按各自粒度聚合后，正确结果是 **成交额 100、支付额 105**。仅凭这两个数字无法判断差额的原因。

在工作台的「工程中心 → 指标口径」可以查看示例指标的定义、粒度与依赖。任务完成后，在「采用的口径与证据」核对本次使用的版本、来源字段与结果哈希。以下几类信息承担不同职责。

| 信息 | 作用 | 实现位置 |
| --- | --- | --- |
| 指标与业务关系 | 定义订单、商品、支付等实体的关系及可用维度，区分成交额和支付额 | `config/metrics/`、`src/semantic.py` |
| 知识库 | 混合检索用 RRF 融合 BM25 与向量排名，可启用本地交叉编码器重排。返回前复核文件权限 | `src/backends.py`、`src/retrieval.py`、`src/vector_index.py` |
| 四层记忆 | 会话元数据提供当前环境，个人档案保存偏好，摘要定位历史任务，滑动窗口保留近期对话 | `src/agentic_memory.py`、`src/memory.py` |
| 计算证据 | 保留指标定义、来源版本、查询快照和产物哈希。历史对话可帮助定位结果，引用前仍需验证 | `src/agent_runtime.py`、`src/workflows/persistence.py` |
| 报告 | HTML 内嵌交互式 SVG，Excel 可包含图表预览。报告版本与对应任务关联 | `src/reporting.py`、`src/agents.py` |

## 本地运行

以下命令适用于 Windows PowerShell。准备 Python 3.11–3.13 和 Git。先跑离线示例只需 Python 环境，启动网页还需要 Node.js 22.12+。执行模型生成的 Python 需要 Docker。

```powershell
git clone https://github.com/GaoleDai/MetricLens-MultiAgent-Analytics.git
Set-Location MetricLens-MultiAgent-Analytics
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
```

### 不配置密钥，先验证两种工作流

```powershell
.\.venv\Scripts\python.exe scripts/eval_workflows.py --variant legacy --max-cases 5
.\.venv\Scripts\python.exe scripts/eval_workflows.py --variant dag --max-cases 5
```

脚本在隔离目录生成一列金额 `10, 20, 30, 50, 90`。它用预设模型响应驱动真实工具，把登记的均值、总和、非空计数、中位数和样本标准差与 Python 标准库计算值逐项比对。运行记录保存在 `.runtime/workflow-evaluations/`。

| 公开版本 `a42f95d` 的本地验证 | 结果 | 覆盖范围 |
| --- | ---: | --- |
| 默认路径 `legacy` | 5 / 5 | 工具调用、指标登记、数值核对 |
| 可选路径 `dag` | 5 / 5 | 同一组输入，增加计划提交与校验节点 |
| 编排和报告版本回归 | 28 / 28 | 包括非法计划、并行隔离、定点重试、取消、源文件变更和修订失败后保留原件 |

两条路径使用同一组 5 道合成题。预设响应固定了工具选择，这些结果只能验证执行逻辑，无法衡量模型自主规划能力或实际问答准确率。要复跑第三行，执行下方命令。

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_workflow_contracts.py tests/test_workflow_execution.py tests/test_report_versions.py
```

### 启动网页工作台

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

首次安装时复制模板。已有 `.env` 时保留原文件。填写 `API_KEY`、`BASE_URL`、`MAIN_MODEL`、`ANALYST_MODEL` 和 `REPORT_MODEL`，选择支持工具调用的 OpenAI Chat Completions 兼容服务。使用文件分析可以让 `DB_ENABLED` 保持关闭。

```powershell
# Linux 直接挂载需安装 acl 包，并在支持 POSIX ACL 的文件系统上运行。
# 仅新建的输出目录在任务执行期间授权给容器用户 65534。
docker build --pull=false -t ds-analysis:local -f docker/Dockerfile docker
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

打开 `http://127.0.0.1:8000/`。新建对话，上传带有数值列 `amount` 的 CSV，依次尝试以下请求。

1. “计算 amount 的均值，只给出这个值。”
2. “把刚才的分析整理成 HTML 报告。”
3. “只把报告标题改为《订单金额分析》，保留其他内容。”

在两条报告回复下分别打开附件，即可核对原版和修订版。若任务一直排队，检查 `http://127.0.0.1:8000/api/v1/health` 和 Worker 状态。API 文档位于 `/docs`。停止服务用 `powershell -ExecutionPolicy Bypass -File scripts/stop.ps1`。

## 可选接入与运维

<details>
<summary>PostgreSQL 数据源与 Olist 示例</summary>

自备 Olist 数据集，在 `.env` 配置 `DB_ENABLED`、`DB_DATASET_DIR`、连接地址和独立的管理、只读身份。先检查目标库。

```powershell
.\.venv\Scripts\python.exe scripts/db_manage.py status
```

确认目标为可写入的示例库后，依次运行 `scripts/db_manage.py bootstrap` 和 `scripts/db_manage.py import`。这两个管理命令会修改数据库。Agent 查询使用独立只读身份，`src/database/policy.py` 检查单条 SELECT 的语法树、允许访问的表和函数。

要复现开头的排名，在「指标口径 → 组合查询」选择已交付商品成交额和已交付订单支付额，按客户州分组，按商品成交额排序。时间范围从 2017-01-01 到 2018-01-01，结束日不计入，最多返回 5 组。

</details>

<details>
<summary>飞书机器人与 MCP 客户端</summary>

飞书连接器默认关闭。启用前需要 PostgreSQL 平台账号、工作空间和可用的 Worker。在「工程中心 → 用户与空间」管理绑定。将 `config/feishu.env.example` 复制为本机 `.env.feishu`，填写应用凭据与允许的租户，在飞书应用配置长连接和消息事件。将 `FEISHU_ENABLED` 设为 `true`，完成权限配置与发布后检查并启动连接器。

```powershell
.\.venv\Scripts\python.exe -m pip install -c requirements.lock lark-oapi==1.7.3
.\scripts\feishu.ps1 -Action Check
.\scripts\feishu.ps1 -Action Start
```

私聊与群聊的授权范围分开设置。连接器核对任务和报告归属后才上传附件。链接模式、文件大小及应用权限会影响交付方式。

本地 MCP 客户端可以用 `.venv\Scripts\python.exe -m src.mcp_server` 启动 stdio 服务。`run_analysis` 返回任务 ID，客户端用 `get_analysis_task` 查询结果，执行分析仍需 Worker。

</details>

<details>
<summary>开发、部署与故障排查</summary>

- 热更新开发用 `scripts/dev.ps1`，Vite 默认监听 `127.0.0.1:5173`。也可分别运行 `python -m uvicorn src.api:app --host 127.0.0.1 --port 8000` 和 `python worker.py`，两者应使用同一虚拟环境和工作目录。
- 构建沙箱镜像后可以用 `docker compose up -d --build` 启动 API 与 Worker。先停止共用相同目录的本机服务。只有 Worker 需要访问 Docker socket。
- 单机默认使用单 Worker 模式。租约模式要求 PostgreSQL 平台元数据、PostgreSQL 检查点和共享存储。双实例接管的验证范围限于同机环境。
- `LLM_FALLBACKS` 配置备用服务。若模型已输出部分流式内容，系统停止本轮切换，避免混合两次响应。`PRICING_OVERRIDES` 用于估算费用，实际账单以供应商为准。
- `scripts/diagnose.py` 用于本地诊断。`scripts/ci.ps1` 运行后端分批测试及前端检查。前端端到端测试在 `frontend/` 下执行 `npm.cmd run test:e2e`。

</details>

<details>
<summary>检索评测、模型评审与追踪</summary>

检索评测用标注片段计算 Recall@K、MRR 与 nDCG@K。可通过 `tests/test_retrieval_evals.py` 查看固定测试集和断言。可选的 `RERANKER_MODEL_PATH` 指向本地重排模型。

显式运行 `scripts/eval_workflows.py --live` 会调用已配置的模型服务并可能产生费用。`scripts/eval_live.py --judge` 可对回答和证据的一致性做模型评审。检索命中、数值计算和答案可信度是不同的评价对象。

安装可选的 `observability` 依赖并设置 `OTEL_EXPORTER_OTLP_ENDPOINT`，可以追踪任务分派、模型调用、工具和沙箱各阶段耗时。Token 用量以供应商返回的数据为准。

</details>

## 安全边界与许可

默认面向本地使用。对外提供服务前需单独配置身份认证、工作空间权限、HTTPS 和资源配额。生成的 Python 在禁网、非 root 的 Docker 沙箱中运行。文件和数据库访问仍由应用层检查。程序能核对指标与来源，业务归因仍需结合实际情况判断。

不要提交 `.env`、`.env.feishu`、业务数据、记忆、报告或任务账本。仓库提供配置模板与合成示例。原创代码采用 MIT 许可，第三方组件与技能的许可列在 `THIRD_PARTY_NOTICES.md`。
