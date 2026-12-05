"""预约流程：取消、审核、列表权限与状态流转。"""

from __future__ import annotations

import pytest

from app.common.exceptions import BusinessException
from app.dependencies.auth import get_current_admin
from app.models.reservation import Reservation
from app.services import reservation_service


# ---------------------------------------------------------------------------
# 取消预约
# ---------------------------------------------------------------------------


def test_cancel_own_pending_reservation(db, student, lab, tomorrow, add_reservation):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    reservation_service.cancel_reservation(db, student, item.id)

    db.refresh(item)
    assert item.status == 3


def test_cancel_others_reservation_forbidden(
    db, student, other_student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=other_student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    with pytest.raises(BusinessException) as exc:
        reservation_service.cancel_reservation(db, student, item.id)

    assert exc.value.code == 403
    assert "无权限" in exc.value.message
    db.refresh(item)
    assert item.status == 0


def test_cancel_approved_reservation_rejected(
    db, student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=1,
    )

    with pytest.raises(BusinessException) as exc:
        reservation_service.cancel_reservation(db, student, item.id)

    assert "当前状态无法取消" in exc.value.message
    db.refresh(item)
    assert item.status == 1


def test_cancel_missing_reservation_rejected(db, student):
    with pytest.raises(BusinessException) as exc:
        reservation_service.cancel_reservation(db, student, 123456)

    assert "预约记录不存在" in exc.value.message


# ---------------------------------------------------------------------------
# 管理员审核
# ---------------------------------------------------------------------------


def test_audit_approve_pending_reservation(db, student, admin, lab, tomorrow, add_reservation):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    reservation_service.audit_reservation(db, item.id, 1)

    db.refresh(item)
    assert item.status == 1


def test_audit_reject_pending_reservation(db, student, lab, tomorrow, add_reservation):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    reservation_service.audit_reservation(db, item.id, 2)

    db.refresh(item)
    assert item.status == 2


def test_audit_invalid_status_rejected(db, student, lab, tomorrow, add_reservation):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    with pytest.raises(BusinessException) as exc:
        reservation_service.audit_reservation(db, item.id, 5)

    assert "审核状态错误" in exc.value.message
    db.refresh(item)
    assert item.status == 0


def test_audit_already_handled_reservation_rejected(
    db, student, lab, tomorrow, add_reservation
):
    item = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=1,
    )

    with pytest.raises(BusinessException) as exc:
        reservation_service.audit_reservation(db, item.id, 1)

    assert "当前状态不支持审核" in exc.value.message


def test_audit_missing_reservation_rejected(db):
    with pytest.raises(BusinessException) as exc:
        reservation_service.audit_reservation(db, 654321, 1)

    assert "预约记录不存在" in exc.value.message


# ---------------------------------------------------------------------------
# 列表查询权限
# ---------------------------------------------------------------------------


def test_student_only_sees_own_reservations(
    db, student, other_student, lab, tomorrow, add_reservation
):
    mine = add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    add_reservation(
        user_id=other_student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="13:00",
        end_time="15:00",
    )

    page = reservation_service.get_reservation_page_list(db, student, 1, 10)

    assert page.total == 1
    assert [item.id for item in page.list] == [mine.id]
    assert page.list[0].user_name == student.name


def test_admin_sees_all_reservations(
    db, student, other_student, admin, lab, tomorrow, add_reservation
):
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    add_reservation(
        user_id=other_student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="13:00",
        end_time="15:00",
    )

    page = reservation_service.get_reservation_page_list(db, admin, 1, 10)

    assert page.total == 2


def test_list_filter_by_status(db, student, lab, tomorrow, add_reservation):
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=1,
    )
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="13:00",
        end_time="15:00",
        status=0,
    )

    pending = reservation_service.get_reservation_page_list(db, student, 1, 10, 0)
    approved = reservation_service.get_reservation_page_list(db, student, 1, 10, 1)

    assert pending.total == 1
    assert pending.list[0].status == 0
    assert approved.total == 1
    assert approved.list[0].status == 1


# ---------------------------------------------------------------------------
# 管理员接口权限
# ---------------------------------------------------------------------------


def test_non_admin_cannot_pass_admin_dependency(student):
    with pytest.raises(BusinessException) as exc:
        get_current_admin(current_user=student)

    assert exc.value.code == 403
    assert "无权限访问" in exc.value.message


def test_admin_passes_admin_dependency(admin):
    assert get_current_admin(current_user=admin) is admin


def test_list_marks_reservation_type(db, student, lab, equipment, tomorrow, add_reservation):
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        equipment_id=equipment.id,
        date=tomorrow,
        start_time="13:00",
        end_time="15:00",
    )

    page = reservation_service.get_reservation_page_list(db, student, 1, 10)
    types = {item.type for item in page.list}

    assert types == {"实验室", "设备"}
    assert db.query(Reservation).count() == 2
