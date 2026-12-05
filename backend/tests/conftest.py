"""pytest 公共夹具。

所有测试只使用内存 SQLite，不会连接 .env 中配置的 MySQL 生产库。
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# 让 pytest 在没有安装 backend 包的情况下也能 import app.*
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 知识库检索会加载 SentenceTransformer 模型（首次约 30s 且依赖缓存），
# 本套测试不覆盖 RAG，用轻量桩隔离，保证测试离线、快速、可重复。
import types  # noqa: E402

import app.services as _services_pkg  # noqa: E402

if "app.services.kb_service" not in sys.modules:
    _kb_stub = types.ModuleType("app.services.kb_service")
    _kb_stub.search = lambda query: ""
    sys.modules["app.services.kb_service"] = _kb_stub
    _services_pkg.kb_service = _kb_stub

from app.database import Base  # noqa: E402
from app.models.equipment import Equipment  # noqa: E402
from app.models.lab import Lab  # noqa: E402
from app.models.pending_action import PendingAction  # noqa: E402
from app.models.reservation import Reservation  # noqa: E402
from app.models.user import User  # noqa: E402


@pytest.fixture()
def db():
    """每个用例一个全新的内存库，用例之间互不影响。"""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False)
    session = TestSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def student(db):
    user = User(
        username="stu001", password="123456", name="学生一", role="student", status=1
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def other_student(db):
    user = User(
        username="stu002", password="123456", name="学生二", role="student", status=1
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def admin(db):
    user = User(
        username="admin", password="123456", name="管理员", role="admin", status=1
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def lab(db):
    """正常开放的实验室：08:00-22:00。"""
    item = Lab(
        name="软件实验室",
        location="实验楼 A101",
        capacity=40,
        open_time="08:00",
        close_time="22:00",
        status=1,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@pytest.fixture()
def closed_lab(db):
    item = Lab(
        name="维修中的实验室",
        location="实验楼 B202",
        capacity=20,
        open_time="08:00",
        close_time="22:00",
        status=0,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@pytest.fixture()
def equipment(db, lab):
    item = Equipment(
        lab_id=lab.id, name="示波器", spec="DS1054Z", quantity=2, status=1
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@pytest.fixture()
def broken_equipment(db, lab):
    item = Equipment(
        lab_id=lab.id, name="故障光谱仪", spec="SP-01", quantity=1, status=0
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@pytest.fixture()
def tomorrow():
    """明天的日期字符串，避免用例在接近午夜时因“今天是哪天”而波动。"""
    return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")


@pytest.fixture()
def add_reservation(db):
    """直接落库构造历史预约，用于准备冲突场景。"""

    def _add(
        *,
        user_id: int,
        lab_id: int,
        date: str,
        start_time: str,
        end_time: str,
        status: int = 0,
        equipment_id: int | None = None,
    ) -> Reservation:
        item = Reservation(
            user_id=user_id,
            lab_id=lab_id,
            equipment_id=equipment_id,
            date=date,
            start_time=start_time,
            end_time=end_time,
            status=status,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item

    return _add
