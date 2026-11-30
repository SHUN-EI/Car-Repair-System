"""从业务源码读取现网系统提示，避免训练样本和线上常量各写一份。"""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GUIDED_AGENT = REPO_ROOT / "backend" / "app" / "agents" / "guided_repair_agent.py"
RETRIEVAL_FLOW = REPO_ROOT / "backend" / "app" / "rag" / "retrieval_flow.py"
EXTRACTOR = REPO_ROOT / "backend" / "app" / "agents" / "knowledge_extractor.py"
EXPERT_AGENT = REPO_ROOT / "backend" / "app" / "agents" / "expert_repair_agent.py"
ANSWER_GENERATOR = REPO_ROOT / "backend" / "app" / "agents" / "answer_generator.py"
RETRIEVAL_AGENT = REPO_ROOT / "backend" / "app" / "agents" / "retrieval_agent.py"


def _class_string(path: Path, class_name: str, attr: str) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != class_name:
            continue
        for stmt in node.body:
            if not isinstance(stmt, ast.Assign):
                continue
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == attr:
                    value = ast.literal_eval(stmt.value)
                    if isinstance(value, str) and value.strip():
                        return value
    raise LookupError(f"未在 {path} 的 {class_name}.{attr} 找到字符串")


def _module_string(path: Path, name: str) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == name:
                value = ast.literal_eval(node.value)
                if isinstance(value, str) and value.strip():
                    return value
    raise LookupError(f"未在 {path} 找到 {name}")


def extract_system_prompt() -> str:
    """取出知识抽取函数里的 system_prompt 字面量。"""
    tree = ast.parse(EXTRACTOR.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "_invoke_extraction":
            continue
        for stmt in node.body:
            if not isinstance(stmt, ast.Assign):
                continue
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == "system_prompt":
                    value = ast.literal_eval(stmt.value)
                    if isinstance(value, str) and value.strip():
                        return value
    raise LookupError(f"未在 {EXTRACTOR} 找到抽取用 system_prompt")


def consult_system_prompt() -> str:
    return _class_string(GUIDED_AGENT, "GuidedRepairAgent", "CONSULT_CHAT_SYSTEM_PROMPT")


def expert_first_prompt() -> str:
    return _class_string(EXPERT_AGENT, "ExpertRepairAgent", "FIRST_ROUND_PROMPT")


def expert_next_prompt() -> str:
    return _class_string(EXPERT_AGENT, "ExpertRepairAgent", "NEXT_STEP_PROMPT")


def retrieve_system_prompt() -> str:
    return _class_string(ANSWER_GENERATOR, "AnswerGenerator", "SYSTEM_PROMPT")


def tool_choice_system_prompt() -> str:
    """取出检索决策提示，并把最多轮数写成现网的 5。"""
    tree = ast.parse(RETRIEVAL_AGENT.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "_think":
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Assign):
                continue
            for target in sub.targets:
                if not isinstance(target, ast.Name) or target.id != "system_prompt":
                    continue
                if not isinstance(sub.value, ast.JoinedStr):
                    continue
                parts: list[str] = []
                for piece in sub.value.values:
                    if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                        parts.append(piece.value)
                    else:
                        parts.append("5")
                text = "".join(parts).strip()
                if text:
                    return text
    raise LookupError(f"未在 {RETRIEVAL_AGENT} 找到检索决策提示")


def guided_system_prompt() -> str:
    return _class_string(GUIDED_AGENT, "GuidedRepairAgent", "SYSTEM_PROMPT")


def irrelevant_reply() -> str:
    return _module_string(RETRIEVAL_FLOW, "REPAIR_IRRELEVANT_REPLY")


def prompt_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
