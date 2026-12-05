"""人工确认（HITL）：未确认不落库、确认后执行、拒绝/越权/重复/篡改/过期。

这些用例直接验证后端强制约束，不依赖大模型是否“听话”。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from app.common.exceptions import BusinessException
from app.models.pending_action import PendingAction
from app.models.reservation import Reservation
from app.schemas.reservation import ReservationCreateRequest
from app.services import confirmation_service
from app.services import agent_tools


def _payload(lab_id: int, date: str, start: str = "09:00", end: str = "11:00") -> dict:
    return ReservationCreateRequest(
        lab_id=lab_id, date=date, start_time=start, end_time=end
    ).model_dump()


def _create_pending(db, user, lab_id, date, start="09:00", end="11:00") -> PendingAction:
    return confirmation_service.create_pending_action(
        db,
        user,
        confirmation_service.ACTION_CREATE,
        _payload(lab_id, date, start, end),
        f"预约实验室 {lab_id}，{date} {start}–{end}",
    )


def test_pending_action_alone_creates_no_reservation(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)

    assert pending.status == confirmation_service.STATUS_PENDING
    assert db.query(Reservation).count() == 0


def test_confirm_creates_reservation(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow, "09:00", "11:00")

    result = confirmation_service.confirm_pending_action(db, student, pending.id)

    reservation = db.query(Reservation).one()
    assert result.status == confirmation_service.STATUS_EXECUTED
    assert result.executed_reservation_id == reservation.id
    assert reservation.user_id == student.id
    assert (reservation.date, reservation.start_time, reservation.end_time) == (
        tomorrow,
        "09:00",
        "11:00",
    )
    assert reservation.status == 0


def test_confirm_end_to_end_through_agent_tool(db, student, lab, tomorrow):
    """模型调用工具 → 生成待确认 → 用户确认 → 真正落库。"""
    tools = {item.name: item for item in agent_tools.build_tools(db, student)}

    raw = tools["create_lab_reservation"].invoke(
        {
            "lab_id": lab.id,
            "date": tomorrow,
            "start_time": "09:00",
            "end_time": "11:00",
        }
    )
    payload = json.loads(raw)
    assert db.query(Reservation).count() == 0

    confirmation_service.confirm_pending_action(db, student, payload["pending_id"])

    assert db.query(Reservation).count() == 1


def test_reject_prevents_reservation(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)

    rejected = confirmation_service.reject_pending_action(db, student, pending.id)

    assert rejected.status == confirmation_service.STATUS_REJECTED
    assert db.query(Reservation).count() == 0

    # 拒绝后不能再确认
    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, pending.id)
    assert "已被拒绝" in exc.value.message
    assert db.query(Reservation).count() == 0


def test_reject_twice_rejected(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)
    confirmation_service.reject_pending_action(db, student, pending.id)

    with pytest.raises(BusinessException) as exc:
        confirmation_service.reject_pending_action(db, student, pending.id)

    assert "不能重复操作" in exc.value.message


def test_other_user_cannot_confirm(db, student, other_student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, other_student, pending.id)

    assert exc.value.code == 403
    db.refresh(pending)
    assert pending.status == confirmation_service.STATUS_PENDING
    assert db.query(Reservation).count() == 0


def test_other_user_cannot_reject(db, student, other_student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)

    with pytest.raises(BusinessException) as exc:
        confirmation_service.reject_pending_action(db, other_student, pending.id)

    assert exc.value.code == 403
    db.refresh(pending)
    assert pending.status == confirmation_service.STATUS_PENDING


def test_confirm_twice_executes_only_once(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)
    confirmation_service.confirm_pending_action(db, student, pending.id)

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, pending.id)

    assert "不能重复确认" in exc.value.message
    assert db.query(Reservation).count() == 1


def test_tampered_payload_fails_integrity_check(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)

    tampered = json.loads(pending.payload)
    tampered["end_time"] = "23:00"  # 把已确认时段改长
    pending.payload = json.dumps(
        tampered, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    db.commit()

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, pending.id)

    assert exc.value.code == 400
    assert "参数校验失败" in exc.value.message
    assert db.query(Reservation).count() == 0
    db.refresh(pending)
    assert pending.status == confirmation_service.STATUS_PENDING


def test_expired_pending_cannot_be_confirmed(db, student, lab, tomorrow):
    pending = _create_pending(db, student, lab.id, tomorrow)
    pending.expires_at = datetime.now() - timedelta(minutes=1)
    db.commit()

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, pending.id)

    assert "已过期" in exc.value.message
    db.refresh(pending)
    assert pending.status == confirmation_service.STATUS_EXPIRED
    assert db.query(Reservation).count() == 0


def test_confirm_rechecks_conflict(
    db, student, lab, tomorrow, add_reservation
):
    """等待确认期间时段被占用，确认时必须重新校验并失败。"""
    pending = _create_pending(db, student, lab.id, tomorrow, "09:00", "11:00")
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="10:00",
        end_time="12:00",
    )

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, pending.id)

    assert "该时段已预约" in exc.value.message
    db.refresh(pending)
    assert pending.status == confirmation_service.STATUS_FAILED
    assert db.query(Reservation).count() == 1


def test_new_pending_supersedes_previous(db, student, lab, tomorrow):
    first = _create_pending(db, student, lab.id, tomorrow, "09:00", "11:00")
    second = _create_pending(db, student, lab.id, tomorrow, "13:00", "15:00")

    db.refresh(first)
    assert first.status == confirmation_service.STATUS_SUPERSEDED

    with pytest.raises(BusinessException) as exc:
        confirmation_service.confirm_pending_action(db, student, first.id)
    assert "已失效" in exc.value.message

    confirmation_service.confirm_pending_action(db, student, second.id)
    assert db.query(Reservation).count() == 1


def test_confirm_cancel_pending_action_cancels_reservation(
    db, student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    pending = confirmation_service.create_pending_action(
        db,
        student,
        confirmation_service.ACTION_CANCEL,
        {"reservation_id": item.id},
        f"取消预约 {item.id}",
    )
    db.refresh(item)
    assert item.status == 0  # 未确认前不取消

    result = confirmation_service.confirm_pending_action(db, student, pending.id)

    db.refresh(item)
    assert item.status == 3
    assert result.status == confirmation_service.STATUS_EXECUTED
    assert result.executed_reservation_id == item.id


def test_reject_cancel_pending_keeps_reservation(
    db, student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    pending = confirmation_service.create_pending_action(
        db,
        student,
        confirmation_service.ACTION_CANCEL,
        {"reservation_id": item.id},
        f"取消预约 {item.id}",
    )

    confirmation_service.reject_pending_action(db, student, pending.id)

    db.refresh(item)
    assert item.status == 0


def test_tool_cannot_be_bypassed_with_confirmed_argument(db, student, lab, tomorrow):
    """模型自行传 confirmed=True 不会得到任何授权效果。"""
    tools = {item.name: item for item in agent_tools.build_tools(db, student)}

    try:
        tools["create_lab_reservation"].invoke(
            {
                "lab_id": lab.id,
                "date": tomorrow,
                "start_time": "09:00",
                "end_time": "11:00",
                "confirmed": True,
            }
        )
    except Exception:
        # 工具 schema 不接受 confirmed 参数时直接报错，同样没有副作用
        pass

    assert db.query(Reservation).count() == 0


def test_confirm_endpoint_uses_authenticated_user(
    db, student, other_student, lab, tomorrow
):
    """确认接口的身份来自登录态，而不是请求体；他人无法确认。"""
    from app.api.reservation import confirm_pending_action as confirm_endpoint

    pending = _create_pending(db, student, lab.id, tomorrow)

    with pytest.raises(BusinessException) as exc:
        confirm_endpoint(pending.id, current_user=other_student, db=db)
    assert exc.value.code == 403

    response = confirm_endpoint(pending.id, current_user=student, db=db)

    assert response.code == 200
    reservation = db.query(Reservation).one()
    assert response.data["reservation_id"] == reservation.id
    assert response.data["action_type"] == "create_reservation"
