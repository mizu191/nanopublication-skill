#!/usr/bin/env python3
"""Build a reproducible page/paragraph index for evidence grounding.

Examples:
  python index_pdf.py paper.pdf --source-id S1 --out pages.jsonl --manifest source-manifest.json
  python index_pdf.py extracted.txt --source-id S1 --out pages.jsonl --manifest source-manifest.json

PDF input requires the preinstalled Poppler `pdftotext` executable. Text input
uses form-feed page separators. No paper metadata or scientific values are inferred.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def paragraphs_for(source_id, page, text):
    chunks = re.split(r"\n[ \t]*\n+", text.replace("\r\n", "\n").replace("\r", "\n"))
    result = []
    for chunk in chunks:
        if not chunk.strip():
            continue
        number = len(result) + 1
        result.append({
            "paragraph_id": f"{source_id}:p{page}:para{number}",
            "paragraph": number,
            "text": chunk.strip("\n"),
        })
    return result


def extract_pdf(path):
    executable = shutil.which("pdftotext")
    if not executable:
        raise RuntimeError("pdftotext not found; use the platform PDF text tool or OCR")
    proc = subprocess.run(
        [executable, "-layout", "-enc", "UTF-8", str(path), "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode:
        raise RuntimeError("pdftotext failed: " + proc.stderr.decode("utf-8", "replace").strip())
    return proc.stdout.decode("utf-8", "replace"), "pdftotext -layout -enc UTF-8"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("--source-id", default="S1")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    if not args.document.is_file():
        parser.error(f"document not found: {args.document}")

    raw = args.document.read_bytes()
    source_hash = sha256_bytes(raw)
    if args.document.suffix.lower() == ".pdf":
        text, extractor = extract_pdf(args.document)
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            print("ERROR: text input must be UTF-8", file=sys.stderr)
            return 1
        extractor = "utf-8-text"

    pages = text.replace("\r\n", "\n").replace("\r", "\n").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    if not pages:
        print("ERROR: no pages extracted", file=sys.stderr)
        return 1
    empty_pages = [i for i, page in enumerate(pages, 1) if not page.strip()]
    if len(empty_pages) == len(pages):
        print("ERROR: document has no text layer; OCR is required", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as handle:
        for number, text_page in enumerate(pages, 1):
            row = {
                "source_id": args.source_id,
                "page": number,
                "text": text_page,
                "paragraphs": paragraphs_for(args.source_id, number, text_page),
            }
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "source_id": args.source_id,
        "filename": args.document.name,
        "access_path": str(args.document),
        "sha256": source_hash,
        "page_count": len(pages),
        "text_sha256": sha256_bytes(text.encode("utf-8")),
        "text_extraction": extractor,
        "empty_pages": empty_pages,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "notes": "Page/paragraph index only; bibliographic metadata not inferred.",
    }
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    if empty_pages:
        print(f"WARN: pages without text: {empty_pages}", file=sys.stderr)
    print(f"OK: source={args.source_id}; pages={len(pages)}; "
          f"out={args.out}; manifest={args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
