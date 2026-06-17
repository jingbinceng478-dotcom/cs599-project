# WeekendTripAgent 架构说明

## 总体架构

WeekendTripAgent 采用分层架构，围绕学生周末短途旅行规划场景构建 Agentic AI 工作流。系统不会直接把用户输入交给大模型生成答案，而是先抽取结构化偏好，再检索本地知识库，随后生成行程草案，并通过预算、路线和冲突检查工具进行校验。

```text
用户输入
  ↓
Streamlit 交互层
  ↓
LangGraph Agent 编排层
  ↓
RAG 检索层 + 工具调用层
  ↓
SQLite / Markdown / JSON 数据层
  ↓
页面结果展示与日志展示
```

## 分层说明

### 交互层

`src/app.py` 使用 Streamlit 实现页面入口，负责接收用户旅行需求，并展示最终行程、结构化偏好、RAG 来源、预算结果、路线估算、冲突检查和 Agent 执行日志。

### Agent 编排层

`src/agent/graph.py` 使用 LangGraph 定义工作流，主要节点包括：

- 偏好提取
- RAG 检索
- 行程生成
- 预算检查
- 路线估算
- 冲突检查
- 历史保存
- 最终输出

`src/agent/state.py` 定义 `AgentState`，用于在各节点之间传递 `user_input`、`preferences`、`rag_results`、`draft_plan`、`budget_result`、`route_result`、`conflict_result`、`final_answer` 和 `logs`。

### RAG 检索层

`src/rag/` 负责读取 `src/data/travel_knowledge/` 中的 Markdown 课程模拟旅游知识库，并构建 Chroma 索引。在线检索时，系统会返回文档片段、来源文件、章节、城市、标签和分数。如果向量检索不可用，则使用关键词检索兜底。

### 工具层

`src/tools/` 中的工具函数承担可计算判断：

- `preference_tools.py`: 提取出发地、预算、天数、偏好和节奏。
- `budget_tools.py`: 估算交通、住宿、门票和餐饮费用。
- `route_tools.py`: 基于 mock 路线数据估算交通时间和费用。
- `conflict_tools.py`: 判断预算超出、行程过满、路线过长等问题。
- `history_tools.py`: 保存和读取历史行程。
- `data_loader.py`: 加载 JSON mock 数据。

### 数据层

数据层主要包括：

- `src/data/travel_knowledge/`: Markdown 旅游知识库。
- `src/data/mock_data/`: 景点、路线和费用 profile 等 JSON 数据。
- `src/data/app.db`: SQLite 本地历史行程数据库。
- `src/data/chroma_db/`: Chroma 本地索引。

其中 `app.db` 和 `chroma_db/` 是本地运行产物，已通过 `.gitignore` 排除，不建议上传到 GitHub。

### 配置层

`src/config.py` 负责读取环境变量和默认路径。DeepSeek API Key 只从系统环境变量或本地 `.env` 文件读取，代码中不硬编码真实密钥。没有 API Key 时，系统会进入 Mock 模式，保证课堂 Demo 可以稳定运行。

## 数据流

```text
用户自然语言需求
  → AgentState.user_input
  → preferences
  → rag_results
  → draft_plan
  → budget_result / route_result / conflict_result
  → SQLite 历史保存
  → final_answer
```

这种设计的优点是每一步都有明确输入输出，便于测试、展示和排查问题。
