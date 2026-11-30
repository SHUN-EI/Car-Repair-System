"""把脱敏后的导出行收成 JSONL，做质检，并按工单划开训练与评测。"""
from __future__ import annotations

import json
import re
import zlib
from collections import defaultdict
from typing import Iterable

from training.data_prep.prompts import (
    consult_system_prompt,
    extract_system_prompt,
    guided_system_prompt,
    irrelevant_reply,
    prompt_sha,
)
from training.data_prep.redact import PRICE

CONSULT_MARKS = ("【症状】", "【建议项目】", "【是否预约】")
EXTRACT_KEYS = {"title", "content", "fault_code", "device_type", "fault_tags", "keywords"}

REFUSE_USERS = (
    "今天天气怎么样",
    "帮我查这个月工资",
    "附近有什么好吃的",
)


def clip(text: str, limit: int) -> str:
    return (text or "")[:limit]


def _message_sample(
    sample_id: str,
    store_id: int | None,
    task: str,
    system: str,
    user: str,
    assistant: str | None,
    work_order_id: int | None = None,
    synthetic: bool = False,
) -> dict:
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    if assistant:
        messages.append({"role": "assistant", "content": assistant})
    return {
        "id": sample_id,
        "meta": {
            "store_id": store_id,
            "task": task,
            "work_order_id": work_order_id,
            "prompt_sha": prompt_sha(system),
            "synthetic": synthetic,
            "needs_teacher": not bool(assistant),
        },
        "messages": messages,
    }


def _three_sections(text: str) -> str:
    if all(mark in (text or "") for mark in CONSULT_MARKS):
        return text
    return ""


def build_from_raw(rows: Iterable[dict]) -> list[dict]:
    """由脱敏后的导出行生成候选样本。没有现成合格回复的，助手轮留空，交给教师。"""
    consult = consult_system_prompt()
    guided = guided_system_prompt()
    out: list[dict] = []
    for row in rows:
        kind = row.get("source")
        store_id = row.get("store_id")
        wo = row.get("work_order_id")
        if kind == "work_order":
            vehicle = " ".join(
                str(row.get(key) or "")
                for key in ("year", "make", "model")
                if row.get(key)
            ).strip()
            symptom = " ".join(
                part for part in (row.get("fault_description"), row.get("fault_phenomenon")) if part
            )
            evidence = clip(row.get("solution_steps") or row.get("content") or "", 600)
            user = f"{vehicle}\n故障现象：{symptom}\n故障码：{row.get('fault_code') or '无'}\n\n【知识库参考】\n{evidence}".strip()
            out.append(_message_sample(
                f"sft-consult-{wo}",
                store_id,
                "consult_chat",
                consult,
                user,
                _three_sections(row.get("solution_steps") or ""),
                wo,
            ))
            guide_user = f"{vehicle}\n故障现象：{symptom}\n故障码：{row.get('fault_code') or '无'}\n\n【参考案例】\n{evidence}".strip()
            out.append(_message_sample(
                f"sft-guided-{wo}",
                store_id,
                "guided_json",
                guided,
                guide_user,
                None,
                wo,
            ))
        elif kind == "knowledge":
            content = clip(row.get("content") or "", 1500)
            tags = list(row.get("fault_tags") or [])
            user = (
                f"标题：{row.get('title') or ''}\n"
                f"故障码：{row.get('fault_code') or ''}\n"
                f"设备类型：{row.get('device_type') or ''}\n\n{content}"
            )
            assistant = json.dumps(
                {
                    "title": row.get("title") or "",
                    "content": row.get("content") or "",
                    "fault_code": row.get("fault_code") or "",
                    "device_type": row.get("device_type") or "",
                    "fault_tags": tags,
                    "keywords": tags[:5],
                },
                ensure_ascii=False,
            )
            sample = _message_sample(
                f"sft-extract-k{row.get('knowledge_id')}",
                store_id,
                "extract_kb",
                extract_system_prompt(),
                user,
                assistant,
                wo,
            )
            sample["meta"]["keywords_from"] = "fault_tags"
            out.append(sample)
            if _three_sections(row.get("content") or ""):
                out.append(_message_sample(
                    f"sft-consult-k{row.get('knowledge_id')}",
                    store_id,
                    "consult_chat",
                    consult,
                    f"【知识库参考】\n{clip(content, 600)}",
                    row.get("content") or "",
                    wo,
                ))
        elif kind == "manual":
            user = (
                f"手册：{row.get('manual_name') or ''}\n"
                f"错误码：{row.get('error_code') or ''}\n"
                f"标题：{row.get('title') or ''}\n"
                f"{clip(row.get('description') or '', 800)}"
            )
            out.append(_message_sample(
                f"sft-manual-{row.get('manual_id')}",
                store_id,
                "retrieve_qa",
                "只根据给出的手册片段回答，并注明出处。片段不足时写知识库未覆盖。不要写片段里没有的价格。",
                user,
                None,
                None,
            ))
        elif kind == "faq":
            out.append(_message_sample(
                f"sft-faq-{row.get('faq_id')}",
                store_id,
                "retrieve_qa",
                "只根据给出的已发布客服知识回答。知识不足时说明未覆盖。",
                f"标题：{row.get('title') or ''}\n{clip(row.get('content') or '', 800)}",
                _three_sections(row.get("content") or "") or None,
                None,
            ))
    reply = irrelevant_reply()
    for index, question in enumerate(REFUSE_USERS, 1):
        out.append(_message_sample(
            f"sft-refuse-{index}",
            None,
            "refuse",
            consult,
            question,
            reply,
            None,
        ))
    return out


def check_sample(row: dict) -> list[str]:
    """返回这条样本的问题列表。助手轮为空表示还要教师补写，不算错误。"""
    errors: list[str] = []
    blob = json.dumps(row, ensure_ascii=False)
    if re.search(r"1[3-9]\d{9}", blob):
        errors.append("phone_leak")
    messages = row.get("messages") or []
    if len(messages) < 2 or messages[0].get("role") != "system" or messages[1].get("role") != "user":
        errors.append("missing_prompt")
        return errors
    assistant = ""
    if len(messages) >= 3 and messages[-1].get("role") == "assistant":
        assistant = messages[-1].get("content") or ""
    if not assistant:
        return errors
    if PRICE.search(assistant):
        errors.append("price_in_answer")
    task = (row.get("meta") or {}).get("task")
    if task == "consult_chat" and not all(mark in assistant for mark in CONSULT_MARKS):
        errors.append("consult_sections")
    if task == "refuse" and assistant != irrelevant_reply():
        errors.append("refuse_mismatch")
    if task == "guided_json":
        try:
            data = json.loads(assistant)
            if not {"message", "options", "status"} <= set(data):
                errors.append("guided_fields")
        except json.JSONDecodeError:
            errors.append("guided_json")
    if task == "extract_kb":
        try:
            data = json.loads(assistant)
            if not EXTRACT_KEYS <= set(data):
                errors.append("extract_fields")
        except json.JSONDecodeError:
            errors.append("extract_json")
    return errors


def check_rows(rows: Iterable[dict]) -> dict:
    bad = []
    needs_teacher = 0
    for row in rows:
        if row.get("meta", {}).get("needs_teacher"):
            needs_teacher += 1
        issues = check_sample(row)
        if issues:
            bad.append({"id": row.get("id"), "issues": issues})
    return {"needs_teacher": needs_teacher, "bad": bad}


def _bucket(group_id: str) -> str:
    slot = zlib.adler32(group_id.encode("utf-8")) % 10
    if slot == 0:
        return "eval"
    if slot == 1:
        return "valid"
    return "train"


def split_rows(rows: list[dict]) -> dict[str, list[dict]]:
    """同一 work_order_id 的样本进同一个集合。0 进评测，1 进验证，其余进训练。"""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        wo = (row.get("meta") or {}).get("work_order_id")
        key = f"wo:{wo}" if wo is not None else f"id:{row.get('id')}"
        groups[key].append(row)
    out = {"train": [], "valid": [], "eval": []}
    for key, items in groups.items():
        out[_bucket(key)].extend(items)
    return out
