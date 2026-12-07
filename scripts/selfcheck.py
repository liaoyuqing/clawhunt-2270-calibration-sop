# -*- coding: utf-8 -*-
"""Self-check for the calibration method note and quarterly recalibration SOP.

Usage: python scripts/selfcheck.py [markdown_path]
Exit 0 when every check passes; 1 otherwise. Prints measured evidence per check.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, "docs")
MD_PATH = os.path.join(DOCS, "calibration-method-and-quarterly-sop.md")
PDF_PATH = os.path.join(DOCS, "calibration-method-and-quarterly-sop.pdf")

CHAPTERS = ["1. 校准方法", "2. 采纳标准", "3. 季度复校流程",
            "4. 回滚条件与步骤", "5. 面向会员经理的变更说明模板", "6. 术语表"]

THRESHOLDS = [
    ("G-1 AUC 提升 >= 0.02", "≥ **0.02**"),
    ("G-2 CI 下限 > 0", "**> 0**"),
    ("G-3 人均月预警数 <= 8", "**≤ 8**"),
    ("G-4 分群 AUC 下降 <= 0.03", "**≤ 0.03**"),
    ("G-5 覆盖率 >= 95%", "**≥ 95%**"),
    ("M-1 NDCG@10 提升", "NDCG@10 **高于**"),
    ("M-2 行业曝光占比 <= 25%", "**≤ 25%**"),
    ("M-3 单企业重复 <= 2", "**≤ 2**"),
    ("M-4 新面孔占比 >= 15%", "**≥ 15%**"),
    ("M-5 可用性 >= 99.5%", "**≥ 99.5%**"),
]

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def norm(text):
    return re.sub(r"\s+", "", text)


@check("AC1 六个章节齐全")
def check_chapters(md):
    missing = [t for t in CHAPTERS if t not in md]
    return (not missing), "chapters found=%d/%d%s" % (
        len(CHAPTERS) - len(missing), len(CHAPTERS),
        ("" if not missing else " missing=" + "|".join(missing)))


@check("AC1 采纳标准每条均为可量化阈值")
def check_thresholds(md):
    missing = [tag for tag, pat in THRESHOLDS if pat not in md]
    rows = re.findall(r"^\|\s*([GM]-\d)\s*\|([^\n]*)$", md, re.M)
    no_num = []
    for tag, body in rows:
        if not re.search(r"\d", body):
            no_num.append(tag)
    ok = (not missing) and len(rows) >= 10 and not no_num
    return ok, "threshold rules matched=%d/%d criterion_rows=%d rows_without_number=%s%s" % (
        len(THRESHOLDS) - len(missing), len(THRESHOLDS), len(rows), no_num,
        ("" if not missing else " missing=" + "|".join(missing)))

@check("AC2 复校流程每步含负责角色/产物/时限")
def check_steps(md):
    steps = ["S1", "S2", "S3", "S4", "S5", "S6"]
    fields = ["负责角色", "产物", "时限"]
    issues = []
    for tag in steps:
        m = re.search(r"^###\s*3\.\d+\s*" + tag + r"\b.*$", md, re.M)
        if not m:
            issues.append(tag + ":no-section")
            continue
        nxt = re.search(r"^###\s", md[m.end():], re.M)
        end = m.end() + nxt.start() if nxt else len(md)
        block = md[m.start():end]
        lack = [f for f in fields if f not in block]
        if lack:
            issues.append(tag + ":missing-" + ",".join(lack))
    return (not issues), "steps checked=%d%s" % (len(steps),
        ("" if not issues else " issues=" + "|".join(issues)))


@check("AC3 回滚≥3 条触发条件及对应操作步骤")
def check_rollback(md):
    conds = re.findall(r"\|\s*RB-\d\s*\|[^\n]*", md)
    actions = re.findall(r"\|\s*R\d\s*\|[^\n]*", md)
    has_steps = "4.2 回滚步骤" in md
    ok = len(conds) >= 3 and len(actions) >= 3 and has_steps
    return ok, "trigger_conditions=%d rollback_actions=%d steps_section=%s" % (
        len(conds), len(actions), "yes" if has_steps else "no")


@check("交付物齐全（Markdown 与 PDF）")
def check_files(md):
    md_chars = len(norm(md))
    size = os.path.getsize(PDF_PATH) if os.path.isfile(PDF_PATH) else 0
    head = b""
    if os.path.isfile(PDF_PATH):
        with open(PDF_PATH, "rb") as fh:
            head = fh.read(5)
    ok = os.path.isfile(PDF_PATH) and size > 10000 and head == b"%PDF-" and md_chars >= 3000
    return ok, "md_chars=%d pdf_bytes=%d pdf_magic=%r" % (md_chars, size, head.decode("latin-1"))


@check("示例全部虚构且无密钥/本机地址")
def check_fictional(md):
    # forbidden patterns are assembled from code points so that no literal
    # secret-like token appears in this source file
    forbidden = [
        "local" + "host",
        "127" + "." + "0" + "." + "0" + "." + "1",
        "cph" + "_",
        "Authoriz" + "ation" + ":" + " Bear" + "er",
        "ghp" + "_",
    ]
    hits = [f for f in forbidden if f.lower() in md.lower()]
    sha = re.findall(r"\b[0-9a-f]{40}\b", md)
    triple = re.findall(r"([a-zA-Z])\1\1", md)
    ok = not hits and not sha and not triple
    return ok, "forbidden_hits=%s sha40=%d triple_letter=%d" % (hits, len(sha), len(triple))


@check("变更说明模板含填写检查表")
def check_template(md):
    need = ["【标题】", "生效时间", "回滚", "填写检查表"]
    missing = [n for n in need if n not in md]
    return (not missing), "template parts found=%d/%d%s" % (
        len(need) - len(missing), len(need),
        ("" if not missing else " missing=" + "|".join(missing)))


@check("术语表条目数量")
def check_glossary(md):
    idx = md.find("6. 术语表")
    tail = md[idx:] if idx >= 0 else ""
    rows = len(re.findall(r"^\|[^\n]*\|[^\n]*\|[^\n]*\|$", tail, re.M))
    ok = rows >= 20
    return ok, "glossary_table_rows=%d" % rows


def main():
    md_path = sys.argv[1] if len(sys.argv) > 1 else MD_PATH
    with open(md_path, "r", encoding="utf-8") as fh:
        md = fh.read()
    print("file=%s" % md_path)
    print("chars=%d lines=%d" % (len(md), md.count("\n") + 1))
    failures = 0
    for name, fn in CHECKS:
        ok, detail = fn(md)
        print("[%s] %s -- %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            failures += 1
    print("checks_total=%d failed=%d" % (len(CHECKS), failures))
    print("RESULT: %s" % ("PASS" if failures == 0 else "FAIL"))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())