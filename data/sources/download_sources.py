#!/usr/bin/env python3
"""Reproducibly acquire the initial Socratic source corpus from Project Gutenberg.

v0.2 fixes the obsolete Gutenberg plain-text URL pattern used in v0.1.
It preserves downloaded bytes unchanged, calculates SHA-256 hashes, records
the resolved URL, and tries documented fallback URL patterns if needed.

This script does NOT normalize, strip headers, split, chunk, or otherwise
modify source content.
"""

from __future__ import annotations

import csv
import hashlib
import pathlib
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

HERE = pathlib.Path(__file__).resolve().parent
INVENTORY = HERE / "manifests" / "source_inventory_v0.1.csv"
RAW = HERE / "raw"
LOG = HERE / "manifests" / "acquisition_manifest_v0.1.csv"

USER_AGENT = (
    "Mozilla/5.0 (compatible; AI-Avatar-Academic-Project/0.2; "
    "+source-acquisition)"
)

MIN_BYTES = 1000


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def target_path(row: dict[str, str]) -> pathlib.Path:
    author = row["author"].strip().lower()
    if author == "plato":
        subdir = "plato_jowett"
    elif author == "xenophon":
        subdir = "xenophon_dakyns"
    else:
        subdir = author.replace(" ", "_")
    return RAW / subdir / f'{row["source_id"]}.txt'


def candidate_urls(row: dict[str, str]) -> list[str]:
    gid = row["gutenberg_id"].strip()
    candidates = [
        row.get("plain_text_url", "").strip(),
        f"https://www.gutenberg.org/cache/epub/{gid}/pg{gid}.txt",
        f"https://www.gutenberg.org/files/{gid}/{gid}-8.txt",
        f"https://www.gutenberg.org/files/{gid}/{gid}.txt",
    ]
    seen = set()
    result = []
    for url in candidates:
        if url and url not in seen:
            seen.add(url)
            result.append(url)
    return result


def fetch(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/plain,text/*;q=0.9,*/*;q=0.1",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        payload = response.read()

    if len(payload) < MIN_BYTES:
        raise ValueError(f"response too small: {len(payload)} bytes")

    # Lightweight sanity check only; raw bytes are still preserved unchanged.
    head = payload[:4096].lower()
    if b"project gutenberg" not in head:
        raise ValueError("response does not look like a Project Gutenberg text file")

    return payload


def main() -> int:
    if not INVENTORY.exists():
        print(f"Inventory not found: {INVENTORY}", file=sys.stderr)
        return 2

    with INVENTORY.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("Inventory is empty.", file=sys.stderr)
        return 2

    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "plato_jowett").mkdir(parents=True, exist_ok=True)
    (RAW / "xenophon_dakyns").mkdir(parents=True, exist_ok=True)

    log_rows = []

    for row in rows:
        dest = target_path(row)
        dest.parent.mkdir(parents=True, exist_ok=True)

        status = ""
        error = ""
        resolved_url = ""
        attempted_urls = []
        size = 0
        digest = ""

        try:
            if dest.exists() and dest.stat().st_size >= MIN_BYTES:
                status = "already_present"
                size = dest.stat().st_size
                digest = sha256_file(dest)
                resolved_url = row.get("plain_text_url", "")
            else:
                # Remove any stale zero-byte/partial file from an earlier run.
                if dest.exists():
                    dest.unlink()

                last_error = None
                payload = None

                for url in candidate_urls(row):
                    attempted_urls.append(url)
                    try:
                        payload = fetch(url)
                        resolved_url = url
                        break
                    except Exception as exc:
                        last_error = exc

                if payload is None:
                    raise RuntimeError(
                        f"all download candidates failed; last error: {last_error!r}"
                    )

                # Atomic-ish write: write temporary file, then replace.
                tmp = dest.with_suffix(dest.suffix + ".part")
                tmp.write_bytes(payload)
                tmp.replace(dest)

                status = "downloaded"
                size = dest.stat().st_size
                digest = sha256_file(dest)
                time.sleep(0.4)

        except Exception as exc:
            status = "error"
            error = repr(exc)
            if dest.exists() and dest.stat().st_size == 0:
                dest.unlink()

        log_rows.append({
            "source_id": row["source_id"],
            "catalog_url": row.get("catalog_url", ""),
            "resolved_url": resolved_url,
            "attempted_urls": " | ".join(attempted_urls),
            "local_path": str(dest.relative_to(HERE.parent.parent.parent)),
            "status": status,
            "bytes": size,
            "sha256": digest,
            "acquired_utc": datetime.now(timezone.utc).isoformat(),
            "error": error,
        })

        detail = f" [{resolved_url}]" if resolved_url else ""
        print(f'{row["source_id"]}: {status} ({size} bytes){detail}')
        if error:
            print(f"  error: {error}")

    with LOG.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=log_rows[0].keys())
        writer.writeheader()
        writer.writerows(log_rows)

    failures = [r for r in log_rows if r["status"] == "error"]
    if failures:
        print(f"\nCompleted with {len(failures)} download error(s). See {LOG}.")
        return 1

    print(f"\nAcquisition complete: {len(log_rows)}/{len(log_rows)} sources acquired.")
    print(f"Manifest: {LOG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
