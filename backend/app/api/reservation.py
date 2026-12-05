from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_user, get_current_admin
from app.models.user import User
from app.schemas.reservation import ReservationCreateRequest, AuditReservationRequest
from app.services import confirmation_service, reservation_service

router = APIRouter(prefix="/reservation", tags=["预约相关接口"])


@router.post("")
def create_reservation(
    data: ReservationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation_service.create_reservation(db, current_user, data)
    return Response.success()


@router.get("/list")
def get_reservation_page_list(
    page: int = 1,
    page_size: int = 10,
    status: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = reservation_service.get_reservation_page_list(
        db, current_user, page, page_size, status
    )
    return Response.success(data=res)


@router.put("/{reservation_id}/cancel")
def cancel_reservation(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation_service.cancel_reservation(db, current_user, reservation_id)
    return Response.success()


@router.put("/{reservation_id}/audit")
def audit_reservation(
    reservation_id: int,
    data: AuditReservationRequest,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    reservation_service.audit_reservation(db, reservation_id, data.status)
    return Response.success()


@router.post("/pending/{pending_id}/confirm")
def confirm_pending_action(
    pending_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """用户显式确认 Agent 生成的待确认操作，后端校验后真正执行。"""
    item = confirmation_service.confirm_pending_action(db, current_user, pending_id)
    return Response.success(
        message="操作已执行",
        data={
            "pending_id": item.id,
            "action_type": item.action_type,
            "reservation_id": item.executed_reservation_id,
            "status": item.status,
        },
    )


@router.post("/pending/{pending_id}/reject")
def reject_pending_action(
    pending_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """用户拒绝 Agent 生成的待确认操作，不会产生任何预约变更。"""
    item = confirmation_service.reject_pending_action(db, current_user, pending_id)
    return Response.success(
        message="已拒绝该待确认操作",
        data={
            "pending_id": item.id,
            "action_type": item.action_type,
            "status": item.status,
        },
    )
