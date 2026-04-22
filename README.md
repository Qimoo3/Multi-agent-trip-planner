# LangGraph 智能旅行助手

基于 **LangGraph + MCP（Model Context Protocol）** 架构构建的智能旅行规划助手。集成高德地图 MCP 服务与多智能体协作工作流，提供个性化、可执行的多日旅行计划生成。

---

## 功能特点

- **AI 驱动的旅行规划**：基于 LangGraph 编排多智能体工作流，智能生成详细的多日旅程
- **多智能体协作**：景点、天气、酒店三个子 Agent 并行工作，主 Agent 统一整合输出结构化行程
- **高德地图集成**：通过 MCP 协议接入高德地图服务，支持景点搜索、路线规划、天气查询
- **实时信息获取**：Agent 自动调用 MCP 工具，获取实时 POI、路线和天气信息
- **现代化前端**：Vue 3 + TypeScript + Vite，响应式设计，流畅的用户体验
- **完整功能覆盖**：住宿推荐、交通规划、餐饮安排、景点游览时间、预算估算、PDF 导出

---

## 技术栈

### 后端
- **框架**：FastAPI
- **智能体编排**：LangGraph + LangChain
- **MCP 工具**：fastmcp / amap-mcp-server（高德地图）
- **LLM**：支持 OpenAI、DeepSeek 等多种大模型提供商
- **数据校验**：Pydantic v2
- **日志**：Loguru

### 前端
- **框架**：Vue 3 + TypeScript
- **构建工具**：Vite
- **UI 组件库**：Ant Design Vue
- **地图服务**：高德地图 JavaScript API（@amap/amap-jsapi-loader）
- **HTTP 客户端**：Axios
- **导出**：html2canvas + jspdf（行程导出为 PDF）

---

## 项目结构

```
Langgraph-Trip-planner/
├── backend_langgraph/          # 后端服务
│   ├── app/
│   │   ├── agents/            # LangGraph Agent 实现
│   │   │   └── trip_planner_agent.py
│   │   ├── api/               # FastAPI 路由与中间件
│   │   │   ├── main.py
│   │   │   └── routes/
│   │   │       ├── trip.py
│   │   │       ├── poi.py
│   │   │       └── map.py
│   │   ├── models/            # Pydantic 数据模型
│   │   │   └── schemas.py
│   │   ├── services/          # 业务服务层
│   │   │   ├── amap_service.py
│   │   │   ├── llm_service.py
│   │   │   ├── mcp_service.py
│   │   │   └── unsplash_service.py
│   │   └── config.py          # 配置管理
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py
└── frontend_v2/                # 前端应用
    ├── src/
    │   ├── views/             # 页面视图
    │   │   ├── Home.vue
    │   │   └── Result.vue
    │   ├── services/          # API 服务
    │   ├── types/             # TypeScript 类型
    │   └── App.vue
    ├── package.json
    ├── vite.config.ts
    └── .env.example
```

---

## 快速开始

### 前提条件

- Python 3.10+
- Node.js 18+
- 高德地图 API 密钥（Web 服务 API + Web 端 JS API）
- 大模型 API 密钥（OpenAI / DeepSeek 等）

### 后端安装与启动

1. 进入后端目录

```bash
cd backend_langgraph
```

2. 创建虚拟环境

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

3. 安装依赖

```bash
pip install -r requirements.txt
```

4. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的 API 密钥
```

5. 启动后端服务

```bash
python run.py
```

服务默认运行在 `http://localhost:8000`。

### 前端安装与启动

1. 进入前端目录

```bash
cd frontend_v2
```

2. 安装依赖

```bash
npm install
```

3. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入后端地址和高德地图 Web JS Key
```

4. 启动开发服务器

```bash
npm run dev
```

打开浏览器访问 `http://localhost:5173`。

---

## 使用指南

1. 在首页填写旅行信息：
   - 目的地城市
   - 旅行日期与天数
   - 交通方式偏好
   - 住宿偏好
   - 旅行风格标签
   - 额外自定义需求

2. 点击「生成旅行计划」按钮

3. 系统将：
   - 通过 LangGraph 工作流并行调用景点、天气、酒店子 Agent
   - 各子 Agent 通过 MCP 工具调用高德地图服务获取实时数据
   - 主 Agent 整合所有信息，输出结构化 JSON 行程

4. 查看结果页：
   - 每日详细行程与时间安排
   - 景点信息、地图标记与图片
   - 交通路线与预估费用
   - 天气预报与穿衣建议
   - 餐饮与住宿推荐
   - 支持导出为 PDF

---

## API 文档

启动后端服务后，可通过以下地址查看自动生成的 API 文档：

- **Swagger UI**：`http://localhost:8000/docs`
- **ReDoc**：`http://localhost:8000/redoc`

### 主要接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/trip/plan` | 生成旅行计划 |
| GET  | `/api/poi/search` | 搜索兴趣点（POI） |
| GET  | `/api/map/weather` | 查询城市天气 |
| POST | `/api/map/route` | 规划出行路线 |

### 健康检查

- `GET /health` - 服务健康状态

---

## 核心架构

### LangGraph 多智能体工作流

```text
start
  │
  ▼
[attraction_agent] ─┐
[weather_agent] ────┼─► [planner_agent] ──► end
[hotel_agent] ──────┘
```

- **attraction_agent**：调用高德地图 MCP 工具搜索景点 POI
- **weather_agent**：查询旅行期间的天气预报
- **hotel_agent**：检索并推荐合适住宿
- **planner_agent**：整合三位子 Agent 的输出，生成结构化行程 JSON

---

## 环境变量说明

### 后端 `.env`

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `LLM_MODEL_ID` | 大模型名称 | `gpt-4o` |
| `LLM_API_KEY` | 大模型 API 密钥 | `sk-...` |
| `LLM_BASE_URL` | 大模型服务地址 | `https://api.openai.com/v1` |
| `AMAP_API_KEY` | 高德地图 Web 服务 Key | `your_amap_key` |
| `UNSPLASH_ACCESS_KEY` | Unsplash Access Key（景点图片） | 可选 |
| `HOST` / `PORT` | 服务监听地址与端口 | `0.0.0.0` / `8000` |
| `CORS_ORIGINS` | 允许的跨域来源 | `http://localhost:5173` |

### 前端 `.env`

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `VITE_API_BASE_URL` | 后端 API 地址 | `http://localhost:8000` |
| `VITE_AMAP_WEB_KEY` | 高德地图 Web API Key | 可选 |
| `VITE_AMAP_WEB_JS_KEY` | 高德地图 Web JS API Key | 必填 |

> 前端 `.env` 中 `VITE_AMAP_WEB_JS_KEY` 为必填项，用于页面中加载高德地图 JS API。

---

## 许可证

CC BY-NC-SA 4.0

---

## 致谢

- [LangGraph](https://github.com/langchain-ai/langgraph) - 智能体工作流编排框架
- [LangChain](https://github.com/langchain-ai/langchain) - LLM 应用开发框架
- [Model Context Protocol](https://modelcontextprotocol.io/) - MCP 协议规范
- [高德地图开放平台](https://lbs.amap.com/) - 地图与位置服务
- [Unsplash](https://unsplash.com/developers) - 高质量图片 API
