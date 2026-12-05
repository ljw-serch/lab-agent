# 测试缺陷修复记录（2026-12-05）

本文记录自动化测试发现的两个真实业务缺陷：原因、修复设计、测试验证与后续建议。所有结论均以仓库中的实际代码与测试结果为准。

- 修复前：47 条用例，45 通过、0 失败、2 条 xfail
- 修复后：64 条用例，64 通过、0 失败、0 xfail
- 运行命令：`cd backend && .venv/bin/python -m pytest tests -q`

---

## 一、零时长预约可以落库

### 1.1 原始表现

测试 `test_zero_length_reservation_rejected`（原 xfail）：

```text
with pytest.raises(BusinessException):
E   Failed: DID NOT RAISE BusinessException
```

用户提交 `start_time = "10:00"`、`end_time = "10:00"` 的预约时，接口返回成功，记录被写入 `reservations` 表。

### 1.2 根本原因

`app/services/reservation_service.py` 只做了“结束时间不能早于开始时间”的判断：

```python
if data.end_time < data.start_time:
    raise BusinessException(message="预约的结束时间不能小于开始时间")
```

`end_time == start_time` 不满足 `<`，因此零时长区间一路通过，最终落库。冲突判断使用的是半开区间（严格不等号），零时长记录实际上永远不会和其他预约冲突，属于“写进去但不占时间”的脏数据。

### 1.3 修复方案

1. 判断改为严格大于：

```python
if data.end_time <= data.start_time:
    raise BusinessException(message="预约的结束时间必须晚于开始时间")
```

2. 把整段校验抽成只读的 `validate_reservation()`，`create_reservation()` 只负责写入。这样“生成待确认操作”和“用户确认后真正执行”共用同一套校验，不会出现两处规则不一致。
3. `create_reservation()` 返回新建的预约对象，供确认流程记录 `executed_reservation_id`。

### 1.4 涉及文件

| 文件 | 改动 |
| --- | --- |
| `backend/app/services/reservation_service.py` | `<=` 校验；抽出 `validate_reservation`；`create_reservation` 返回预约对象 |
| `backend/tests/test_reservation_conflict.py` | 移除零时长用例的 xfail，增加文案断言；更新原“结束早于开始”的文案断言 |
| `backend/tests/test_reservation_flow.py` | 无行为变更，全部原用例保持通过 |

### 1.5 验证

- `test_zero_length_reservation_rejected`：`10:00–10:00` 被拒绝，预约数保持 0。
- 原有正常预约、时间重叠、首尾相接、开放时间边界等 21 条用例全部通过。

---

## 二、Agent 未确认就真正执行预约

### 2.1 原始表现

测试 `test_no_side_effect_when_user_has_not_confirmed`（原 xfail）用脚本化假模型直接发出 `create_lab_reservation` 的 tool_call，用户话术中没有任何确认：

```text
assert db.query(Reservation).count() == 0
E   assert 1 == 0
```

即：确认约束只存在于 `SYSTEM_PROMPT` 的文字里，模型一旦“不听话”或被提示词注入，预约会真实落库。

### 2.2 根本原因

- 写工具 `create_lab_reservation` / `cancel_lab_reservation` 直接调用 `reservation_service` 落库/改状态；
- 后端没有“待确认操作”这一状态，也没有独立的确认入口；
- 确认完全依赖模型对提示词的理解，服务端没有可校验的授权依据；
- 让模型额外传 `confirmed=True` 之类的参数并不能解决问题——同一个模型既能发预约 tool_call，也能发 `confirmed=True`，等于自己给自己授权。

### 2.3 设计目标

1. 未确认时只能产生“待确认操作”，绝不写预约表；
2. 确认动作必须由**用户本人通过独立接口**触发，模型无法代替；
3. 确认时校验身份、归属、参数完整性、状态与有效期；
4. 拒绝、取消、过期、重复确认都不能执行；
5. 不信任模型传入的任何“已确认”参数；
6. 防篡改、防重复执行、防确认时条件已变化。

### 2.4 方案选型

| 方案 | 结论 | 原因 |
| --- | --- | --- |
| 让模型传 `confirmed=True` 才写库 | 否决 | 模型可自行传，等于没有校验 |
| 新增 `confirm_pending_action` 工具让模型调用 | 否决 | 模型可自行调用，无法证明用户确认过 |
| 在对话文本里检测“确认”关键词 | 未采用 | 身份与意图可伪造、无法绑定到具体操作，容易误确认 |
| `pending_actions` + 用户确认接口（采用） | 采用 | 确认由登录用户的独立 HTTP 操作触发，服务端可完整校验，不经过模型 |

### 2.5 最终设计

**数据模型**：新增 `pending_actions` 表（`backend/app/models/pending_action.py`）

| 字段 | 说明 |
| --- | --- |
| `id` | 主键，即前端确认卡片携带的 `pending_id` |
| `user_id` | 发起人，确认时校验归属 |
| `action_type` | `create_reservation` / `cancel_reservation` |
| `payload` | 规范化 JSON（`sort_keys=True`、紧凑分隔符） |
| `payload_hash` | payload 的 SHA-256 |
| `summary` | 给用户复述的确认摘要 |
| `status` | 0 待确认、1 已执行、2 已拒绝、3 被替代、4 已过期、5 执行失败 |
| `expires_at` | 默认 10 分钟有效期 |
| `executed_reservation_id` | 执行成功后关联的预约 ID |

**写工具行为**（`backend/app/services/agent_tools.py`）

- `create_lab_reservation`：调用 `validate_reservation` 做参数、冲突、实验室/设备状态校验 → `confirmation_service.create_pending_action` → 返回
  `{"ok": true, "needs_confirmation": true, "pending_id": ..., "summary": ..., "expires_at": ...}`。
  校验不通过时仍返回 `{"ok": false, "error": ...}`，不产生待确认记录。
- `cancel_lab_reservation`：调用新增的 `get_cancellable_reservation`（只读校验存在性、归属、状态）→ 生成取消待确认操作。
- 两个工具的 schema 都没有 `confirmed` 参数；模型额外传入会被 schema 拒绝，或仍然只生成待确认记录，不会直接执行。

**确认服务**（`backend/app/services/confirmation_service.py`）

`confirm_pending_action()` 的执行顺序：

1. 记录存在，否则 404；
2. `pending.user_id == current_user.id`，否则 403；
3. `payload` 与 `payload_hash` 使用 `hmac.compare_digest` 比对，不一致返回 400；
4. `status` 必须为 0；已执行/已拒绝/已失效分别返回明确错误；
5. `expires_at` 未过期，否则写状态 4；
6. 带 `status=0` 条件的 `UPDATE` 抢占记录，`rowcount != 1` 视为重复确认；
7. 用**数据库里保存的 payload** 重新执行 `validate_reservation` + `create_reservation`（或取消的只读校验 + 取消）；
8. 执行异常时把状态回写为 5 并抛出，不会留下半成品预约；
9. 成功后记录 `executed_reservation_id`。

`reject_pending_action()` 只把状态改为 2，不触碰预约表；重复拒绝、已执行后再拒绝都会被拒绝。

**接口**（`backend/app/api/reservation.py`）

| 方法 | 路径 | 身份 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/reservation/pending/{pending_id}/confirm` | JWT 用户 | 校验后执行 |
| POST | `/api/reservation/pending/{pending_id}/reject` | JWT 用户 | 拒绝，不执行 |

两个接口都没有请求体参数；预约参数只来自库内 payload，客户端无法通过改参数绕过。

**Agent 提示词与 SSE**（`backend/app/services/agent_service.py`）

- 提示词明确：写工具只生成待确认操作，模型必须提示用户到确认卡片确认，不能声称“已提交/已取消”，不能代替用户确认；
- 工具执行结束后，若输出包含 `needs_confirmation=true`，额外推送
  `{"type": "pending_action", "pending": {id, action_type, summary, expires_at}}`。

**前端**（`frontend/src/views/AIChat.vue`、`frontend/src/api/reservation.js`）

- 收到 `pending_action` 事件后渲染待确认卡片（摘要、有效期、确认/取消按钮）；
- 点击按钮调用 confirm/reject 接口，成功后展示结果，失败时保留卡片允许重试；
- 未点击确认前，后端不会产生任何预约变更。

**建表**：`app/main.py` 与 `scripts/seed_demo.py` 注册 `PendingAction`，由启动时的 `Base.metadata.create_all` 自动创建新表。只新增表，不修改已有表结构，因此不需要数据迁移。

### 2.6 涉及文件

| 文件 | 改动 |
| --- | --- |
| `backend/app/models/pending_action.py` | 新增待确认操作模型 |
| `backend/app/services/confirmation_service.py` | 新增确认服务（创建/确认/拒绝、哈希校验、抢占、二次校验） |
| `backend/app/services/reservation_service.py` | 抽出 `validate_reservation`、`get_cancellable_reservation` |
| `backend/app/services/agent_tools.py` | 写工具改为生成待确认操作 |
| `backend/app/services/agent_service.py` | 提示词更新、`pending_action` SSE 事件 |
| `backend/app/api/reservation.py` | 新增确认/拒绝接口 |
| `backend/app/main.py`、`backend/scripts/seed_demo.py` | 注册新模型 |
| `frontend/src/api/reservation.js`、`frontend/src/views/AIChat.vue` | 确认卡片与接口调用 |
| `backend/tests/test_confirmation.py` | 新增 16 条 HITL 测试 |
| `backend/tests/test_agent_tools.py` | 写工具与提示词断言同步更新 |
| `docs/TESTING.md`、`docs/README.md`、`docs/接口文档.md` | 文档同步 |

### 2.7 测试验证

| 风险 | 测试 | 结果 |
| --- | --- | --- |
| 未确认不落库 | `test_pending_action_alone_creates_no_reservation`、`test_no_side_effect_when_user_has_not_confirmed` | 通过 |
| 确认后正常落库 | `test_confirm_creates_reservation`、`test_confirm_end_to_end_through_agent_tool` | 通过 |
| 用户拒绝不落库 | `test_reject_prevents_reservation` | 通过 |
| 他人不能确认 | `test_other_user_cannot_confirm`、`test_other_user_cannot_reject`、`test_confirm_endpoint_uses_authenticated_user` | 通过 |
| 确认后不能重复执行 | `test_confirm_twice_executes_only_once` | 通过 |
| 修改参数不能绕过 | `test_tampered_payload_fails_integrity_check` | 通过 |
| 过期不能确认 | `test_expired_pending_cannot_be_confirmed` | 通过 |
| 确认时重新校验冲突 | `test_confirm_rechecks_conflict` | 通过 |
| 旧操作被替代 | `test_new_pending_supersedes_previous` | 通过 |
| 模型自带 `confirmed=True` 无效 | `test_tool_cannot_be_bypassed_with_confirmed_argument` | 通过 |
| 取消预约同样需要确认 | `test_confirm_cancel_pending_action_cancels_reservation`、`test_reject_cancel_pending_keeps_reservation` | 通过 |

全量结果：

```text
cd backend && .venv/bin/python -m pytest tests -q
64 passed in 1.36s
```

前端 `npm run build` 构建成功。

---

## 三、后续建议

1. **定时清理待确认记录**：目前过期记录只有被确认时才写状态 4，建议增加与 `expire_pending_reservations` 类似的扫描任务。
2. **补 HTTP 层端到端测试**：用 TestClient + 依赖覆盖，验证 401/403、SSE 与确认接口的真实传输行为。
3. **MySQL 并发压测**：条件 UPDATE 抢占逻辑在 SQLite 单测下只能验证语义，建议在 MySQL 上验证两个并发确认请求只产生一条预约。
4. **审计日志**：记录 `pending_id`、用户、确认时间、执行结果，便于追溯“谁在什么时候确认了什么”。
5. **统一入口**：如果产品要求所有预约都必须经过确认，`POST /api/reservation` 手工预约入口也应改造成待确认流程；当前它仍是学生主动提交的原有功能。
6. **卡片恢复**：页面刷新后前端不保留确认卡片，可增加 `GET /api/reservation/pending` 列表接口并在页面加载时恢复。
7. **参数化有效期**：把 10 分钟 TTL 放到配置中，按业务调整。
