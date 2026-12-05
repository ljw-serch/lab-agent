"""Agent 工具层：预约侧写、失败降级，以及“未经确认不得落库”的护栏检查。

说明：
- 不调用任何真实大模型接口；工具层直接调用，Agent 图用脚本化的假模型驱动。
- 工具都通过 LangChain 的 StructuredTool 暴露，用 .invoke(dict) 等价于模型发起 tool_call。
"""

from __future__ import annotations

import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage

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


def test_create_reservation_tool_persists_pending_record(db, student, lab, tomorrow):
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
    assert "等待管理员审核" in payload["message"]
    item = db.query(Reservation).one()
    assert item.user_id == student.id
    assert item.status == 0
    assert item.remark == "课程实验"


def test_create_reservation_tool_returns_error_instead_of_raising(
    db, student, lab, tomorrow
):
    tools = _tools(db, student)
    tools["create_lab_reservation"].invoke(
        {
            "lab_id": lab.id,
            "date": tomorrow,
            "start_time": "09:00",
            "end_time": "11:00",
        }
    )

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


def test_cancel_reservation_tool_cancels_own_pending_record(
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

    text = tools["cancel_lab_reservation"].invoke({"reservation_id": item.id})

    assert "取消成功" in text
    db.refresh(item)
    assert item.status == 3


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


def test_system_prompt_requires_explicit_confirmation():
    """确认约束当前只存在于 System Prompt，测试其关键措辞不被人误删。"""
    prompt = agent_service.SYSTEM_PROMPT

    assert "在提交预约之前必须向用户复述" in prompt
    assert "用户没说【确认】【确认预约】" in prompt
    assert "不要调用 create_lab_reservation" in prompt
    assert "不要调用 cancel_lab_reservation" in prompt


@pytest.mark.xfail(
    strict=True,
    reason=(
        "已知风险：确认环节仅由 System Prompt 约束，代码层没有强制拦截。"
        "模型一旦直接发起 create_lab_reservation，预约会被真实写入数据库。"
    ),
)
def test_no_side_effect_when_user_has_not_confirmed(
    db, student, lab, tomorrow, monkeypatch
):
    """理想行为：用户只说“帮我预约”而未确认时，不应产生预约记录。"""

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

    assert db.query(Reservation).count() == 0
