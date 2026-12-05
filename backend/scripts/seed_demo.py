"""生成演示数据，默认写入独立的 SQLite 演示库（backend/data/demo.db）。

用途：本地跑通界面、截图与验收，不改动 backend/.env 里的 MySQL 配置。

用法：
    cd backend
    .venv/bin/python scripts/seed_demo.py           # 首次初始化（已有数据则跳过）
    .venv/bin/python scripts/seed_demo.py --reset   # 删库重建

启动后端时让应用指向同一个库：
    DATABASE_URL="sqlite:///$PWD/data/demo.db" .venv/bin/python -m uvicorn app.main:app --port 8000
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "demo.db"

if "--reset" in sys.argv and DB_PATH.exists():
    DB_PATH.unlink()
    print(f"已删除旧演示库：{DB_PATH}")

# 必须在导入 app.* 之前设置，config.Settings 会在导入时读取
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"
sys.path.insert(0, str(BASE_DIR))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models.equipment import Equipment  # noqa: E402
from app.models.lab import Lab  # noqa: E402
from app.models.reservation import Reservation  # noqa: E402
from app.models.pending_action import PendingAction  # noqa: E402
from app.models.user import User  # noqa: E402
from app.utils.password import hash_password  # noqa: E402

Base.metadata.create_all(bind=engine)

DEMO_PASSWORD = "123456"

LABS = [
    {
        "name": "计算机实验室",
        "location": "实验楼 A301",
        "capacity": 40,
        "open_time": "08:00",
        "close_time": "21:00",
        "description": "配备 40 台工作站，支持软件开发、接口测试与算法实验，工作日全天开放。",
        "img": "/uploads/1792414741354_639a5179.jpeg",
        "status": 1,
    },
    {
        "name": "化学实验室",
        "location": "实验楼 B201",
        "capacity": 30,
        "open_time": "08:30",
        "close_time": "18:00",
        "description": "基础化学与分析化学教学场地，进入须穿实验服并佩戴护目镜。",
        "img": "/uploads/1792414844226_675ea1a6.jpeg",
        "status": 1,
    },
    {
        "name": "物理实验室",
        "location": "实验楼 C102",
        "capacity": 36,
        "open_time": "08:00",
        "close_time": "20:00",
        "description": "力学、光学与电磁学实验平台，配有精密测量仪器。",
        "img": "/uploads/1792414899116_f5f2b084.jpeg",
        "status": 1,
    },
]

EQUIPMENTS = [
    (0, "高性能工作站", "GPU 计算节点，用于深度学习训练与图形渲染。", "RTX 4090 × 2 / 64G", 6, 1, "/uploads/1792414741354_639a5179.jpeg"),
    (0, "网络测试仪", "支持千兆链路吞吐与丢包测试。", "Spirent TestCenter", 2, 1, None),
    (1, "电子显微镜", "用于材料表面形貌观察，使用前需检查镜头与样品台。", "ZEISS Sigma 300", 2, 1, "/uploads/1792426686883_dc8ed8d5.jpeg"),
    (1, "分析天平", "万分之一精度，称量前需预热 30 分钟。", "METTLER XS205", 4, 1, None),
    (2, "光学平台", "隔振光学平台，配激光器与光路组件。", "Newport 2m×1m", 3, 1, None),
    (2, "示波器", "四通道数字示波器，500MHz 带宽。", "Tektronix MDO3054", 5, 0, None),
]


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            print("演示库已有数据，跳过初始化（如需重建请加 --reset）")
            return

        now = datetime.now()

        admin = User(
            username="admin",
            password=hash_password(DEMO_PASSWORD),
            name="实验室管理员",
            role="admin",
            email="admin@lab.edu.cn",
            phone="13800000001",
            status=1,
        )
        student = User(
            username="student",
            password=hash_password(DEMO_PASSWORD),
            name="张三",
            role="student",
            email="zhangsan@lab.edu.cn",
            phone="13800000002",
            avatar="/uploads/1791989975208_8883da52.jpeg",
            status=1,
        )
        student2 = User(
            username="lisi",
            password=hash_password(DEMO_PASSWORD),
            name="李四",
            role="student",
            email="lisi@lab.edu.cn",
            phone="13800000003",
            avatar="/uploads/1791990990392_558bb77b.jpeg",
            status=1,
        )
        db.add_all([admin, student, student2])
        db.flush()

        labs = [Lab(**item) for item in LABS]
        db.add_all(labs)
        db.flush()

        equipments = [
            Equipment(
                lab_id=labs[lab_idx].id,
                name=name,
                description=desc,
                spec=spec,
                quantity=qty,
                status=status,
                img=img,
            )
            for lab_idx, name, desc, spec, qty, status, img in EQUIPMENTS
        ]
        db.add_all(equipments)
        db.flush()

        day1 = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        day2 = (now + timedelta(days=2)).strftime("%Y-%m-%d")
        day3 = (now + timedelta(days=3)).strftime("%Y-%m-%d")

        reservations = [
            Reservation(
                user_id=student.id, lab_id=labs[0].id, equipment_id=None,
                date=day1, start_time="09:00", end_time="11:00",
                remark="数据结构课程实验", status=0,
            ),
            Reservation(
                user_id=student2.id, lab_id=labs[1].id, equipment_id=equipments[2].id,
                date=day1, start_time="14:00", end_time="16:00",
                remark="电镜样品观察", status=0,
            ),
            Reservation(
                user_id=student2.id, lab_id=labs[2].id, equipment_id=None,
                date=day2, start_time="10:00", end_time="12:00",
                remark="光学实验预习", status=0,
            ),
            Reservation(
                user_id=student.id, lab_id=labs[0].id, equipment_id=equipments[0].id,
                date=day2, start_time="13:00", end_time="17:00",
                remark="模型训练跑批", status=1,
            ),
            Reservation(
                user_id=student.id, lab_id=labs[1].id, equipment_id=None,
                date=day3, start_time="08:30", end_time="10:30",
                remark="临时调整，已取消", status=3,
            ),
        ]
        db.add_all(reservations)
        db.commit()

        print(f"演示库已就绪：{DB_PATH}")
        print(f"  管理员：admin / {DEMO_PASSWORD}")
        print(f"  学生：  student / {DEMO_PASSWORD}（张三）")
        print(f"  学生：  lisi / {DEMO_PASSWORD}（李四）")
        print(f"  实验室 {len(labs)} 个，设备 {len(equipments)} 台，预约 {len(reservations)} 条")
    finally:
        db.close()


if __name__ == "__main__":
    main()
