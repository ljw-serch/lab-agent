"""人工确认（HITL）：待确认操作的创建、确认与拒绝。

安全边界：
1. Agent 工具只会创建「待确认操作」，不会直接写预约表；
2. 只有登录用户本人、对处于待确认状态且未过期的记录才能确认；
3. 确认前校验参数哈希，确认时使用数据库里保存的参数，不接受客户端再次传入；
4. 通过带 status 条件的 UPDATE 抢占记录，重复确认不会重复执行；
5. 执行失败（例如时段在此期间被别人占用）会标记为失败，不会留下脏预约。
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.common.exceptions import BusinessException
from app.models.pending_action import PendingAction
from app.models.user import User
from app.schemas.reservation import ReservationCreateRequest
from app.services import reservation_service

ACTION_CREATE = "create_reservation"
ACTION_CANCEL = "cancel_reservation"
ACTION_TYPES = (ACTION_CREATE, ACTION_CANCEL)

STATUS_PENDING = 0
STATUS_EXECUTED = 1
STATUS_REJECTED = 2
STATUS_SUPERSEDED = 3
STATUS_EXPIRED = 4
STATUS_FAILED = 5

CONFIRM_TTL_MINUTES = 10


def _canonical_payload(payload: dict) -> str:
    """固定字段顺序和分隔符，保证同一份参数得到同一个哈希。"""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _payload_hash(canonical: str) -> str:
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_pending_action(
    db: Session,
    current_user: User,
    action_type: str,
    payload: dict,
    summary: str,
) -> PendingAction:
    """落一条待确认记录，不做任何真正的预约写入。"""
    if action_type not in ACTION_TYPES:
        raise BusinessException(message="不支持的操作类型")
    if not summary or not summary.strip():
        raise BusinessException(message="待确认操作描述不能为空")

    canonical = _canonical_payload(payload)

    # 同一用户同类型的旧待确认操作直接作废，避免多个卡片互相覆盖
    db.query(PendingAction).filter(
        PendingAction.user_id == current_user.id,
        PendingAction.action_type == action_type,
        PendingAction.status == STATUS_PENDING,
    ).update({"status": STATUS_SUPERSEDED}, synchronize_session=False)

    item = PendingAction(
        user_id=current_user.id,
        action_type=action_type,
        payload=canonical,
        payload_hash=_payload_hash(canonical),
        summary=summary.strip(),
        status=STATUS_PENDING,
        expires_at=datetime.now() + timedelta(minutes=CONFIRM_TTL_MINUTES),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _load_owned(db: Session, current_user: User, pending_id: int) -> PendingAction:
    item = db.query(PendingAction).filter(PendingAction.id == pending_id).first()
    if not item:
        raise BusinessException(message="待确认操作不存在", code=404)
    if item.user_id != current_user.id:
        # 记录存在但不属于当前用户：直接拒绝，不执行任何操作
        raise BusinessException(message="无权限操作该待确认记录", code=403)
    return item


def _verify_integrity(item: PendingAction) -> None:
    expected = _payload_hash(item.payload or "")
    if not hmac.compare_digest(expected, item.payload_hash or ""):
        raise BusinessException(
            message="待确认操作参数校验失败，请重新发起", code=400
        )


def _ensure_not_expired(db: Session, item: PendingAction) -> None:
    if item.expires_at and item.expires_at <= datetime.now():
        item.status = STATUS_EXPIRED
        db.commit()
        raise BusinessException(message="待确认操作已过期，请重新发起")


def confirm_pending_action(
    db: Session, current_user: User, pending_id: int
) -> PendingAction:
    """用户确认后真正执行预约/取消，返回执行后的待确认记录。"""
    item = _load_owned(db, current_user, pending_id)
    _verify_integrity(item)

    if item.status == STATUS_EXECUTED:
        raise BusinessException(message="该操作已执行，不能重复确认")
    if item.status == STATUS_REJECTED:
        raise BusinessException(message="该操作已被拒绝，不能确认")
    if item.status != STATUS_PENDING:
        raise BusinessException(message="该操作已失效，请重新发起")

    _ensure_not_expired(db, item)

    # 带条件的 UPDATE 抢占：并发/重复点击时只有一次能成功
    claimed = (
        db.query(PendingAction)
        .filter(
            PendingAction.id == pending_id,
            PendingAction.user_id == current_user.id,
            PendingAction.status == STATUS_PENDING,
        )
        .update(
            {"status": STATUS_EXECUTED, "update_time": datetime.now()},
            synchronize_session=False,
        )
    )
    db.commit()
    if claimed != 1:
        raise BusinessException(message="该操作已处理，不能重复确认")

    item = db.query(PendingAction).filter(PendingAction.id == pending_id).first()
    if item is None:  # pragma: no cover - 抢占成功后记录不会消失
        raise BusinessException(message="待确认操作不存在", code=404)

    try:
        payload = json.loads(item.payload)
        if not isinstance(payload, dict):
            raise BusinessException(message="待确认操作参数非法，请重新发起")

        if item.action_type == ACTION_CREATE:
            data = ReservationCreateRequest.model_validate(payload)
            # 再校验一次：等待确认期间实验室/设备/时段可能已经变化
            reservation = reservation_service.create_reservation(
                db, current_user, data
            )
            item.executed_reservation_id = reservation.id
        elif item.action_type == ACTION_CANCEL:
            reservation_id = int(payload["reservation_id"])
            reservation_service.cancel_reservation(db, current_user, reservation_id)
            item.executed_reservation_id = reservation_id
        else:
            raise BusinessException(message="不支持的操作类型")
    except Exception:
        item.status = STATUS_FAILED
        db.commit()
        raise

    db.commit()
    db.refresh(item)
    return item


def reject_pending_action(
    db: Session, current_user: User, pending_id: int
) -> PendingAction:
    """用户拒绝待确认操作，不产生任何预约写入。"""
    item = _load_owned(db, current_user, pending_id)
    _verify_integrity(item)

    if item.status == STATUS_EXECUTED:
        raise BusinessException(message="该操作已执行，不能拒绝")
    if item.status == STATUS_REJECTED:
        raise BusinessException(message="该操作已拒绝，不能重复操作")
    if item.status != STATUS_PENDING:
        raise BusinessException(message="该操作已失效，请重新发起")

    item.status = STATUS_REJECTED
    db.commit()
    db.refresh(item)
    return item
