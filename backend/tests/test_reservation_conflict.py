"""预约冲突判定：时间重叠、首尾相接、预约状态、实验室/设备异常。

被测对象：app.services.reservation_service.create_reservation
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.common.exceptions import BusinessException
from app.models.reservation import Reservation
from app.schemas.reservation import ReservationCreateRequest
from app.services import reservation_service


def _create(db, user, **kwargs):
    data = ReservationCreateRequest(**kwargs)
    return reservation_service.create_reservation(db, user, data)


def _count(db) -> int:
    return db.query(Reservation).count()


# ---------------------------------------------------------------------------
# 时间重叠
# ---------------------------------------------------------------------------


def test_overlapping_pending_reservation_rejected(db, student, lab, tomorrow):
    """已存在 09:00-11:00 的待审核预约时，10:00-12:00 应被拒绝。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="10:00",
            end_time="12:00",
        )

    assert "该时段已预约" in exc.value.message
    assert _count(db) == 1


def test_fully_contained_reservation_rejected(db, student, lab, tomorrow):
    """新预约被已有预约完全包含，同样属于重叠。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="18:00",
    )

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="10:00",
            end_time="11:00",
        )

    assert "该时段已预约" in exc.value.message
    assert _count(db) == 1


def test_adjacent_reservations_allowed(db, student, lab, tomorrow):
    """首尾相接（11:00 结束 / 11:00 开始）不算重叠，两次都应成功。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="11:00",
        end_time="13:00",
    )

    assert _count(db) == 2


def test_adjacent_before_existing_reservation_allowed(db, student, lab, tomorrow):
    """反向首尾相接：新预约 08:00-09:00，已有 09:00-11:00，也应允许。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="08:00",
        end_time="09:00",
    )

    assert _count(db) == 2


def test_different_date_is_not_conflict(db, student, lab, tomorrow):
    """同一时间段、不同日期互不冲突。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )
    other_day = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")

    _create(
        db,
        student,
        lab_id=lab.id,
        date=other_day,
        start_time="09:00",
        end_time="11:00",
    )

    assert _count(db) == 2


def test_conflict_is_cross_user(db, student, other_student, lab, tomorrow):
    """冲突判定是全局的：别的用户已占用的时段也不能再预约。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            other_student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="09:30",
            end_time="10:30",
        )

    assert "该时段已预约" in exc.value.message


# ---------------------------------------------------------------------------
# 预约状态对冲突的影响
# ---------------------------------------------------------------------------


def test_cancelled_reservation_does_not_block(db, student, lab, tomorrow, add_reservation):
    """已取消（status=3）的预约不再占用时段。"""
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=3,
    )

    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    assert _count(db) == 2


def test_rejected_reservation_does_not_block(
    db, student, lab, tomorrow, add_reservation
):
    """已拒绝（status=2）的预约不再占用时段。"""
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=2,
    )

    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    assert _count(db) == 2


def test_approved_reservation_blocks(db, student, lab, tomorrow, add_reservation):
    """已通过（status=1）的预约仍然占用时段。"""
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        status=1,
    )

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="10:00",
            end_time="12:00",
        )

    assert "该时段已预约" in exc.value.message


# ---------------------------------------------------------------------------
# 实验室 / 设备异常
# ---------------------------------------------------------------------------


def test_closed_lab_rejected(db, student, closed_lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=closed_lab.id,
            date=tomorrow,
            start_time="09:00",
            end_time="11:00",
        )

    assert "实验室已关闭" in exc.value.message
    assert _count(db) == 0


def test_equipment_under_repair_rejected(db, student, lab, broken_equipment, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            equipment_id=broken_equipment.id,
            date=tomorrow,
            start_time="09:00",
            end_time="11:00",
        )

    assert "实验室设备正在维修" in exc.value.message
    assert _count(db) == 0


def test_unknown_lab_rejected(db, student, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=99999,
            date=tomorrow,
            start_time="09:00",
            end_time="11:00",
        )

    assert "实验室不存在" in exc.value.message


def test_unknown_equipment_rejected(db, student, lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            equipment_id=88888,
            date=tomorrow,
            start_time="09:00",
            end_time="11:00",
        )

    assert "实验室设备不存在" in exc.value.message


def test_lab_booking_and_equipment_booking_are_independent(
    db, student, lab, equipment, tomorrow, add_reservation
):
    """只预约实验室与预约该实验室的设备走不同资源，同一时段可以共存。"""
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
        equipment_id=None,
    )

    _create(
        db,
        student,
        lab_id=lab.id,
        equipment_id=equipment.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    assert _count(db) == 2


def test_same_equipment_conflict_rejected(
    db, student, lab, equipment, tomorrow, add_reservation
):
    """同一台设备在同一时段被重复预约应被拒绝。"""
    add_reservation(
        user_id=student.id,
        lab_id=lab.id,
        equipment_id=equipment.id,
        date=tomorrow,
        start_time="09:00",
        end_time="11:00",
    )

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            equipment_id=equipment.id,
            date=tomorrow,
            start_time="10:00",
            end_time="12:00",
        )

    assert "该时段已预约" in exc.value.message


# ---------------------------------------------------------------------------
# 参数与边界
# ---------------------------------------------------------------------------


def test_end_before_start_rejected(db, student, lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="11:00",
            end_time="10:00",
        )

    assert "预约的结束时间不能小于开始时间" in exc.value.message
    assert _count(db) == 0


def test_past_date_rejected(db, student, lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date="2000-01-01",
            start_time="09:00",
            end_time="11:00",
        )

    assert "预约日期不能小于当前的日期" in exc.value.message


def test_start_time_before_lab_open_time_rejected(db, student, lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="07:00",
            end_time="09:00",
        )

    assert "预约时间不能早于实验室的开放时间" in exc.value.message
    assert _count(db) == 0


def test_end_time_after_lab_close_time_rejected(db, student, lab, tomorrow):
    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="21:00",
            end_time="22:30",
        )

    assert "预约时间不能晚于实验室的关闭时间" in exc.value.message
    assert _count(db) == 0


def test_open_and_close_time_boundary_allowed(db, student, lab, tomorrow):
    """正好等于开放/关闭时间属于合法边界（08:00-22:00）。"""
    _create(
        db,
        student,
        lab_id=lab.id,
        date=tomorrow,
        start_time="08:00",
        end_time="22:00",
    )

    assert _count(db) == 1


def test_past_time_today_rejected(db, student, lab, monkeypatch):
    """今天的预约不能早于当前时间，用固定时钟保证结果稳定。"""
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 1, 1, 10, 0)

    monkeypatch.setattr(reservation_service, "datetime", FixedDatetime)

    with pytest.raises(BusinessException) as exc:
        _create(
            db,
            student,
            lab_id=lab.id,
            date="2030-01-01",
            start_time="09:00",
            end_time="11:00",
        )

    assert "预约开始时间不能小于当前的时间" in exc.value.message


@pytest.mark.xfail(
    strict=True,
    reason="已知业务缺陷：仅校验 end_time < start_time，start_time == end_time 的零时长预约会被写入数据库",
)
def test_zero_length_reservation_rejected(db, student, lab, tomorrow):
    """边界用例：开始时间等于结束时间的预约没有实际意义，应被拒绝。"""
    with pytest.raises(BusinessException):
        _create(
            db,
            student,
            lab_id=lab.id,
            date=tomorrow,
            start_time="10:00",
            end_time="10:00",
        )

    assert _count(db) == 0
