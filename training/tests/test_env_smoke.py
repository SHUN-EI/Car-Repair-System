"""环境冒烟：确认显卡可用，且原版 Qwen2.5-7B-Instruct 能按现网问诊提示生成可读中文。

不加载 LoRA，不启动 vLLM，不判断答案对错。未设置 SMOKE_MODEL_DIR 时整组跳过，
避免日常 pytest 去加载权重。

    SMOKE_MODEL_DIR=/models/Qwen2.5-7B-Instruct pytest training/tests/test_env_smoke.py -q
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

MODEL_DIR = os.environ.get("SMOKE_MODEL_DIR", "")
REPO_ROOT = Path(__file__).resolve().parents[2]
GUIDED_AGENT = REPO_ROOT / "backend" / "app" / "agents" / "guided_repair_agent.py"

pytestmark = pytest.mark.skipif(
    not MODEL_DIR,
    reason="未设置 SMOKE_MODEL_DIR，跳过环境冒烟",
)

USER = "2018 款大众速腾，踩刹车有金属摩擦声。资料：检查刹车盘厚度与刹车片剩余量。"


def _consult_system_prompt() -> str:
    """从引导 Agent 源码取出问诊系统提示，避免导入业务进程。"""
    tree = ast.parse(GUIDED_AGENT.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != "GuidedRepairAgent":
            continue
        for stmt in node.body:
            if not isinstance(stmt, ast.Assign):
                continue
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == "CONSULT_CHAT_SYSTEM_PROMPT":
                    prompt = ast.literal_eval(stmt.value)
                    if isinstance(prompt, str) and prompt.strip():
                        return prompt
    raise AssertionError(f"未在 {GUIDED_AGENT} 找到 CONSULT_CHAT_SYSTEM_PROMPT")


@pytest.fixture(scope="module")
def loaded_model():
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    if not torch.cuda.is_available():
        pytest.fail("CUDA 不可用，环境冒烟停止")
    if not Path(MODEL_DIR).is_dir():
        pytest.fail(f"学生权重目录不存在: {MODEL_DIR}")
    tokenizer = transformers.AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
    model = transformers.AutoModelForCausalLM.from_pretrained(
        MODEL_DIR,
        torch_dtype=torch.bfloat16,
        device_map="auto",
    )
    model.eval()
    return torch, tokenizer, model


def test_cuda_sees_gpu():
    torch = pytest.importorskip("torch")
    assert torch.cuda.is_available()
    assert torch.cuda.get_device_name(0)


def test_student_generates_chinese(loaded_model):
    torch, tokenizer, model = loaded_model
    messages = [
        {"role": "system", "content": _consult_system_prompt()},
        {"role": "user", "content": USER},
    ]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=256, do_sample=False)
    reply = tokenizer.decode(
        output[0][inputs["input_ids"].shape[1]:],
        skip_special_tokens=True,
    ).strip()
    assert reply
    assert re.search(r"[\u4e00-\u9fff]", reply)
