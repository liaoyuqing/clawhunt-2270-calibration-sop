# -*- coding: utf-8 -*-
"""Render PDF page images (PNG) as visual evidence.

Usage: python scripts/render_png.py <pdf> <out_dir> [max_pages]
Exit 0 on success. Prints real PNG magic + pixel dimensions per output.
"""
import os
import sys

try:
    import fitz
except ImportError:
    print("PyMuPDF (fitz) is required to render PNG evidence")
    sys.exit(2)


def main():
    if len(sys.argv) < 3:
        print("usage: render_png.py <pdf> <out_dir> [max_pages]")
        return 2
    pdf_path, out_dir = sys.argv[1], sys.argv[2]
    max_pages = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    os.makedirs(out_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    count = min(max_pages, doc.page_count)
    for i in range(count):
        page = doc.load_page(i)
        pix = page.get_pixmap(dpi=110)
        out = os.path.join(out_dir, "page-%02d.png" % (i + 1))
        pix.save(out)
        with open(out, "rb") as fh:
            magic = fh.read(8)
        print("wrote=%s bytes=%d magic=%s size=%dx%d" % (
            out, os.path.getsize(out), magic.hex(), pix.width, pix.height))
        if magic[:8] != bytes.fromhex("89504e470d0a1a0a"):
            print("ERROR: not a real PNG file")
            return 1
    doc.close()
    print("RESULT: PASS pages_rendered=%d" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())