# WeekendTripAgent

## 项目简介

WeekendTripAgent 是一个面向学生周末短途旅行场景的 Agentic AI 旅行规划系统，用于根据用户预算、出发地、天数和偏好生成可追溯、可校验的国内短途旅行方案。

本项目使用课程模拟旅游数据，主要用于展示 Agent 工作流、RAG 检索、工具调用、历史记忆和日志可观测能力，不代表实时旅游价格、景区开放状态、天气或交通情况。

## 方向

方向一：Agentic AI 原生开发

## 技术栈

- AI IDE: Trae CN
- LLM: DeepSeek API
- LLM 调用方式: OpenAI-compatible API
- 框架: LangGraph
- Web Demo: Streamlit
- RAG: Chroma + Markdown 知识库 + 关键词兜底
- 数据存储: SQLite
- Mock 数据: JSON
- 测试: pytest
- 容器: Docker（当前主要为本地运行，Docker 作为后续部署方向）

## 目录结构

```text
cs599-project/
├── docs/                    # 项目文档
│   ├── CS599_大作业报告.pdf   # 最终提交的报告（PDF）
│   ├── architecture.md       # 详细架构说明
│   └── env.example           # 环境变量示例，不包含真实 API Key
├── src/                      # 项目源代码
│   ├── app.py                # Streamlit 页面入口
│   ├── config.py             # 环境变量、路径、模型和 Mock 模式配置
│   ├── requirements.txt      # Python 依赖
│   ├── agent/                # LangGraph Agent 工作流
│   ├── rag/                  # RAG 建库、embedding 和检索逻辑
│   ├── tools/                # 偏好提取、预算、路线、冲突、历史工具
│   ├── db/                   # SQLite 数据库封装
│   ├── data/                 # 课程模拟知识库与 mock 数据
│   └── tests/                # pytest 测试用例
├── README.md                 # 项目入口说明
├── .gitignore                # 排除环境变量、缓存、数据库、Chroma 索引等文件
└── LICENSE                   # 开源协议
```

### src/ 下各模块职责

- `src/app.py`: Streamlit Web Demo 入口，负责用户输入、行程结果、RAG 来源、工具结果和 Agent 日志展示。
- `src/config.py`: 统一读取环境变量和项目路径，避免在代码中硬编码 API Key。
- `src/agent/graph.py`: 构建 LangGraph 状态机，定义旅行规划的节点顺序。
- `src/agent/nodes.py`: 实现偏好提取、RAG 检索、行程生成、预算检查、路线检查、冲突检查、历史保存和最终输出节点。
- `src/agent/state.py`: 定义 `AgentState`，用于在多个节点之间传递上下文。
- `src/agent/prompts.py`: 保存提示词模板和模型调用相关文本。
- `src/rag/build_index.py`: 读取 Markdown 旅游知识库并构建 Chroma 索引。
- `src/rag/embeddings.py`: 封装 embedding 配置和向量化逻辑。
- `src/rag/retriever.py`: 提供 RAG 检索能力，并在向量检索不可用时使用关键词兜底。
- `src/tools/preference_tools.py`: 从用户自然语言需求中提取结构化偏好。
- `src/tools/budget_tools.py`: 根据行程和预算估算费用并判断是否超预算。
- `src/tools/route_tools.py`: 基于 mock 路线数据估算交通方式、时间和费用。
- `src/tools/conflict_tools.py`: 检查预算超出、路线过长、节奏过紧等问题。
- `src/tools/history_tools.py`: 保存和读取用户历史行程。
- `src/tools/data_loader.py`: 统一加载 JSON mock 数据。
- `src/db/database.py`: 封装 SQLite 表初始化、行程保存和历史查询。
- `src/tests/`: 保存 RAG、偏好提取、预算、路线、冲突检查、历史保存和典型 Agent 用例测试。

## 环境搭建

### 1. 依赖安装

建议使用 Python 3.10+。

```powershell
cd C:\Users\zeng\Downloads\学生旅游agent\cs599-project
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r src\requirements.txt
```

如果已经有课程虚拟环境，也可以直接在该环境中安装依赖：

```powershell
cd C:\Users\zeng\Downloads\学生旅游agent\cs599-project
pip install -r src\requirements.txt
```

### 2. 环境变量配置

不要在代码中硬编码 API Key，也不要把真实 `.env` 文件提交到 GitHub。

推荐在系统环境变量中配置：

```powershell
$env:DEEPSEEK_API_KEY="your_deepseek_api_key_here"
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
$env:DEEPSEEK_MODEL="deepseek-chat"
```

也可以复制示例文件到项目根目录：

```powershell
Copy-Item docs\env.example .env
```

然后在 `.env` 中填写：

```text
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
MOCK_MODE=false
CHROMA_DIR=src/data/chroma_db
DATABASE_PATH=src/data/app.db
EMBEDDING_PROVIDER=chroma
```

说明：

- `.env` 已被 `.gitignore` 排除，不能提交真实密钥。
- 如果没有检测到 `DEEPSEEK_API_KEY`，系统会进入 Mock 模式。
- 如果设置 `MOCK_MODE=true`，即使存在 API Key，也会强制使用 Mock 模式。

### 3. 启动步骤

构建或更新 RAG 索引：

```powershell
python -m src.rag.build_index
```

启动 Streamlit Demo：

```powershell
python -m streamlit run src/app.py
```

浏览器通常会打开：

```text
http://localhost:8501
```

运行测试：

```powershell
python -m pytest src/tests
```

## 项目状态

- [x] Proposal
- [x] MVP
- [x] Final

## 注意事项

- `src/data/travel_knowledge/` 中的旅游知识库为课程模拟数据。
- `src/data/mock_data/` 中的路线、景点和费用数据用于 Demo，不代表真实世界信息。
- `src/data/app.db` 和 `src/data/chroma_db/` 是本地运行产物，已被 `.gitignore` 排除。
- 当前项目主要用于 CS599 课程大作业展示，不是商业级旅游产品。
