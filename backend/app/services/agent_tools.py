from datetime import datetime, timedelta
import json
from math import e
from shlex import join
from sqlalchemy.orm import Session
from langchain_core.tools import tool


from app.common.exceptions import BusinessException
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.equipment import Equipment
from app.models.user import User
from app.services import equipment_service, kb_service, lab_service, reservation_service


def build_tools(db: Session, current_user: User):

    @tool
    def search_lab_docs(query: str) -> str:
        """根据用户的提问检索知识库"""
        try:
            return kb_service.search(query) or "没有检索到相关的资料"
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    @tool
    def list_open_labs(keywords: str = "") -> str:
        """查询开放的实验室列表"""
        try:
            keywords = keywords.strip() or None
            page = lab_service.get_lab_page_list(
                db, page=1, page_size=10, keywords=keywords, status=1
            )
            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "location": item.location,
                    "capacity": item.capacity,
                    "open_time": item.open_time,
                    "close_time": item.close_time,
                }
                for item in page.list
            ]
            return json.dumps({"total": page.total, "labs": rows}, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    @tool
    def list_lab_equipments(lab_id: int, keywords: str = "") -> str:
        """查询某个实验室的设备列表"""
        try:
            keywords = keywords.strip() or None
            page = equipment_service.get_equipment_page_list(
                db, page=1, page_size=10, lab_id=int(lab_id), keywords=keywords
            )
            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "lab_id": item.lab_id,
                    "lab_name": item.lab_name,
                    "sepc": item.spec,
                    "quantity": item.quantity,
                    "status": item.status,
                }
                for item in page.list
            ]
            return json.dumps(
                {"total": page.total, "equipments": rows}, ensure_ascii=False
            )
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    @tool
    def create_lab_reservation(
        lab_id: int,
        date: str,
        start_time: str,
        end_time: str,
        equipment_id: int | None = None,
        remark: str | None = None,
    ) -> str:
        """创建预约单预约实验室或设备"""
        try:
            data = Reservation(
                lab_id=lab_id,
                equipment_id=equipment_id,
                date=date,
                start_time=start_time,
                end_time=end_time,
                remark=remark,
            )
            reservation_service.create_reservation(db, current_user, data)
            return json.dumps(
                {
                    "ok": True,
                    "message": "预约已提交，请等待管理员审核",
                    "lab_id": lab_id,
                    "equipment_id": equipment_id,
                    "date": date,
                    "start_time": start_time,
                    "end_time": end_time,
                },
                ensure_ascii=False,
            )
        except BusinessException as exc:
            return json.dumps({"ok": False, "error": exc.message}, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

    @tool
    def get_target_date(offset_days: int) -> str:
        """
        根据偏移天数获取目标日期，返回 YYYY-%m-%d（星期X）
        参数 offset_days：相对于今天往后多少天
            offset_days = 0 → 今天
            offset_days = 1 → 明天
            offset_days = 2 → 后天
            offset_days = 3 → 大后天
        """
        now = datetime.now()
        target = now + timedelta(days=offset_days)
        week_map = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        week_str = week_map[target.weekday()]
        return target.strftime(f"%Y-%m-%d（{week_str}）")

    @tool
    def cancel_lab_reservation(reservation_id: int) -> str:
        """
        取消实验室预约
        参数 reservation_id: 预约记录id
        """
        try:
            reservation_id = int(reservation_id)
            # 直接调用你截图里面现成的 cancel_reservation
            reservation_service.cancel_reservation(
                db=db, current_user=current_user, reservation_id=reservation_id
            )
            return f"预约ID：{reservation_id} 取消成功"
        except Exception as exc:
            # 捕获业务异常，返回异常信息
            return f"取消预约失败：{str(exc)}"

    @tool
    def get_reservation_list() -> str:
        """
        查询当前用户全部预约记录，汇总预约信息
        """
        try:
            # page_size传很大的值，一次性取出全部预约记录
            page_result = reservation_service.get_reservation_page_list(
                db=db,
                current_user=current_user,
                page=1,
                page_size=999,
                status=0,  # status=0代表查询待审核的预约
            )
            records = page_result.list
            res_text = "=====预约记录汇总=====\n"
            for r in records:
                equip_name = r.equipment_name if r.equipment_name else "无设备"
                res_text += f"预约ID:{r.id},实验室:{r.lab_name},设备:{equip_name},日期:{r.date},时间段:{r.start_time}~{r.end_time}\n"
            return res_text
        except Exception as exc:
            return f"查询预约记录失败:{str(exc)}"

    @tool
    def get_reservation_stat() -> str:
        """
        统计预约数据：查询所有实验室、所有设备的预约次数，可以找出预约最多、最少的实验室或者设备
        """
        try:
            data = reservation_service.stat_reservation_all(db=db)
            lab_list = data["lab_stat"]
            equip_list = data["equipment_stat"]

            output = "===== 实验室预约统计 =====\n"
            for item in lab_list:
                output += f"{item.lab_name}：预约次数 {item.reserve_count}\n"

            output += "\n===== 设备预约统计 =====\n"
            for item in equip_list:
                output += f"{item.equip_name}：预约次数 {item.reserve_count}\n"

            return output
        except Exception as exc:
            return f"预约统计查询失败：{str(exc)}"

    return [
        search_lab_docs,
        list_open_labs,
        list_lab_equipments,
        create_lab_reservation,
        get_target_date,
        cancel_lab_reservation,
        get_reservation_list,
        get_reservation_stat,
    ]
