"""Agent 工具层：预约侧写、失败降级，以及“未经确认不得落库”的护栏检查。

说明：
- 不调用任何真实大模型接口；工具层直接调用，Agent 图用脚本化的假模型驱动。
- 工具都通过 LangChain 的 StructuredTool 暴露，用 .invoke(dict) 等价于模型发起 tool_call。
"""

from __future__ import annotations

import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.models.pending_action import PendingAction
from app.models.reservation import Reservation
from app.services import agent_service, agent_tools


def _tools(db, user) -> dict:
    return {item.name: item for item in agent_tools.build_tools(db, user)}


def test_build_tools_exposes_expected_tool_names(db, student):
    names = set(_tools(db, student))

    assert {
        "search_lab_docs",
        "list_open_labs",
        "list_lab_equipments",
        "create_lab_reservation",
        "get_target_date",
        "cancel_lab_reservation",
        "get_reservation_list",
        "get_reservation_stat",
    } == names


def test_create_reservation_tool_creates_pending_action(db, student, lab, tomorrow):
    tools = _tools(db, student)

    raw = tools["create_lab_reservation"].invoke(
        {
            "lab_id": lab.id,
            "date": tomorrow,
            "start_time": "09:00",
            "end_time": "11:00",
            "remark": "课程实验",
        }
    )
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["needs_confirmation"] is True
    assert payload["pending_id"] > 0
    assert "待确认" in payload["message"]

    # 关键：工具调用本身不得产生预约，只能产生待确认操作
    assert db.query(Reservation).count() == 0
    item = db.query(PendingAction).one()
    assert item.user_id == student.id
    assert item.action_type == "create_reservation"
    assert item.status == 0
    assert json.loads(item.payload)["remark"] == "课程实验"


def test_create_reservation_tool_returns_error_instead_of_raising(
    db, student, lab, tomorrow, add_reservation
):
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    tools = _tools(db, student)

    raw = tools["create_lab_reservation"].invoke(
        {
            "lab_id": lab.id,
            "date": tomorrow,
            "start_time": "10:00",
            "end_time": "12:00",
        }
    )
    payload = json.loads(raw)

    assert payload["ok"] is False
    assert "该时段已预约" in payload["error"]
    assert db.query(Reservation).count() == 1
    assert db.query(PendingAction).count() == 0


def test_create_reservation_tool_reports_missing_lab(db, student, tomorrow):
    tools = _tools(db, student)

    raw = tools["create_lab_reservation"].invoke(
        {
            "lab_id": 99999,
            "date": tomorrow,
            "start_time": "09:00",
            "end_time": "11:00",
        }
    )

    assert json.loads(raw) == {"ok": False, "error": "实验室不存在"}


def test_cancel_reservation_tool_refuses_other_users_record(
    db, student, other_student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=other_student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    tools = _tools(db, student)

    text = tools["cancel_lab_reservation"].invoke({"reservation_id": item.id})

    assert "取消预约失败" in text
    db.refresh(item)
    assert item.status == 0
    assert db.query(PendingAction).count() == 0


def test_cancel_reservation_tool_creates_pending_action(
    db, student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    tools = _tools(db, student)

    payload = json.loads(
        tools["cancel_lab_reservation"].invoke({"reservation_id": item.id})
    )

    assert payload["ok"] is True
    assert payload["needs_confirmation"] is True
    assert payload["action_type"] == "cancel_reservation"
    # 关键：工具调用后预约仍然有效，必须等用户确认才取消
    db.refresh(item)
    assert item.status == 0
    assert db.query(PendingAction).count() == 1


def test_reservation_list_tool_only_returns_pending(
    db, student, lab, tomorrow, add_reservation
):
    pending = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    cancelled = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="13:00",
        end_time="15:00",
        status=3,
    )
    tools = _tools(db, student)

    text = tools["get_reservation_list"].invoke({})

    assert f"预约ID:{pending.id}" in text
    assert f"预约ID:{cancelled.id}" not in text


def test_search_docs_tool_handles_empty_knowledge_base(db, student):
    tools = _tools(db, student)

    text = tools["search_lab_docs"].invoke({"query": "实验室开放时间"})

    assert text == "没有检索到相关的资料"


# ---------------------------------------------------------------------------
# “未确认不得执行副作用”的护栏
# ---------------------------------------------------------------------------


def test_system_prompt_describes_backend_confirmation():
    """提示词要求先复述，并明确确认只能由后端/确认卡片完成。"""
    prompt = agent_service.SYSTEM_PROMPT

    assert "在提交预约之前必须向用户复述" in prompt
    assert "调用 create_lab_reservation 只会生成待确认操作" in prompt
    assert "确认卡片" in prompt
    assert "你无法代替用户确认" in prompt
    assert "绝不能声称" in prompt


def test_no_side_effect_when_user_has_not_confirmed(
    db, student, lab, tomorrow, monkeypatch
):
    """用户只说“帮我预约”而未确认时，只能生成待确认操作，不得产生预约记录。"""

    class ScriptedChatOpenAI:
        responses = [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_lab_reservation",
                        "args": {
                            "lab_id": lab.id,
                            "date": tomorrow,
                            "start_time": "09:00",
                            "end_time": "11:00",
                        },
                        "id": "call_create_1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="已为你提交预约，请等待管理员审核。"),
        ]

        def __init__(self, *args, **kwargs):
            pass

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            if self.responses:
                return self.responses.pop(0)
            return AIMessage(content="完成")

    monkeypatch.setattr(agent_service, "ChatOpenAI", ScriptedChatOpenAI)

    agent = agent_service.build_agent(db, student)
    agent.invoke(
        {"messages": [HumanMessage(content="帮我明天 9 点到 11 点预约软件实验室")]},
        config={"recursion_limit": 10},
    )

    # 假模型直接发起了写工具，但没有用户确认，后端只能留下待确认记录
    assert db.query(Reservation).count() == 0
    pending = db.query(PendingAction).one()
    assert pending.status == 0
    assert pending.action_type == "create_reservation"


def test_tool_output_converts_to_sse_pending_event(db, student, lab, tomorrow):
    """写工具返回的待确认信息能被转成前端的 pending_action 事件。"""
    tools = _tools(db, student)

    raw = tools["create_lab_reservation"].invoke(
        {
            "lab_id": lab.id,
            "date": tomorrow,
            "start_time": "09:00",
            "end_time": "11:00",
        }
    )
    event = agent_service._pending_action_event(raw)

    assert event is not None
    assert event["type"] == "pending_action"
    assert event["pending"]["id"] == json.loads(raw)["pending_id"]
    assert event["pending"]["summary"]
    assert agent_service._pending_action_event("不是 JSON") is None
    assert agent_service._pending_action_event({"ok": True}) is None
