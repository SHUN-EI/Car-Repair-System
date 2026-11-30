"""数据准备不连数据库、不加载模型。"""
from training.data_prep.redact import keep_log_signals, redact
from training.data_prep.samples import build_from_raw, check_sample, split_rows


def test_redact_replaces_phone_and_plate():
    text = redact("车主张伟 13812348000 京A12345 2018 大众速腾", names=["张伟"])
    assert "13812348000" not in text
    assert "京A12345" not in text
    assert "[手机]" in text
    assert "[车牌]" in text
    assert "[客户]" in text
    assert "速腾" in text


def test_log_keeps_error_code_only():
    signals = keep_log_signals("2024-01-01 12:00 SV0436 0xABCDEF01 00 11 22 33 44 55")
    assert "SV0436" in signals
    assert "ABCDEF" not in signals


def test_build_leaves_teacher_gap_and_writes_refuse():
    rows = build_from_raw([
        {
            "source": "work_order",
            "work_order_id": 7,
            "store_id": 1,
            "year": 2018,
            "make": "大众",
            "model": "速腾",
            "fault_description": "踩刹车有金属摩擦声",
            "fault_code": "",
            "solution_steps": "检查刹车盘厚度",
        }
    ])
    consult = next(row for row in rows if row["meta"]["task"] == "consult_chat")
    assert consult["meta"]["needs_teacher"] is True
    assert len(consult["messages"]) == 2
    refuse = [row for row in rows if row["meta"]["task"] == "refuse"]
    assert refuse
    assert check_sample(refuse[0]) == []


def test_published_knowledge_with_three_sections_is_complete():
    content = "【症状】金属摩擦声\n【建议项目】检查刹车盘厚度\n【是否预约】建议预约到店"
    rows = build_from_raw([
        {
            "source": "knowledge",
            "knowledge_id": 3,
            "work_order_id": 7,
            "store_id": 1,
            "title": "刹车异响",
            "content": content,
            "fault_code": "",
            "device_type": "乘用车",
            "fault_tags": ["刹车"],
        }
    ])
    consult = next(row for row in rows if row["id"] == "sft-consult-k3")
    assert consult["meta"]["needs_teacher"] is False
    assert check_sample(consult) == []


def test_price_in_answer_fails_check():
    rows = build_from_raw([
        {
            "source": "knowledge",
            "knowledge_id": 4,
            "work_order_id": 8,
            "store_id": 1,
            "title": "刹车",
            "content": "【症状】异响\n【建议项目】更换，800元\n【是否预约】到店",
            "fault_tags": [],
        }
    ])
    consult = next(row for row in rows if row["id"] == "sft-consult-k4")
    assert "price_in_answer" in check_sample(consult)


def test_same_work_order_stays_together():
    rows = build_from_raw([
        {
            "source": "work_order",
            "work_order_id": 11,
            "store_id": 1,
            "fault_description": "怠速抖动",
            "fault_code": "P0300",
            "solution_steps": "",
        }
    ])
    parts = split_rows([row for row in rows if row["meta"]["work_order_id"] == 11])
    placed = [name for name, items in parts.items() if items]
    assert placed == ["train"] or placed == ["valid"] or placed == ["eval"]
