#!/usr/bin/env python3
"""Genealogy Sitter Compare-and-Swap (CAS) Lock & Derivative Surface Manifest Guard.

Zero-dependency Python 3.9+ CLI (stdlib only) supporting:
  --init-lock        Initialize a sync_lock.json lease file for a canonical graph/GEDCOM
  --acquire          Acquire exclusive CAS lock verifying expected_sha256 and TTL lease
  --release          Release an active lock owned by --owner
  --build-manifest   Compute SHA-256 digests across canonical and derivative files
  --verify-manifest  Verify derivative files have not drifted from recorded manifest digests
  --batch-plan       Chunk a list of image paths into <=4-image batches for Google Docs safety
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@contextlib.contextmanager
def file_mutex(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    mutex_path = lock_path.with_suffix(".mutex")
    with mutex_path.open("a+", encoding="utf-8") as fh:
        if fcntl is not None:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def init_lock(lock_file: Path, canonical: Path) -> dict[str, Any]:
    digest = sha256_file(canonical) if canonical.is_file() else ""
    payload = {
        "canonical_path": canonical.as_posix(),
        "canonical_sha256": digest,
        "locked_by": None,
        "session_token": None,
        "acquired_utc": None,
        "expires_utc": None,
    }
    with file_mutex(lock_file):
        atomic_write_json(lock_file, payload)
    return {"ok": True, "action": "init-lock", "lock": payload}


def acquire_lock(
    lock_file: Path,
    owner: str,
    expected_sha256: str | None = None,
    ttl_sec: int = 900,
    canonical: Path | None = None,
) -> dict[str, Any]:
    with file_mutex(lock_file):
        if not lock_file.is_file():
            return {"ok": False, "error": f"Lock file does not exist: {lock_file}"}
        state = json.loads(lock_file.read_text(encoding="utf-8"))
        now = utc_now()

        if canonical and canonical.is_file():
            live_sha = sha256_file(canonical)
            if expected_sha256 and live_sha != expected_sha256:
                return {
                    "ok": False,
                    "error": f"CAS SHA-256 mismatch: expected {expected_sha256}, live {live_sha}",
                }
        elif expected_sha256 and state.get("canonical_sha256") != expected_sha256:
            return {
                "ok": False,
                "error": f"CAS lock SHA-256 mismatch: expected {expected_sha256}, recorded {state.get('canonical_sha256')}",
            }

        cur_owner = state.get("locked_by")
        exp_str = state.get("expires_utc")
        if cur_owner and cur_owner != owner and exp_str:
            exp_dt = dt.datetime.fromisoformat(exp_str)
            if exp_dt > now:
                return {
                    "ok": False,
                    "error": f"Lock actively held by '{cur_owner}' until {exp_str}",
                }

        state["locked_by"] = owner
        state["session_token"] = uuid.uuid4().hex[:12]
        state["acquired_utc"] = now.isoformat()
        state["expires_utc"] = (now + dt.timedelta(seconds=ttl_sec)).isoformat()
        atomic_write_json(lock_file, state)
        return {"ok": True, "action": "acquire", "lock": state}


def release_lock(lock_file: Path, owner: str, canonical: Path | None = None) -> dict[str, Any]:
    with file_mutex(lock_file):
        if not lock_file.is_file():
            return {"ok": False, "error": f"Lock file does not exist: {lock_file}"}
        state = json.loads(lock_file.read_text(encoding="utf-8"))
        cur_owner = state.get("locked_by")
        if cur_owner and cur_owner != owner:
            return {"ok": False, "error": f"Cannot release lock held by '{cur_owner}' as '{owner}'"}
        if canonical and canonical.is_file():
            state["canonical_sha256"] = sha256_file(canonical)
        state["locked_by"] = None
        state["session_token"] = None
        state["acquired_utc"] = None
        state["expires_utc"] = None
        atomic_write_json(lock_file, state)
        return {"ok": True, "action": "release", "lock": state}


def build_manifest(canonical: Path, derivatives: list[Path], manifest_file: Path) -> dict[str, Any]:
    entries: dict[str, str] = {}
    for p in [canonical] + derivatives:
        if p.is_file():
            entries[p.as_posix()] = sha256_file(p)
    payload = {
        "generated_utc": utc_now().isoformat(),
        "canonical": canonical.as_posix(),
        "canonical_sha256": entries.get(canonical.as_posix(), ""),
        "files": entries,
    }
    atomic_write_json(manifest_file, payload)
    return {"ok": True, "action": "build-manifest", "manifest": payload}


def verify_manifest(manifest_file: Path) -> dict[str, Any]:
    if not manifest_file.is_file():
        return {"ok": False, "errors": [f"Manifest not found: {manifest_file}"]}
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    errors: list[str] = []
    for path_str, expected in data.get("files", {}).items():
        p = Path(path_str)
        if not p.is_file():
            errors.append(f"Missing surface file: {path_str}")
        else:
            live = sha256_file(p)
            if live != expected:
                errors.append(f"Surface drift in {path_str}: expected {expected[:12]}, got {live[:12]}")
    return {"ok": len(errors) == 0, "checked_files": len(data.get("files", {})), "errors": errors}


def plan_image_batches(images: list[str], max_per_batch: int = 4) -> dict[str, Any]:
    cap = max(1, min(4, max_per_batch))
    batches = [images[i : i + cap] for i in range(0, len(images), cap)]
    return {"total_images": len(images), "max_per_batch": cap, "batch_count": len(batches), "batches": batches}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter CAS Lock & Surface Parity CLI")
    parser.add_argument("--init-lock", action="store_true", help="Initialize sync_lock.json")
    parser.add_argument("--acquire", action="store_true", help="Acquire CAS lock")
    parser.add_argument("--release", action="store_true", help="Release CAS lock")
    parser.add_argument("--build-manifest", action="store_true", help="Build surface SHA-256 manifest")
    parser.add_argument("--verify-manifest", action="store_true", help="Verify surface SHA-256 manifest")
    parser.add_argument("--batch-plan", nargs="+", help="Chunk image paths into <=4-image batches for publishing")
    parser.add_argument("--lock-file", default="sync_lock.json", help="Path to CAS lock JSON")
    parser.add_argument("--manifest-file", default="surface_manifest.json", help="Path to surface manifest JSON")
    parser.add_argument("--canonical", help="Canonical graph or GEDCOM file path")
    parser.add_argument("--derivatives", nargs="*", default=[], help="Derivative surface paths")
    parser.add_argument("--owner", default="local-agent", help="Writer identity for lock")
    parser.add_argument("--ttl-sec", type=int, default=900, help="Lock lease TTL in seconds")
    parser.add_argument("--expected-sha256", help="Expected canonical SHA-256 for CAS check")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    res: dict[str, Any]
    if args.init_lock:
        if not args.canonical:
            print("--canonical is required with --init-lock", file=sys.stderr)
            return 2
        res = init_lock(Path(args.lock_file), Path(args.canonical))
    elif args.acquire:
        res = acquire_lock(
            Path(args.lock_file),
            args.owner,
            expected_sha256=args.expected_sha256,
            ttl_sec=args.ttl_sec,
            canonical=Path(args.canonical) if args.canonical else None,
        )
    elif args.release:
        res = release_lock(
            Path(args.lock_file),
            args.owner,
            canonical=Path(args.canonical) if args.canonical else None,
        )
    elif args.build_manifest:
        if not args.canonical:
            print("--canonical is required with --build-manifest", file=sys.stderr)
            return 2
        res = build_manifest(
            Path(args.canonical),
            [Path(d) for d in args.derivatives],
            Path(args.manifest_file),
        )
    elif args.verify_manifest:
        res = verify_manifest(Path(args.manifest_file))
    elif args.batch_plan is not None:
        res = {"ok": True, **plan_image_batches(args.batch_plan)}
    else:
        parser.print_help()
        return 2

    print(json.dumps(res, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
