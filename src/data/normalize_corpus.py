#!/usr/bin/env python3
"""
normalize_corpus.py
AI Avatar — Corpus Normalization v0.1

Creates normalized primary-text derivatives from immutable raw Project Gutenberg
sources using an APPROVED source-specific manifest.

Academic-safety properties:
- never writes to data/sources/raw/
- verifies raw hashes against acquisition_manifest_v0.1.csv when available
- fails if a start/end boundary is absent or ambiguous
- removes only explicitly approved boundary/editorial regions
- extracts structurally identifiable Xenophon/Dakyns note paragraphs to sidecars
- preserves source wording and inline note markers
- writes a detailed normalization output manifest with SHA-256 hashes

No canonical citation mapping is invented here.
"""

from __future__ import annotations
import argparse, csv, hashlib, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

GUTENBERG_START_RE = re.compile(
    r"^\s*\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
GUTENBERG_END_RE = re.compile(
    r"^\s*\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# A paragraph is treated as a separate editorial note only when it begins with
# an isolated numbered-note form. This is deliberately conservative.
PAREN_NOTE_RE = re.compile(r"^\s*\(\d+\)\s+")
BRACKET_NOTE_RE = re.compile(r"^\s*\[Footnote\s+\d+\s*:", re.IGNORECASE)

def parse_args():
    p=argparse.ArgumentParser(description="Normalize approved AI Avatar source corpus.")
    p.add_argument("--raw-dir", type=Path, default=Path("data/sources/raw"))
    p.add_argument("--inventory", type=Path, default=Path("data/sources/manifests/source_inventory_v0.1.csv"))
    p.add_argument("--acquisition-manifest", type=Path, default=Path("data/sources/manifests/acquisition_manifest_v0.1.csv"))
    p.add_argument("--normalization-manifest", type=Path, default=Path("data/sources/manifests/normalization_manifest_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("data/sources/normalized"))
    p.add_argument("--report-dir", type=Path, default=Path("results/normalization"))
    return p.parse_args()

def load_csv(path: Path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def sha256_bytes(b: bytes):
    return hashlib.sha256(b).hexdigest()

def sha256_file(path: Path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def decode(payload: bytes):
    for enc in ("utf-8-sig","utf-8","cp1252"):
        try: return payload.decode(enc),enc
        except UnicodeDecodeError: pass
    raise UnicodeError("Unable to decode raw source safely.")

def find_source(raw_dir:Path, sid:str)->Path:
    m=list(raw_dir.rglob(f"{sid}.txt"))
    if len(m)!=1:
        raise RuntimeError(f"{sid}: expected exactly one raw file, found {len(m)}")
    return m[0]

def extract_gutenberg_body(text:str)->str:
    s=list(GUTENBERG_START_RE.finditer(text))
    e=list(GUTENBERG_END_RE.finditer(text))
    if len(s)!=1 or len(e)!=1:
        raise RuntimeError(f"Expected one Gutenberg START and END marker, got {len(s)} and {len(e)}")
    if e[0].start() <= s[0].end():
        raise RuntimeError("Gutenberg END marker occurs before START marker.")
    return text[s[0].end():e[0].start()]

def unique_regex_boundary(text:str, pattern:str, sid:str, label:str):
    rx=re.compile(pattern, re.MULTILINE)
    m=list(rx.finditer(text))
    if len(m)!=1:
        raise RuntimeError(f"{sid}: {label} anchor must match exactly once; matched {len(m)} times. Pattern={pattern!r}")
    return m[0]

def split_paragraphs_preserve(text:str)->List[str]:
    # Normalize line endings only for deterministic processing.
    text=text.replace("\r\n","\n").replace("\r","\n")
    return re.split(r"\n\s*\n", text)

def extract_editorial_notes(text:str)->Tuple[str,List[str]]:
    kept=[]
    notes=[]
    for para in split_paragraphs_preserve(text):
        stripped=para.strip()
        if not stripped:
            continue
        if PAREN_NOTE_RE.match(stripped) or BRACKET_NOTE_RE.match(stripped):
            notes.append(stripped)
        else:
            # Keep source line wrapping; strip only trailing spaces and outer blankness.
            cleaned="\n".join(line.rstrip() for line in para.strip("\n").splitlines())
            kept.append(cleaned)
    primary="\n\n".join(kept).strip()+"\n"
    return primary,notes

def normalize_whitespace_minimally(text:str)->str:
    text=text.replace("\r\n","\n").replace("\r","\n")
    lines=[line.rstrip() for line in text.splitlines()]
    text="\n".join(lines).strip()
    # At most one blank line between source paragraphs.
    text=re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+","\n\n",text)
    return text+"\n"

def word_count(text:str)->int:
    return len(re.findall(r"\b[\w]+(?:[’'\-][\w]+)*\b", text, flags=re.UNICODE))

def main():
    args=parse_args()
    for p in (args.inventory,args.normalization_manifest):
        if not p.exists():
            print(f"ERROR: missing required file: {p}",file=sys.stderr); return 2

    inventory={r["source_id"]:r for r in load_csv(args.inventory)}
    rules=load_csv(args.normalization_manifest)
    acq={r["source_id"]:r for r in load_csv(args.acquisition_manifest)} if args.acquisition_manifest.exists() else {}

    args.out_dir.mkdir(parents=True,exist_ok=True)
    notes_dir=args.out_dir/"editorial_notes"
    notes_dir.mkdir(parents=True,exist_ok=True)
    args.report_dir.mkdir(parents=True,exist_ok=True)

    report=[]
    for rule in rules:
        sid=rule["source_id"].strip()
        if rule.get("review_status","").strip()!="APPROVED_v0.1":
            raise RuntimeError(f"{sid}: normalization rule is not APPROVED_v0.1")

        raw=find_source(args.raw_dir,sid)
        raw_hash=sha256_file(raw)
        expected=(acq.get(sid,{}).get("sha256") or "").strip().lower()
        if expected and raw_hash.lower()!=expected:
            raise RuntimeError(f"{sid}: raw SHA-256 mismatch; refusing to normalize.")

        payload=raw.read_bytes()
        text,encoding=decode(payload)
        body=extract_gutenberg_body(text)

        start=unique_regex_boundary(body,rule["start_anchor_regex"],sid,"start")
        primary=body[start.start():]

        end_mode=rule.get("end_mode","gutenberg_body_end").strip()
        if end_mode=="before_anchor":
            end=unique_regex_boundary(primary,rule["end_anchor_regex"],sid,"end")
            primary=primary[:end.start()]
        elif end_mode!="gutenberg_body_end":
            raise RuntimeError(f"{sid}: unsupported end_mode={end_mode!r}")

        notes=[]
        if rule.get("extract_editorial_notes","").strip().lower()=="yes":
            primary,notes=extract_editorial_notes(primary)
        else:
            primary=normalize_whitespace_minimally(primary)

        out=args.out_dir/f"{sid}.txt"
        out.write_text(primary,encoding="utf-8")

        notes_path=""
        if notes:
            np=notes_dir/f"{sid}__editorial_notes.txt"
            np.write_text("\n\n--- NOTE ---\n\n".join(notes).strip()+"\n",encoding="utf-8")
            notes_path=str(np)

        report.append({
            "source_id":sid,
            "author":inventory.get(sid,{}).get("author",rule.get("author","")),
            "work":inventory.get(sid,{}).get("work",rule.get("work","")),
            "tradition":inventory.get(sid,{}).get("tradition",rule.get("tradition","")),
            "raw_path":str(raw),
            "raw_sha256":raw_hash,
            "raw_encoding":encoding,
            "normalized_path":str(out),
            "normalized_sha256":sha256_file(out),
            "normalized_bytes":out.stat().st_size,
            "normalized_characters":len(primary),
            "normalized_words":word_count(primary),
            "editorial_note_blocks_extracted":len(notes),
            "editorial_notes_path":notes_path,
            "start_anchor_regex":rule["start_anchor_regex"],
            "end_mode":end_mode,
            "end_anchor_regex":rule.get("end_anchor_regex",""),
            "canonical_citation_alignment":rule.get("canonical_citation_alignment",""),
            "normalized_utc":datetime.now(timezone.utc).isoformat(),
            "status":"PASS",
        })
        print(f"{sid}: PASS — {word_count(primary):,} words; {len(notes)} note blocks separated")

    report_path=args.report_dir/"normalization_output_manifest_v0.1.csv"
    with report_path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=report[0].keys())
        w.writeheader(); w.writerows(report)

    total_words=sum(int(r["normalized_words"]) for r in report)
    total_notes=sum(int(r["editorial_note_blocks_extracted"]) for r in report)
    summary=[
        "# Corpus Normalization Summary v0.1","",
        f"- Sources normalized: **{len(report)}**",
        f"- Total normalized words: **{total_words:,}**",
        f"- Editorial note blocks separated: **{total_notes}**",
        f"- Output directory: `{args.out_dir}`",
        f"- Output manifest: `{report_path}`","",
        "All raw source files remain untouched. Canonical citation alignment remains pending.",
    ]
    summary_path=args.report_dir/"normalization_summary_v0.1.md"
    summary_path.write_text("\n".join(summary)+"\n",encoding="utf-8")

    print("\nNormalization complete.")
    print(f"Output manifest: {report_path}")
    print(f"Summary: {summary_path}")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
