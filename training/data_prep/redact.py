"""训练文本脱敏。身份信息换成占位符，维修语义保留。"""
from __future__ import annotations

import re

PLATE = re.compile(r"[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼][A-Z][A-Z0-9]{5,6}")
VIN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
PHONE = re.compile(r"1[3-9]\d{9}")
IDNO = re.compile(r"\b\d{17}[\dXx]\b")
HEX_LINE = re.compile(r"(?:0x)?[0-9A-Fa-f]{8,}(?:[\s,]+(?:0x)?[0-9A-Fa-f]{2,}){3,}")
PRICE = re.compile(r"\d+(?:\.\d+)?\s*元")


def redact(text: str, names: list[str] | None = None) -> str:
    """去掉车牌、VIN、手机、证件、长十六进制和给定姓名。空文本返回空串。"""
    if not text:
        return ""
    text = PLATE.sub("[车牌]", text)
    text = VIN.sub("[VIN]", text)
    text = PHONE.sub("[手机]", text)
    text = IDNO.sub("[证件]", text)
    text = HEX_LINE.sub("[日志十六进制已删除]", text)
    for name in names or []:
        if name and len(name) >= 2:
            text = text.replace(name, "[客户]")
    return text


def keep_log_signals(log_text: str, names: list[str] | None = None) -> str:
    """日志只留前 500 字里的错误码和信号词，不保留整段十六进制。"""
    clipped = redact((log_text or "")[:500], names)
    clipped = HEX_LINE.sub("", clipped)
    codes = re.findall(r"\b[A-Z]{1,4}\d{3,5}\b", clipped)
    if not codes:
        return ""
    return " ".join(dict.fromkeys(codes))
