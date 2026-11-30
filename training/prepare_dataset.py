"""训练前数据准备入口。

在仓库根目录运行：

    python training/prepare_dataset.py export --out training/data/raw/sources.jsonl --store-id 1
    python training/prepare_dataset.py build --raw training/data/raw/sources.jsonl --out training/data/clean/candidates.jsonl
    python training/prepare_dataset.py split --src training/data/clean/candidates.jsonl --dest training/data
    python training/prepare_dataset.py teach --src training/data/sft/train.jsonl
    python training/prepare_dataset.py check --paths training/data/sft/train.jsonl training/data/eval/frozen/pack.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.data_prep.export_db import export_sources
from training.data_prep.samples import build_from_raw, check_rows, check_sample, split_rows


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def cmd_export(args: argparse.Namespace) -> None:
    count = export_sources(Path(args.out), args.store_id)
    print(f"exported {count} -> {args.out}")


def cmd_build(args: argparse.Namespace) -> None:
    rows = build_from_raw(_read_jsonl(Path(args.raw)))
    report = check_rows(rows)
    if report["bad"]:
        raise SystemExit(f"候选样本未通过质检: {report['bad'][:5]}")
    _write_jsonl(Path(args.out), rows)
    print(json.dumps({"rows": len(rows), "needs_teacher": report["needs_teacher"]}, ensure_ascii=False))


def cmd_split(args: argparse.Namespace) -> None:
    parts = split_rows(_read_jsonl(Path(args.src)))
    dest = Path(args.dest)
    paths = {
        "train": dest / "sft" / "train.jsonl",
        "valid": dest / "sft" / "valid.jsonl",
        "eval": dest / "eval" / "frozen" / "pack.jsonl",
    }
    for name, path in paths.items():
        _write_jsonl(path, parts[name])
    print(json.dumps({name: len(rows) for name, rows in parts.items()}, ensure_ascii=False))


def cmd_check(args: argparse.Namespace) -> None:
    rows = []
    for raw_path in args.paths:
        rows.extend(_read_jsonl(Path(raw_path)))
    report = check_rows(rows)
    print(json.dumps({"rows": len(rows), "needs_teacher": report["needs_teacher"], "bad": len(report["bad"])}, ensure_ascii=False))
    if report["bad"]:
        print(json.dumps(report["bad"][:10], ensure_ascii=False))
        raise SystemExit(1)


def cmd_teach(args: argparse.Namespace) -> None:
    """只给训练集里助手轮为空的样本补写。评测包不要传给这个命令。"""
    from openai import OpenAI

    client = OpenAI(base_url=args.base_url, api_key="dummy")
    rows = _read_jsonl(Path(args.src))
    filled = 0
    kept: list[dict] = []
    for row in rows:
        if not row.get("meta", {}).get("needs_teacher"):
            kept.append(row)
            continue
        response = client.chat.completions.create(
            model=args.model,
            temperature=0.5,
            messages=row["messages"],
        )
        text = (response.choices[0].message.content or "").strip()
        row["messages"].append({"role": "assistant", "content": text})
        row["meta"]["needs_teacher"] = False
        row["meta"]["synthetic"] = True
        row["meta"]["teacher"] = args.model
        issues = check_sample(row)
        if issues:
            row["messages"].pop()
            row["meta"]["needs_teacher"] = True
            row["meta"]["synthetic"] = False
            row["meta"].pop("teacher", None)
            kept.append(row)
            continue
        kept.append(row)
        filled += 1
    _write_jsonl(Path(args.src), kept)
    print(json.dumps({"filled": filled, "still_open": sum(1 for row in kept if row["meta"]["needs_teacher"])}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="准备汽修本地模型的训练与评测数据")
    sub = parser.add_subparsers(dest="command", required=True)

    export = sub.add_parser("export")
    export.add_argument("--out", required=True)
    export.add_argument("--store-id", type=int, default=None)
    export.set_defaults(func=cmd_export)

    build = sub.add_parser("build")
    build.add_argument("--raw", required=True)
    build.add_argument("--out", required=True)
    build.set_defaults(func=cmd_build)

    split = sub.add_parser("split")
    split.add_argument("--src", required=True)
    split.add_argument("--dest", required=True)
    split.set_defaults(func=cmd_split)

    check = sub.add_parser("check")
    check.add_argument("--paths", nargs="+", required=True)
    check.set_defaults(func=cmd_check)

    teach = sub.add_parser("teach")
    teach.add_argument("--src", required=True)
    teach.add_argument("--base-url", default="http://127.0.0.1:8002/v1")
    teach.add_argument("--model", default="qwen25-14b-teacher")
    teach.set_defaults(func=cmd_teach)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
