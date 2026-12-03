"""Verify the pinned model snapshot.

python -m avatar_demo.verify_model             # structural check + compare with model_manifest.json
python -m avatar_demo.verify_model --write     # create model_manifest.json (first time only)
python -m avatar_demo.verify_model --check-hub # also compare weight SHA-256 with Hugging Face metadata (network)
"""

from __future__ import annotations

import argparse
import json
import sys

from .config import APP_DIR, DemoConfig
from .model_identity import blob_name_mismatches, check_snapshot, compute_manifest, weight_files

MANIFEST = APP_DIR / "model_manifest.json"


def hub_weight_hashes(model_id: str, revision: str) -> dict[str, str]:
    from huggingface_hub import HfApi

    info = HfApi().model_info(model_id, revision=revision, files_metadata=True)
    hashes: dict[str, str] = {}
    for sibling in info.siblings or []:
        if sibling.lfs is not None:
            hashes[sibling.rfilename] = sibling.lfs.sha256
    if not hashes:
        raise RuntimeError(f"No LFS file metadata returned for {model_id}@{revision}")
    return hashes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--write", action="store_true", help="Write model_manifest.json (refuses to overwrite)")
    p.add_argument("--check-hub", action="store_true", help="Compare weight hashes with Hugging Face metadata")
    a = p.parse_args(argv)
    cfg = DemoConfig()
    snap = check_snapshot(cfg.hf_cache, cfg.model_id, cfg.model_revision)
    print(f"Structure OK: {snap}", flush=True)
    print("Hashing all snapshot files (about 8 GB) …", flush=True)
    manifest = {"model_id": cfg.model_id, "model_revision": cfg.model_revision, **compute_manifest(snap)}
    bad = blob_name_mismatches(snap, manifest)
    if bad:
        print(f"FAIL: weight content differs from cache blob name: {bad}", file=sys.stderr)
        return 2
    print(f"Weight shards match their cache blob hashes: {weight_files(snap)}", flush=True)
    if a.check_hub:
        hub = hub_weight_hashes(cfg.model_id, cfg.model_revision)
        for shard in weight_files(snap):
            if hub.get(shard) != manifest["files"][shard]["sha256"]:
                print(f"FAIL: {shard} differs from Hugging Face metadata", file=sys.stderr)
                return 2
        print("Weight hashes match Hugging Face metadata", flush=True)
        manifest["hub_verified"] = True
    if a.write:
        if MANIFEST.exists():
            print(f"Refusing to overwrite {MANIFEST}", file=sys.stderr)
            return 2
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {MANIFEST}", flush=True)
        return 0
    if not MANIFEST.exists():
        print("No model_manifest.json yet; run with --write after the first verified download", file=sys.stderr)
        return 2
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if expected["files"] != manifest["files"] or expected["model_revision"] != cfg.model_revision:
        diff = sorted(
            k
            for k in set(expected["files"]) | set(manifest["files"])
            if expected["files"].get(k) != manifest["files"].get(k)
        )
        print(f"FAIL: snapshot differs from model_manifest.json: {diff}", file=sys.stderr)
        return 2
    print("Snapshot matches model_manifest.json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
