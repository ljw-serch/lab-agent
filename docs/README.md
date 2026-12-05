# 智能实验室预约系统（Lab Agent）

一个面向高校实验室场景的预约与管理平台。分为**学生端**与**管理员端**，并在传统 CRUD 之上接入了 **RAG 知识库问答** 与 **LangGraph Tool-Calling Agent**，用户可以直接用自然语言查询实验室、设备、规则，并在对话中确认后完成预约的落库与取消。

## 功能一览

### 学生端

| 功能 | 说明 |
| --- | --- |
| 注册 / 登录 | 注册默认角色为 `student`，JWT 无状态鉴权 |
| 实验室列表 | 按名称关键字分页浏览开放中的实验室，查看位置、容纳人数、开放时段 |
| 实验室设备 | 查看某实验室下的设备清单（型号、数量、状态） |
| 提交预约 | 可预约"实验室"或"实验室 + 设备"，系统校验日期、时段、开放时间与时段冲突 |
| 我的预约 | 按状态（待审核/已通过/已拒绝/已取消）分页查询，待审核可自行取消 |
| AI 智能助手 | SSE 流式对话，实时展示"正在检索知识库/查询实验室"等过程，逐字输出回答 |
| 个人中心 | 修改资料、上传头像、修改密码 |

### 管理员端

| 功能 | 说明 |
| --- | --- |
| 实验室管理 | 实验室的新增、编辑、删除、启停（`status`） |
| 设备管理 | 设备的新增、编辑、删除，设备与实验室绑定 |
| 预约审核 | 通过 / 拒绝学生的预约申请，状态流转 |
| 用户管理 | 用户分页查询、新增、编辑、删除（不能删除自己） |
| 首页概览 | 欢迎区、功能说明与四个管理快捷入口（审核 / 实验室 / 设备 / 用户） |

### 系统能力

- **统一响应体**：`{ code, message, data }`，配合业务异常 / HTTP 异常 / 参数校验 / 全局兜底四层异常处理器。
- **预约冲突检测**：按"实验室"或"实验室+设备"维度做时间区间重叠判断。
- **待审核超时自动取消**：后台 `asyncio` 任务每 60s 扫描一次，已过期仍未审核的预约自动置为"已取消"。
- **知识库 RAG**：`data/kb/*.md` 经 `BAAI/bge-small-zh-v1.5` 向量化后写入 Chroma，检索得分低于阈值的内容直接丢弃。
- **Agent 工具集**：8 个工具（查知识库、查开放实验室、查设备、建预约、取目标日期、取消预约、查我的预约、预约统计），并在系统提示词中强制"写操作前必须复述并等待用户确认"。
- **文件上传**：后缀白名单 + 100MB 上限 + 毫秒时间戳加随机串重命名，静态资源通过 `/uploads/**` 直接访问。

## 技术栈

| 层次 | 技术 | 版本 |
| --- | --- | --- |
| 后端框架 | FastAPI | 0.115.13 |
| ASGI 服务器 | Uvicorn | 0.34.0 |
| ORM | SQLAlchemy 2.0（`DeclarativeBase` + `Mapped`） | 2.0.41 |
| 数据库 | MySQL（PyMySQL 驱动） | PyMySQL 1.1.1 |
| 数据校验 | Pydantic v2 / pydantic-settings | 2.13.5 / 2.7.1 |
| 鉴权 | PyJWT（HS256）+ bcrypt | 2.13.0 / 5.0.0 |
| Agent | LangChain Core + LangChain OpenAI + LangGraph | 1.6.3 / 1.6.2 / 1.2.11 |
| 向量库 | Chroma（PersistentClient） | 1.5.9 |
| Embedding | sentence-transformers `BAAI/bge-small-zh-v1.5` | 6.0.1 |
| LLM 接入 | OpenAI SDK（兼容 OpenAI 协议的中转端点） | 3.37.0 |
| 前端框架 | Vue 3 + Vue Router | 3.5.42 / 5.3.1 |
| UI 组件 | Element Plus | 2.14.6 |
| HTTP | Axios | 1.20.0 |
| 构建 | Vite | 8.2.2 |
| 富文本渲染 | marked + DOMPurify（防 XSS） | 18.1.2 / 3.4.17 |

## 项目结构

```text
lab-agent/
├── backend/
│   ├── app/
│   │   ├── api/                 # 路由层（按业务域拆分，统一挂 /api 前缀）
│   │   │   ├── auth.py          # 登录 / 注册 / 登出
│   │   │   ├── user.py          # 用户信息与用户管理
│   │   │   ├── files.py         # 文件上传
│   │   │   ├── lab.py           # 实验室管理
│   │   │   ├── equipment.py     # 设备管理
│   │   │   ├── reservation.py   # 预约与审核
│   │   │   └── ai.py            # AI 对话（整包 + SSE 流式）
│   │   ├── services/            # 业务层
│   │   │   ├── auth_service.py
│   │   │   ├── user_service.py
│   │   │   ├── lab_service.py
│   │   │   ├── equipment_service.py
│   │   │   ├── reservation_service.py   # 预约、审核、超时扫描、统计
│   │   │   ├── agent_service.py         # LangGraph 工作流 + SSE 事件编排
│   │   │   ├── agent_tools.py           # Agent 可调用工具集
│   │   │   ├── ai_service.py            # 早期 OpenAI 手写 function-calling 实现
│   │   │   └── kb_service.py            # Chroma 知识库检索
│   │   ├── models/              # ORM 模型
│   │   ├── schemas/             # 请求 / 响应 Pydantic 模型
│   │   ├── common/              # 统一响应体、异常与异常处理器
│   │   ├── dependencies/        # JWT 鉴权依赖（用户 / 管理员）
│   │   ├── utils/               # JWT 编解码、密码哈希
│   │   ├── config.py            # 配置与上传限制
│   │   ├── database.py          # 引擎、Session 工厂、Base
│   │   └── main.py              # 应用装配、CORS、静态资源、生命周期
│   ├── data/
│   │   ├── kb/                  # 知识库源文件（.md）
│   │   └── chroma/              # Chroma 持久化目录
│   ├── uploads/                 # 上传文件落盘目录（由配置自动创建）
│   └── .env                     # 数据库 / JWT / LLM 配置
├── frontend/
│   ├── src/
│   │   ├── api/                 # 每个业务域一个 Axios 模块
│   │   ├── components/          # ReserveDialog 等复用组件
│   │   ├── layouts/Layout.vue   # 侧边栏 + 顶栏 + 路由出口
│   │   ├── views/               # 页面
│   │   ├── router/index.js      # 路由与登录守卫
│   │   ├── utils/               # request 拦截器、token、用户状态
│   │   └── assets/              # 全局样式、图片
│   ├── vite.config.js           # /api、/uploads 代理到 8000
│   └── package.json
├── docs/                        # 接口 / 数据库 / 系统设计文档
└── README.md
```

## 快速开始

### 前置要求

- Python **3.13**（项目虚拟环境基于 3.13.2）
- Node.js **^22.18 或 >=24.12**（见 `frontend/package.json` 的 `engines`）
- MySQL **8.x**，默认字符集 `utf8mb4`

### 1. 准备数据库

```sql
CREATE DATABASE lab_agent DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
```

表结构无需手工创建：应用启动时 `Base.metadata.create_all(bind=engine)` 会自动建表。字段设计见 [docs/数据库设计.md](docs/数据库设计.md)。

### 2. 配置后端环境变量

在 `backend/.env` 中填写（示例值请替换为自己的）：

```dotenv
# 数据库连接
DATABASE_URL=mysql+pymysql://root:<password>@127.0.0.1:3306/lab_agent

# JWT
JWT_SECRET_KEY=<随机长字符串>
JWT_EXPIRE_HOURS=24
JWT_ALGORITHM=HS256

# 大模型（OpenAI 兼容协议）
LLM_API_KEY=<api-key>
LLM_BASE_URL=https://api.agnes-ai.cn/v1
LLM_MODEL=agnes-2.5-flash
```

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | 是 | SQLAlchemy 连接串，`mysql+pymysql://用户:密码@主机:端口/库名` |
| `JWT_SECRET_KEY` | 是 | Token 签名密钥，泄露即等于所有人可伪造身份 |
| `JWT_ALGORITHM` | 否 | 默认 `HS256` |
| `JWT_EXPIRE_HOURS` | 否 | 默认 `24`，Token 有效期 |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | 是 | AI 对话与 Agent 依赖，缺失时 AI 接口报"大模型调用失败" |

### 3. 启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

pip install fastapi==0.115.13 uvicorn==0.34.0 "sqlalchemy==2.0.41" \
  PyMySQL==1.1.1 "pydantic==2.13.5" pydantic-settings==2.7.1 \
  PyJWT==2.13.0 bcrypt==5.0.0 python-multipart==0.0.32 \
  openai==3.37.0 langchain-core==1.6.3 langchain-openai==1.6.2 \
  langgraph==1.2.11 chromadb==1.5.9 sentence-transformers==6.0.1

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

启动后可访问：

- 业务接口：`http://127.0.0.1:8000/api/...`
- Swagger：`http://127.0.0.1:8000/docs`
- 健康检查：`GET http://127.0.0.1:8000/` → `{"message": "Hello FastAPI"}`

> 首次调用 AI 接口时会下载 `BAAI/bge-small-zh-v1.5` 模型（`kb_service.py` 已设置 `HF_ENDPOINT=https://hf-mirror.com`），首次耗时较长，属正常现象。

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。`vite.config.js` 已将 `/api` 与 `/uploads` 代理到 `http://127.0.0.1:8000`，并针对 `text/event-stream` 关闭了代理缓冲，SSE 可实时到达浏览器。

生产构建：`npm run build`，产物在 `frontend/dist`。

### 5. 创建第一个管理员

注册接口固定把角色写成 `student`，因此需要一条 SQL 把某个账号提权：

```sql
-- 1. 先在前端 /register 页面注册一个账号
-- 2. 再把该账号提权为管理员
UPDATE users SET role = 'admin' WHERE username = 'your_admin_name';
```

之后即可用该账号登录管理端，在"用户管理"里创建其他用户。

## 核心业务规则

### 预约状态

| 值 | 含义 | 允许的操作 |
| --- | --- | --- |
| `0` | 待审核 | 学生可取消；管理员可通过 / 拒绝 |
| `1` | 已通过 | 终态，不可再取消（当前实现） |
| `2` | 已拒绝 | 终态 |
| `3` | 已取消 | 终态；含"超时未审核"自动置位 |

### 预约创建时的校验顺序

1. 日期不得早于今天；
2. 结束时间不得早于开始时间；
3. 当天预约的开始时间不得早于当前时间；
4. 实验室必须存在且 `status = 1`；
5. 开始 / 结束时间必须落在实验室 `open_time ~ close_time` 之内；
6. 若带 `equipment_id`：设备必须存在且 `status = 1`（非维修）；
7. **时段冲突检测**：同实验室（或同设备）在 `[start_time, end_time)` 与已有"待审核 / 已通过"记录重叠时拒绝。

冲突判定条件（区间半开重叠）：

```text
Reservation.start_time < 本次.end_time  AND  Reservation.end_time > 本次.start_time
```

### 自动超时扫描

`main.py` 的 `lifespan` 启动时创建 `reservation_service.run_expire_scan()` 异步任务，关闭应用时 `task.cancel()`。任务每 60 秒扫描一次 `status = 0` 的记录：

- `date < 今天`，或
- `date == 今天 且 end_time <= 当前时刻`

则置为 `3`（已取消），避免过期预约长期占用时段。

## AI 助手说明

| 项 | 说明 |
| --- | --- |
| 对话入口 | 前端"AI 智能助手"页，仅学生端可见 |
| 接口 | `POST /api/ai/chat/stream`（SSE），另有 `POST /api/ai/chat` 整包返回版本 |
| 工作流 | LangGraph `StateGraph`：`START → agent → (tools_condition) → tools → agent → END`，`recursion_limit=10` |
| 工具 | `search_lab_docs`、`list_open_labs`、`list_lab_equipments`、`create_lab_reservation`、`get_target_date`、`cancel_lab_reservation`、`get_reservation_list`、`get_reservation_stat` |
| 安全约束 | 预约/取消工具只生成"待确认操作"；用户必须在页面确认卡片点击确认，后端校验身份、归属、参数哈希、状态与有效期后才真正执行，模型无法代替用户确认 |
| 流式事件 | `status`（思考中）、`tool_start` / `tool_end`（工具过程与 200 字预览）、`token`（逐字正文）、`done`、`error` |

> 具体端点、参数与示例见 [docs/接口文档.md](docs/接口文档.md)；架构与流程图见 [docs/系统设计.md](docs/系统设计.md)。

## 自动化测试

后端包含基于 pytest + 内存 SQLite 的自动化测试，覆盖预约冲突（时间重叠、首尾相接、不同预约状态）、零时长等参数边界、实验室关闭与设备维修、取消与审核流转、列表权限，以及 Agent 写工具与人工确认（HITL）全链路。测试不会连接 MySQL，也不会调用真实大模型接口。

```bash
cd backend
.venv/bin/python -m pytest tests -v
```

当前结果：64 条用例全部通过（0 失败、0 xfail）。原先记录的两个真实缺陷——零时长预约可落库、Agent 未确认即可落库——已在 `2026-12-05` 修复并转为正常通过用例。完整场景、修复说明与剩余风险见 [TESTING.md](../TESTING.md)，缺陷根因与设计记录见 [docs/TEST_FIXES.md](TEST_FIXES.md)。

## 常见问题

| 现象 | 排查方向 |
| --- | --- |
| 启动报 `Can't connect to MySQL server` | MySQL 未启动、`DATABASE_URL` 账号密码或端口不对 |
| 请求返回 401 / `登录已失效` | Token 过期（默认 24h）或 `JWT_SECRET_KEY` 变更 |
| 前端请求 404 | 未启动后端，或 `VITE_API_BASE_URL` 配置与代理不一致 |
| AI 回答"大模型调用失败" | `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` 无效或网络不通 |
| 首次 AI 对话卡很久 | 正在下载 embedding 模型（数百 MB） |
| 头像上传后不显示 | 检查 `backend/uploads` 是否存在、`/uploads` 代理是否生效 |
| 上传报"不支持的文件后缀" | 后缀不在 `config.py` 的 `ALLOWED_EXTENSIONS` 白名单内 |

## 已知限制

这些是当前代码的真实状态，改造前请注意：

- `users.password` 定义为 `String(50)`，而 bcrypt 哈希为 **60 字符**，在 MySQL 严格模式下可能插入失败或被截断，建议改为 `String(100)`。
- 唯一性（用户名、实验室名、同实验室设备名）只在应用层校验，数据库未加 `UNIQUE` 约束，并发下存在脏数据风险。
- 未引入 Alembic，表结构变更依赖 `create_all`（只会建表，不会迁移）。
- `/api/files/upload` 未挂鉴权依赖，匿名即可上传（仅受后缀白名单与 100MB 限制）。
- `get_current_user` 未判空：token 指向已被删除的用户时会抛 `AttributeError`，返回 500 而非 401。
- `PUT /api/user/me` 可携带 `role`、`status`，存在越权改角色/解禁的风险，建议在服务层显式剔除。
- 设备预约不会同时占用实验室（知识库文档声称"约了设备，时段内实验室也占用"，实现未覆盖）。
- 预约时间以字符串 `YYYY-MM-DD` / `HH:MM` 存储与比较，依赖前端严格补零；跨天时段（如 22:00–次日 02:00）不支持。
- 已有 pytest 基础测试（见 [TESTING.md](../TESTING.md)），但无请求日志中间件、无限流；`ai_service.py` 为早期实现，当前路由使用 `agent_service`。

## 文档索引

- [接口文档](docs/接口文档.md)：全部端点、参数、响应、SSE 协议、错误码
- [数据库设计](docs/数据库设计.md)：ER 图、表字典、DDL、索引与约束建议
- [系统设计](docs/系统设计.md)：架构、模块、关键流程、AI 子系统、非功能设计
