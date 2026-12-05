from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PendingAction(Base):
    """Agent 生成的「待用户确认」操作。

    真正产生副作用的动作（创建/取消预约）不会在模型调用工具时执行，
    而是先落一条待确认记录，等用户通过确认接口显式确认后由后端执行。
    """

    __tablename__ = "pending_actions"
    __table_args__ = {"comment": "Agent 待确认操作"}

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), comment="发起人", nullable=False
    )
    action_type: Mapped[str] = mapped_column(
        String(30), comment="操作类型：create_reservation / cancel_reservation"
    )
    payload: Mapped[str] = mapped_column(
        Text, comment="规范化后的操作参数 JSON，确认时以此为准"
    )
    payload_hash: Mapped[str] = mapped_column(
        String(64), comment="参数 JSON 的 SHA-256，用于确认前校验未被篡改"
    )
    summary: Mapped[str] = mapped_column(
        String(500), comment="给用户复述的确认摘要"
    )
    status: Mapped[int] = mapped_column(
        comment="0待确认，1已执行，2已拒绝，3被新操作替代，4已过期，5执行失败",
        default=0,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime, comment="过期时间", nullable=False
    )
    executed_reservation_id: Mapped[int | None] = mapped_column(
        comment="执行成功后关联的预约 ID",
        nullable=True,
    )
