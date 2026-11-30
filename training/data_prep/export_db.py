"""从只读业务库导出可进入训练集的原始行，并在落盘前脱敏。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from training.data_prep.redact import keep_log_signals, redact

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND = REPO_ROOT / "backend"


def _session():
    sys.path.insert(0, str(BACKEND))
    from app.core.database import SessionLocal
    return SessionLocal()


def export_sources(out_path: Path, store_id: int | None = None) -> int:
    """导出已完成/已归档工单、已发布工单知识、手册和已发布 FAQ。返回行数。"""
    from app.models.consult_faq import ConsultFaq
    from app.models.customer import Customer
    from app.models.knowledge import KnowledgeItem, KnowledgeStatus
    from app.models.manual_code import ManualCodeEntry
    from app.models.vehicle import Vehicle
    from app.models.work_order import WorkOrder, WorkOrderStatus

    keep = {WorkOrderStatus.COMPLETED, WorkOrderStatus.ARCHIVED}
    db = _session()
    n = 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with out_path.open("w", encoding="utf-8") as handle:
            query = db.query(WorkOrder).filter(WorkOrder.status.in_(list(keep)))
            if store_id is not None:
                query = query.filter(WorkOrder.store_id == store_id)
            for wo in query.yield_per(200):
                vehicle = db.query(Vehicle).filter(Vehicle.id == wo.vehicle_id).first() if wo.vehicle_id else None
                customer = db.query(Customer).filter(Customer.id == wo.customer_id).first() if wo.customer_id else None
                names = [customer.name] if customer and customer.name else []
                row = {
                    "source": "work_order",
                    "work_order_id": wo.id,
                    "store_id": wo.store_id,
                    "make": vehicle.make if vehicle else "",
                    "model": vehicle.model if vehicle else "",
                    "year": vehicle.year if vehicle else None,
                    "fault_description": redact(wo.fault_description or "", names),
                    "fault_phenomenon": redact(wo.fault_phenomenon or "", names),
                    "fault_code": wo.fault_code or "",
                    "root_cause": redact(wo.root_cause or "", names),
                    "solution_steps": redact(wo.solution_steps or "", names),
                    "repair_result": wo.repair_result or "",
                    "log_signals": keep_log_signals(wo.log_text or "", names),
                    "status": wo.status.value if hasattr(wo.status, "value") else str(wo.status),
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1

            knowledge = db.query(KnowledgeItem).filter(
                KnowledgeItem.status == KnowledgeStatus.PUBLISHED,
                KnowledgeItem.source_type == "WORK_ORDER",
            )
            for item in knowledge.yield_per(200):
                source_order = db.query(WorkOrder).filter(WorkOrder.id == item.source_id).first() if item.source_id else None
                if store_id is not None and (source_order is None or source_order.store_id != store_id):
                    continue
                row = {
                    "source": "knowledge",
                    "knowledge_id": item.id,
                    "work_order_id": item.source_id,
                    "store_id": source_order.store_id if source_order else None,
                    "title": redact(item.title or ""),
                    "content": redact(item.content or ""),
                    "fault_code": item.fault_code or "",
                    "device_type": item.device_type or "",
                    "fault_tags": list(item.fault_tags or []),
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1

            for manual in db.query(ManualCodeEntry).yield_per(200):
                row = {
                    "source": "manual",
                    "manual_id": manual.id,
                    "store_id": None,
                    "manual_name": manual.manual_name or "",
                    "error_code": manual.error_code or "",
                    "title": manual.title or "",
                    "description": redact(manual.description or ""),
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1

            faqs = db.query(ConsultFaq).filter(ConsultFaq.status == "PUBLISHED")
            if store_id is not None:
                faqs = faqs.filter(ConsultFaq.store_id == store_id)
            for faq in faqs.yield_per(200):
                row = {
                    "source": "faq",
                    "faq_id": faq.id,
                    "store_id": faq.store_id,
                    "title": redact(faq.title or ""),
                    "content": redact(faq.content or ""),
                }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1
    finally:
        db.close()
    return n
