#!/usr/bin/env python3
"""samples.py -- 本机人写范文库（local human-written sample library）。

EXAMPLES.tsv 存的是句子级反例与人话改写，审稿时能指出“这句坏”；它答不了
“整篇人写的报告长什么样”。本模块补的就是这一层：把评审通过、作者本人认可
的完整文档收在本地，作为 brief / review / natural 的语感参照。

存放位置与格式：
  WRITING_SAMPLES_DIR 环境变量指定根目录，默认 <repo>/examples/
  <根>/index.tsv            索引，列：id scene file source note date
  <根>/<scene>/<name>.md    范文正文，由 `ws sample add` 复制进来

样例内容只存在于安装者自己的机器上。仓库的 .gitignore 忽略 examples/，
所以收集别人或自己的真实报告不会带来隐私问题；换机器时这份资料不跟着走。
"""
from __future__ import annotations

import csv
import os
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRITING_DIR = HERE.parent

FIELDS = ["id", "scene", "file", "source", "note", "date"]
MAX_DOC_BYTES = 200_000
DOC_CHAR_CAP = 4000          # 单篇注入上限（字符）
DEFAULT_BUDGET = 12_000      # 单次注入总上限（字符）


def samples_dir() -> Path:
    env = os.environ.get("WRITING_SAMPLES_DIR")
    return Path(env).expanduser() if env else WRITING_DIR / "examples"


def index_path() -> Path:
    return samples_dir() / "index.tsv"


def load_index() -> list[dict[str, str]]:
    path = index_path()
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f, delimiter="\t") if row.get("file")]


def save_index(rows: list[dict[str, str]]) -> None:
    path = index_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def next_id(rows: list[dict[str, str]]) -> str:
    nums = [int(m.group(1)) for r in rows if (m := re.match(r"S(\d+)$", r.get("id", "")))]
    return f"S{max(nums, default=0) + 1:03d}"


def _slug(stem: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", stem).strip("-")
    return (cleaned or "sample")[:60]


def add(src: Path, scene: str, source: str = "", note: str = "") -> dict[str, str]:
    """把一篇认可过的文档收进本地范文库，返回写入索引的那一行。"""
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(src)
    if src.stat().st_size > MAX_DOC_BYTES:
        raise ValueError(f"{src} 超过 {MAX_DOC_BYTES // 1000} KB，请先裁剪")
    text = src.read_text(encoding="utf-8", errors="ignore")
    if len(text) < 400:
        raise ValueError(f"{src} 只有 {len(text)} 字符，太短，收进范文库没有参照价值")

    rows = load_index()
    sample_id = next_id(rows)
    target_dir = samples_dir() / scene
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"{time.strftime('%Y-%m-%d')}-{_slug(src.stem)}.md"
    target = target_dir / name
    n = 2
    while target.exists():
        target = target_dir / f"{name[:-3]}-{n}.md"
        n += 1
    target.write_text(text, encoding="utf-8")

    row = {
        "id": sample_id,
        "scene": scene,
        "file": str(target.relative_to(samples_dir())),
        "source": source,
        "note": note,
        "date": time.strftime("%Y-%m-%d"),
    }
    rows.append(row)
    save_index(rows)
    return row


def remove(sample_id: str) -> tuple[bool, str]:
    """按编号删除；正文文件同时删除。返回 (是否删掉, 说明)。"""
    rows = load_index()
    keep = [r for r in rows if r["id"] != sample_id]
    gone = [r for r in rows if r["id"] == sample_id]
    if not gone:
        return False, f"没有编号 {sample_id}"
    save_index(keep)
    for r in gone:
        try:
            (samples_dir() / r["file"]).unlink()
        except OSError:
            pass
    return True, f"已删除 {sample_id}（{gone[0]['file']}）"


def pick(scene: str, max_docs: int = 2) -> list[tuple[dict[str, str], str]]:
    """取该场景最近的若干篇范文；读不到正文的跳过。"""
    out = []
    for row in sorted(load_index(), key=lambda r: r.get("date", ""), reverse=True):
        if row.get("scene") != scene:
            continue
        try:
            text = (samples_dir() / row["file"]).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        out.append((row, text[:DOC_CHAR_CAP]))
        if len(out) >= max_docs:
            break
    return out


def prompt_block(scene: str, budget: int = DEFAULT_BUDGET, max_docs: int = 2) -> str:
    """拼成注入提示词的 Markdown 片段；本地没有范文时返回空串。"""
    picked = pick(scene, max_docs=max_docs)
    if not picked:
        return ""
    blocks, used = [], 0
    for row, text in picked:
        head = f"## 范文 {row['id']}（{row['file']}）"
        if row.get("note"):
            head += f"\n参照理由：{row['note']}"
        body = f"{head}\n\n{text.strip()}"
        if used + len(body) > budget:
            break
        blocks.append(body)
        used += len(body)
    if not blocks:
        return ""
    return (
        "# 本机人写范文（作者本人认可的成稿，只作语感参照，不构成规则）\n\n"
        "读的时候看三件事：标题怎么起、段落怎么开头、事实与判断怎么排。"
        "不要照抄内容，也不要把范文里的领域事实带进稿件。\n\n" + "\n\n---\n\n".join(blocks)
    )


def describe() -> str:
    """给 ws sample list 输出的位置说明。"""
    return f"{samples_dir()}/index.tsv（{len(load_index())} 篇）"
