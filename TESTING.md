# 测试说明（TESTING）

本文记录 lab-agent 后端自动化测试的框架、运行方式、覆盖场景与**真实执行结果**，以及 2026-12-05 两个业务缺陷的修复与回归验证。

> 测试只使用内存 SQLite，不连接 `.env` 中配置的 MySQL，也不调用真实大模型 API。

## 1. 测试框架与环境

| 项 | 内容 |
| --- | --- |
| 测试框架 | pytest 9.2.0（项目虚拟环境已自带，未新增依赖） |
| 运行解释器 | `backend/.venv/bin/python`（Python 3.13.2） |
| 数据库 | SQLAlchemy 2.0 + SQLite `:memory:`（`StaticPool`，每个用例独立建表） |
| 外部依赖 | 知识库 `kb_service` 用轻量桩替换，避免加载 SentenceTransformer 模型；不使用网络 |
| 测试位置 | `backend/tests/` |

## 2. 运行命令

```bash
cd backend
.venv/bin/python -m pytest tests -v
```

只跑某一类：

```bash
.venv/bin/python -m pytest tests/test_reservation_conflict.py -v
.venv/bin/python -m pytest tests/test_confirmation.py -v
.venv/bin/python -m pytest tests/test_agent_tools.py -v
```

前端改动可用构建校验（不启动服务）：

```bash
cd frontend
npm run build
```

## 3. 测试文件

| 文件 | 用例数 | 覆盖内容 |
| --- | --- | --- |
| `tests/conftest.py` | - | 内存库、学生/管理员、开放/关闭实验室、正常/维修设备、预约数据工厂 |
| `tests/test_reservation_conflict.py` | 22 | 时间重叠、首尾相接、状态对冲突的影响、实验室关闭、设备维修、开放时间边界、参数校验、零时长预约 |
| `tests/test_reservation_flow.py` | 15 | 取消预约、管理员审核、列表权限、状态流转、管理员接口鉴权 |
| `tests/test_agent_tools.py` | 11 | Agent 工具落库边界、失败降级、越权取消、提示词约束、SSE 待确认事件 |
| `tests/test_confirmation.py` | 16 | 人工确认（HITL）：未确认、确认执行、拒绝、越权、重复确认、参数篡改、过期、确认时二次冲突校验 |

## 4. 修复前的缺陷与测试表现

修复前共 47 条用例：45 通过、0 失败、**2 条 xfail**。两条 xfail 都用 `--runxfail` 单独复核过，失败原因是业务行为不符合预期，不是测试代码报错。

### 缺陷 1：零时长预约可以落库

- 原代码：`reservation_service.create_reservation` 只判断 `data.end_time < data.start_time`。
- 表现：`10:00–10:00` 通过全部校验并写入数据库。
- 对应测试：`test_zero_length_reservation_rejected`（原 xfail，报错为 `DID NOT RAISE BusinessException`）。

### 缺陷 2：Agent 未确认就真的预约

- 原代码：`create_lab_reservation` / `cancel_lab_reservation` 工具直接调用写库服务，确认约束只写在 `SYSTEM_PROMPT` 里。
- 表现：用脚本化假模型直接发出 `create_lab_reservation` tool_call（用户话术中没有确认），预约被真实写入，`Reservation.count() == 1`。
- 对应测试：`test_no_side_effect_when_user_has_not_confirmed`（原 xfail，断言 `1 == 0` 失败）。

## 5. 修复方案与涉及文件

### 5.1 零时长预约

- `app/services/reservation_service.py`：校验改为 `end_time <= start_time`，错误文案统一为“预约的结束时间必须晚于开始时间”。
- 同时把校验逻辑抽成只读的 `validate_reservation()`，创建与待确认操作共用同一套规则，避免两处规则漂移。
- `create_reservation()` 在写入后返回预约对象，供确认流程记录 `executed_reservation_id`。

### 5.2 人工确认（HITL）

核心原则：**模型只能“提议”，不能“执行”**。确认由独立的用户操作接口触发，不经过模型。

新增 `pending_actions` 表（`app/models/pending_action.py`）：

| 字段 | 说明 |
| --- | --- |
| `user_id` | 发起人，确认时校验归属 |
| `action_type` | `create_reservation` / `cancel_reservation` |
| `payload` | 规范化 JSON（字段排序、紧凑分隔符） |
| `payload_hash` | payload 的 SHA-256，确认前用 `hmac.compare_digest` 比对 |
| `summary` | 给用户复述的确认摘要 |
| `status` | 0 待确认、1 已执行、2 已拒绝、3 被替代、4 已过期、5 执行失败 |
| `expires_at` | 默认 10 分钟有效期 |
| `executed_reservation_id` | 执行成功后关联的预约 ID |

新增 `app/services/confirmation_service.py`：

1. `create_pending_action()`：只落待确认记录，同一用户同类型的旧待确认记录标记为“被替代”，防止多个卡片互相覆盖。
2. `confirm_pending_action()`：
   - 记录存在 → 属于当前用户（否则 403）→ `payload` 与哈希一致（否则 400）→ 状态为待确认 → 未过期；
   - 用带 `status=0` 条件的 `UPDATE` 抢占记录，重复/并发确认只有一次能成功；
   - 使用数据库里保存的 `payload` 重新执行 `validate_reservation` 与 `create_reservation`，等待期间时段被占用则标记为“执行失败”并报错；
   - 执行异常时回写状态 5，不会留下半成品预约。
3. `reject_pending_action()`：标记拒绝，任何预约表都不写。

改造 `app/services/agent_tools.py`：

- `create_lab_reservation`：先用 `validate_reservation` 做参数/冲突/开放时间校验，再生成待确认操作；返回 `ok=true, needs_confirmation=true, pending_id, summary, expires_at`，不再落预约表。
- `cancel_lab_reservation`：先用新增的 `get_cancellable_reservation`（只读校验归属与状态）校验，再生成待确认的取消操作，不再直接取消。
- 工具 schema 不包含 `confirmed` 之类的“授权参数”，模型传了也不会生效（额外参数会被 schema 拒绝，或仍只生成待确认记录）。

改造 `app/services/agent_service.py`：

- System Prompt 说明写工具只会生成待确认操作，模型必须提示用户去确认卡片确认，不得声称“已提交/已取消”，且“无法代替用户确认”。
- SSE 增加 `pending_action` 事件（`_pending_action_event`），把 `pending_id`、摘要与过期时间推给前端。

新增接口（`app/api/reservation.py`）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/reservation/pending/{pending_id}/confirm` | 登录用户确认，后端校验后执行 |
| POST | `/api/reservation/pending/{pending_id}/reject` | 登录用户拒绝，不执行 |

两个接口都**不接受预约参数**，身份只来自 JWT；执行时使用数据库中的 payload。

前端（`frontend/src/views/AIChat.vue`、`frontend/src/api/reservation.js`）：收到 `pending_action` 事件后渲染确认卡片，用户点击“确认提交/取消”才调用上述接口；确认前不产生任何预约。

`app/main.py` 与 `scripts/seed_demo.py` 注册新模型，启动时由 `Base.metadata.create_all` 自动创建新表（只新增表，不改动已有表结构，无需迁移）。

## 6. 修复后的真实结果

```
cd backend && .venv/bin/python -m pytest tests -q

64 passed in 1.36s
```

| 指标 | 修复前 | 修复后 |
| --- | --- | --- |
| 用例总数 | 47 | 64 |
| 通过 | 45 | 64 |
| 失败 | 0 | 0 |
| 预期失败（xfail） | 2 | 0 |
| 耗时 | 1.54s | 1.36s |

前端：`npm run build` 构建成功（Vite，`AIChat` 产物正常生成）。

## 7. 新增与调整的测试

### 7.1 新增 `tests/test_confirmation.py`（16 条）

| # | 场景 | 断言要点 | 结果 |
| --- | --- | --- | --- |
| 1 | 只生成待确认操作 | `pending.status=0`，预约数 0 | 通过 |
| 2 | 确认后执行 | 预约落库、`executed_reservation_id` 正确、状态 1 | 通过 |
| 3 | 工具 → 确认 → 落库 全链路 | 工具调用后预约数为 0，确认后为 1 | 通过 |
| 4 | 用户拒绝 | 状态 2，预约数 0；拒绝后再确认被拒绝 | 通过 |
| 5 | 重复拒绝 | 第二次拒绝报“不能重复操作” | 通过 |
| 6 | 其他用户确认 | 403，记录仍待确认，预约数 0 | 通过 |
| 7 | 其他用户拒绝 | 403，记录仍待确认 | 通过 |
| 8 | 重复确认 | 第二次报“不能重复确认”，预约只落 1 条 | 通过 |
| 9 | 篡改 payload | 哈希校验失败（code=400），不落库，状态仍 0 | 通过 |
| 10 | 过期确认 | 报“已过期”，状态 4，不落库 | 通过 |
| 11 | 确认时二次冲突校验 | 等待期间时段被占，确认失败，状态 5 | 通过 |
| 12 | 新操作替代旧操作 | 旧记录状态 3，确认旧记录报“已失效” | 通过 |
| 13 | 确认取消预约 | 确认前预约仍有效，确认后 `status=3` | 通过 |
| 14 | 拒绝取消预约 | 预约保持待审核 | 通过 |
| 15 | 模型自带 `confirmed=True` | 工具 schema 拒绝/无副作用，预约数 0 | 通过 |
| 16 | 确认接口身份来源 | 他人确认 403；本人确认成功，返回 `reservation_id` | 通过 |

### 7.2 调整的既有测试

| 测试 | 调整原因 | 调整后断言 |
| --- | --- | --- |
| `test_zero_length_reservation_rejected` | 缺陷已修复 | 移除 xfail，断言“必须晚于开始时间”且不落库 |
| `test_end_before_start_rejected` | 校验文案统一 | 断言新文案“预约的结束时间必须晚于开始时间” |
| `test_no_side_effect_when_user_has_not_confirmed` | 缺陷已修复 | 移除 xfail，预约数 0，且生成 1 条待确认记录 |
| `test_create_reservation_tool_creates_pending_action` | 工具不再直接写预约 | 预约数 0、待确认记录 1、备注进入 payload |
| `test_create_reservation_tool_returns_error_instead_of_raising` | 冲突场景改为预置真实预约 | 返回 `ok=false`，不新增预约或待确认 |
| `test_cancel_reservation_tool_creates_pending_action` | 工具不再直接取消 | 预约仍为待审核，生成取消待确认记录 |
| `test_system_prompt_describes_backend_confirmation` | 确认机制改为后端强制 | 断言提示词包含“待确认操作”“确认卡片”“无法代替用户确认” |

> 未删除或跳过任何测试，断言只随行为变更同步调整，且没有放宽安全相关断言。

## 8. 安全边界与验证方式

| 风险 | 后端约束 | 验证测试 |
| --- | --- | --- |
| 模型未确认就执行 | 写工具只写 `pending_actions` | `test_no_side_effect_when_user_has_not_confirmed`、`test_pending_action_alone_creates_no_reservation` |
| 模型伪造“已确认” | 工具无 `confirmed` 参数；确认只走独立接口 | `test_tool_cannot_be_bypassed_with_confirmed_argument` |
| 他人确认我的操作 | 校验 `pending.user_id == current_user.id`，否则 403 | `test_other_user_cannot_confirm`、`test_other_user_cannot_reject`、`test_confirm_endpoint_uses_authenticated_user` |
| 重复点击确认 | 条件 `UPDATE ... WHERE status=0` 抢占 | `test_confirm_twice_executes_only_once` |
| 修改待确认参数 | `payload_hash` 常量时间比对；确认接口不收参数；执行时用库内 payload | `test_tampered_payload_fails_integrity_check` |
| 过期记录被确认 | `expires_at` 校验并写状态 4 | `test_expired_pending_cannot_be_confirmed` |
| 等待期间时段被抢 | 确认时重新跑完整预约校验 | `test_confirm_rechecks_conflict` |
| 旧卡片误确认 | 新同类操作把旧记录置为“被替代” | `test_new_pending_supersedes_previous` |

## 9. 仍未覆盖的风险与限制

- **未做并发压力测试**：条件 UPDATE 的抢占在 SQLite 单测中只能验证逻辑，MySQL 下的真实并发仍需压测确认。
- **未启动 HTTP 服务做端到端测试**：`app/main.py` 导入即建表并连接真实数据库，本轮确认接口通过直接调用路由函数验证；未覆盖 CORS、网关与 SSE 实际传输。
- **未验证真实大模型的服从性**：模型仍可能在文字上误报“已提交”，但后端不会因此落库；前端卡片会展示真实状态。
- **直接调用 `POST /api/reservation` 仍可创建预约**：这是原有的学生手工预约入口，属于用户本人主动操作，不在 Agent 确认机制的范围内；如果要求“所有预约都必须经过确认”，需要把该接口也改成待确认流程。
- 待确认记录没有定时清理任务，过期记录只在被确认时才更新为“已过期”，表中可能积累历史行。
- 未覆盖文件上传、用户管理、知识库 RAG 质量、`expire_pending_reservations` 定时任务。
- 真实 MySQL 严格模式、字符集与索引行为未在测试中验证。
