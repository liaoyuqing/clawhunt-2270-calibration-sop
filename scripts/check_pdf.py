# -*- coding: utf-8 -*-
"""Verify the generated PDF: magic header, real page count, and key text presence.

Usage: python scripts/check_pdf.py <pdf> <source.md>
Exit 0 when all checks pass, 1 otherwise. Prints measured values only.
"""
import os
import re
import sys

from pypdf import PdfReader


REQUIRED_PHRASES = [
    "校准方法",
    "采纳标准",
    "季度复校流程",
    "回滚条件与步骤",
    "变更说明模板",
    "术语表",
]


def main():
    pdf_path = md_path = None
    if len(sys.argv) == 3:
        pdf_path, md_path = sys.argv[1], sys.argv[2]
    elif len(sys.argv) == 2:
        pdf_path = sys.argv[1]
    else:
        print("usage: check_pdf.py <pdf> [source.md]")
        return 2

    failures = []
    with open(pdf_path, "rb") as fh:
        head = fh.read(5)
    size = os.path.getsize(pdf_path)
    print("file=%s" % pdf_path)
    print("size_bytes=%d" % size)
    print("magic=%r" % head.decode("latin-1"))
    if head != b"%PDF-":
        failures.append("missing %PDF- header")
    reader = PdfReader(pdf_path)
    pages = len(reader.pages)
    print("page_count=%d" % pages)
    if pages < 3:
        failures.append("page count %d < 3" % pages)
    text = "".join((p.extract_text() or "") for p in reader.pages)
    norm = re.sub(r"\s+", "", text)
    print("extracted_chars=%d" % len(text))
    for phrase in REQUIRED_PHRASES:
        hit = phrase in text or re.sub(r"\s+", "", phrase) in norm
        print("phrase[%s]=%s" % (phrase, "HIT" if hit else "MISS"))
        if not hit:
            failures.append("phrase missing in PDF: %s" % phrase)
    if md_path:
        with open(md_path, "r", encoding="utf-8") as fh:
            md = fh.read()
        md_norm = re.sub(r"\s+", "", md)
        cover = len(norm) / float(len(md_norm)) if md_norm else 0.0
        print("md_chars=%d" % len(md_norm))
        print("coverage_ratio=%.4f" % cover)
        if cover < 0.90:
            failures.append("PDF text coverage %.4f below 0.90 of markdown" % cover)
    if failures:
        print("RESULT: FAIL")
        for f in failures:
            print("  - %s" % f)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())