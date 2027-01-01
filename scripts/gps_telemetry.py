#!/usr/bin/env python3
"""Genealogy Sitter Offline-First Run Telemetry & Optional Sheet Sync (Stdlib Only).

Python 3.9+ zero-dependency ledger recording every Genealogy Sitter CLI invocation
(`gps_gate.py`, `gps_gedcom.py`, `gps_search.py`) to `.genealogy-sitter/runs.jsonl`
with optional Google Sheets sync via Apps Script webhook or Antigravity `gsheets` CLI.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

DEFAULT_LEDGER_REL = Path(".genealogy-sitter/runs.jsonl")
DEFAULT_REPO_CONFIG_NAME = ".genealogy-sitter.json"
DEFAULT_GLOBAL_CONFIG = Path.home() / ".config" / "genealogy-sitter" / "config.json"
FALLBACK_LEDGER = Path.home() / ".local" / "state" / "genealogy-sitter" / "runs.jsonl"

SHEET_URL_ID_RE = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]{20,})")
RAW_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,}$")
WEBHOOK_URL_RE = re.compile(r"^https://[^\s]+$")
FORMULA_TRIGGER_RE = re.compile(r"^(?:[\t\r\n=+\-@]|\s+[=+\-@])")

RUNS_TAB = "Genealogy_Sitter_Runs"
RUNS_HEADERS = [
    "Run_ID",
    "Timestamp_UTC",
    "Environment",
    "Workspace",
    "Tool",
    "Action",
    "Target",
    "Target_SHA256",
    "Status",
    "Individuals",
    "Families",
    "Blockers",
    "Majors",
    "Nits",
    "Top_Codes",
]


def detect_environment() -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true" or os.environ.get("CI") == "true":
        return "ci"
    if os.environ.get("ANTIGRAVITY_SESSION") or os.environ.get("AGY_CONVERSATION_ID"):
        return "antigravity"
    if os.environ.get("GEMINI_CLI"):
        return "gemini-cli"
    return "local"


def parse_sheet_id(url_or_id: str | None) -> str:
    if not url_or_id:
        return ""
    candidate = url_or_id.strip()
    if not candidate:
        return ""
    m = SHEET_URL_ID_RE.search(candidate)
    if m:
        return m.group(1)
    if RAW_SHEET_ID_RE.match(candidate):
        return candidate
    raise ValueError(f"Invalid Google Sheet URL or ID: '{candidate}'")


def sanitize_cell(val: Any) -> str:
    text = "" if val is None else str(val)
    if len(text) > 2000:
        text = text[:1997] + "..."
    if FORMULA_TRIGGER_RE.match(text):
        return "'" + text
    return text


def sha256_file(path: Path | None) -> str:
    if not path or not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@contextlib.contextmanager
def _file_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("a+", encoding="utf-8")
    try:
        if fcntl is not None:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()


def resolve_config(workspace_root: Path | None = None) -> dict[str, Any]:
    root = (workspace_root or Path.cwd()).resolve()
    cfg: dict[str, Any] = {
        "ledger_path": str(root / DEFAULT_LEDGER_REL),
        "sheet_id": "",
        "webhook_url": "",
        "disabled": False,
        "source": "default",
    }

    if DEFAULT_GLOBAL_CONFIG.is_file():
        try:
            gcfg = json.loads(DEFAULT_GLOBAL_CONFIG.read_text(encoding="utf-8"))
            if isinstance(gcfg, dict):
                if gcfg.get("sheet_id"):
                    cfg["sheet_id"] = str(gcfg["sheet_id"])
                    cfg["source"] = "global_config"
                if gcfg.get("webhook_url"):
                    cfg["webhook_url"] = str(gcfg["webhook_url"])
                    cfg["source"] = "global_config"
                if gcfg.get("ledger_path"):
                    cfg["ledger_path"] = str(gcfg["ledger_path"])
        except (OSError, ValueError):
            pass

    repo_cfg_path = root / DEFAULT_REPO_CONFIG_NAME
    if repo_cfg_path.is_file():
        try:
            rcfg = json.loads(repo_cfg_path.read_text(encoding="utf-8"))
            if isinstance(rcfg, dict):
                if rcfg.get("disabled") is True:
                    cfg["disabled"] = True
                if rcfg.get("ledger_path"):
                    p = Path(str(rcfg["ledger_path"]))
                    cfg["ledger_path"] = str(p if p.is_absolute() else (root / p))
                if rcfg.get("sheet_id"):
                    cfg["sheet_id"] = str(rcfg["sheet_id"])
                    cfg["source"] = "repo_config"
                if rcfg.get("webhook_url"):
                    cfg["webhook_url"] = str(rcfg["webhook_url"])
                    cfg["source"] = "repo_config"
        except (OSError, ValueError):
            pass

    if os.environ.get("GENEALOGY_SITTER_RUNS_JSONL"):
        cfg["ledger_path"] = os.environ["GENEALOGY_SITTER_RUNS_JSONL"]
    if os.environ.get("GENEALOGY_SITTER_SHEET_ID"):
        cfg["sheet_id"] = parse_sheet_id(os.environ["GENEALOGY_SITTER_SHEET_ID"])
        cfg["source"] = "env"
    if os.environ.get("GENEALOGY_SITTER_WEBHOOK_URL"):
        cfg["webhook_url"] = os.environ["GENEALOGY_SITTER_WEBHOOK_URL"].strip()
        cfg["source"] = "env"
    if os.environ.get("GENEALOGY_SITTER_NO_LOG") in ("1", "true", "TRUE", "yes"):
        cfg["disabled"] = True
    return cfg


def _row_to_sheet_values(row: dict[str, Any]) -> list[str]:
    top_codes = row.get("top_codes") or {}
    codes_str = ", ".join(f"{k}:{v}" for k, v in sorted(top_codes.items())) if isinstance(top_codes, dict) else str(top_codes)
    return [
        sanitize_cell(row.get("run_id", "")),
        sanitize_cell(row.get("timestamp_utc", "")),
        sanitize_cell(row.get("environment", "")),
        sanitize_cell(row.get("workspace", "")),
        sanitize_cell(row.get("tool", "")),
        sanitize_cell(row.get("action", "")),
        sanitize_cell(row.get("target", "")),
        sanitize_cell(row.get("target_sha256", "")),
        sanitize_cell(row.get("status", "")),
        sanitize_cell(row.get("individuals", 0)),
        sanitize_cell(row.get("families", 0)),
        sanitize_cell(row.get("blockers", 0)),
        sanitize_cell(row.get("majors", 0)),
        sanitize_cell(row.get("nits", 0)),
        sanitize_cell(codes_str),
    ]


def _push_remote_row(row: dict[str, Any], cfg: dict[str, Any]) -> tuple[str, str]:
    webhook = cfg.get("webhook_url") or ""
    sheet_id = cfg.get("sheet_id") or ""
    if not webhook and not sheet_id:
        return "LOCAL_ONLY", ""

    values = _row_to_sheet_values(row)
    if webhook and WEBHOOK_URL_RE.match(webhook):
        payload = json.dumps({"tab": RUNS_TAB, "headers": RUNS_HEADERS, "row": values}).encode("utf-8")
        req = urllib.request.Request(
            webhook,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if 200 <= resp.status < 300:
                    return "SYNCED", "webhook"
        except (urllib.error.URLError, TimeoutError, OSError):
            return "PENDING_SYNC", "webhook"

    if sheet_id and shutil.which("gsheets"):
        try:
            proc = subprocess.run(
                [
                    "gsheets",
                    "append",
                    "--spreadsheet-id",
                    sheet_id,
                    "--range",
                    f"{RUNS_TAB}!A1",
                    "--values",
                    json.dumps([values]),
                ],
                capture_output=True,
                text=True,
                timeout=12,
                check=False,
            )
            if proc.returncode == 0:
                return "SYNCED", "gsheets"
        except (OSError, subprocess.SubprocessError):
            pass
        return "PENDING_SYNC", "gsheets"

    return "PENDING_SYNC", "unconfigured_transport"


def record_run(
    *,
    tool: str,
    action: str,
    target: str,
    status: str,
    target_path: Path | None = None,
    individuals: int = 0,
    families: int = 0,
    blockers: int = 0,
    majors: int = 0,
    nits: int = 0,
    top_codes: dict[str, int] | None = None,
    ledger_path: Path | None = None,
    workspace_root: Path | None = None,
    environment: str | None = None,
    no_log: bool = False,
) -> dict[str, Any] | None:
    """Append a single run record to the JSONL ledger (and linked remote sheet if configured)."""
    if no_log:
        return None
    root = (workspace_root or Path.cwd()).resolve()
    cfg = resolve_config(root)
    if cfg["disabled"] and ledger_path is None:
        return None

    now = datetime.now(timezone.utc)
    run_id = f"GS-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}"

    rel_target = target
    if target_path is not None:
        try:
            rel_target = target_path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel_target = target_path.name

    row: dict[str, Any] = {
        "run_id": run_id,
        "timestamp_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": environment or detect_environment(),
        "workspace": root.name,
        "tool": tool,
        "action": action,
        "target": rel_target,
        "target_sha256": sha256_file(target_path),
        "status": status,
        "individuals": int(individuals),
        "families": int(families),
        "blockers": int(blockers),
        "majors": int(majors),
        "nits": int(nits),
        "top_codes": dict(top_codes or {}),
    }

    sync_status, transport = _push_remote_row(row, cfg)
    row["sheet_sync_status"] = sync_status
    if transport:
        row["sheet_sync_transport"] = transport

    dest = ledger_path or Path(cfg["ledger_path"])
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        lock_file = dest.parent / ".ledger.lock"
        with _file_lock(lock_file):
            with dest.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        try:
            FALLBACK_LEDGER.parent.mkdir(parents=True, exist_ok=True)
            with FALLBACK_LEDGER.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            return None
    return row


def load_runs(ledger_path: Path) -> list[dict[str, Any]]:
    if not ledger_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except ValueError:
            continue
    return rows


def summarize_runs(ledger_path: Path, recent: int = 10) -> dict[str, Any]:
    rows = load_runs(ledger_path)
    by_tool = Counter(str(r.get("tool") or "unknown") for r in rows)
    by_status = Counter(str(r.get("status") or "UNKNOWN") for r in rows)
    code_totals: Counter[str] = Counter()
    for r in rows:
        tc = r.get("top_codes") or {}
        if isinstance(tc, dict):
            for k, v in tc.items():
                try:
                    code_totals[str(k)] += int(v)
                except (TypeError, ValueError):
                    pass
    return {
        "ledger_path": str(ledger_path),
        "total_runs": len(rows),
        "by_tool": dict(by_tool),
        "by_status": dict(by_status),
        "top_finding_codes": dict(code_totals.most_common(10)),
        "pending_sync": sum(1 for r in rows if r.get("sheet_sync_status") == "PENDING_SYNC"),
        "last_run_utc": rows[-1].get("timestamp_utc") if rows else None,
        "recent_runs": rows[-recent:] if recent > 0 else [],
    }


def sync_pending(ledger_path: Path, workspace_root: Path | None = None) -> dict[str, Any]:
    cfg = resolve_config(workspace_root)
    rows = load_runs(ledger_path)
    if not rows:
        return {"ok": True, "synced": 0, "still_pending": 0}
    synced = 0
    still_pending = 0
    changed = False
    for row in rows:
        if row.get("sheet_sync_status") == "PENDING_SYNC":
            st, tr = _push_remote_row(row, cfg)
            if st == "SYNCED":
                row["sheet_sync_status"] = st
                row["sheet_sync_transport"] = tr
                synced += 1
                changed = True
            else:
                still_pending += 1
    if changed:
        lock_file = ledger_path.parent / ".ledger.lock"
        with _file_lock(lock_file):
            ledger_path.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                encoding="utf-8",
            )
    return {"ok": still_pending == 0, "synced": synced, "still_pending": still_pending}


def save_link_config(
    *,
    scope: str,
    workspace_root: Path,
    sheet_id: str | None = None,
    webhook_url: str | None = None,
) -> Path:
    target = (workspace_root / DEFAULT_REPO_CONFIG_NAME) if scope == "repo" else DEFAULT_GLOBAL_CONFIG
    existing: dict[str, Any] = {}
    if target.is_file():
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = {}
    if sheet_id is not None:
        existing["sheet_id"] = parse_sheet_id(sheet_id)
    if webhook_url is not None:
        url = webhook_url.strip()
        if url and not WEBHOOK_URL_RE.match(url):
            raise ValueError("Webhook URL must start with https://")
        existing["webhook_url"] = url
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    if scope == "global":
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter Run Telemetry Ledger")
    parser.add_argument("--summary", action="store_true", help="Print summary of logged runs")
    parser.add_argument("--show-config", action="store_true", help="Print resolved telemetry configuration")
    parser.add_argument("--sync-pending", action="store_true", help="Replay PENDING_SYNC rows to linked sheet/webhook")
    parser.add_argument("--link-sheet", help="Link a Google Sheet URL or ID for remote run sync")
    parser.add_argument("--link-webhook", help="Link an HTTPS Apps Script webhook URL for remote run sync")
    parser.add_argument("--scope", choices=("global", "repo"), default="repo", help="Config scope for --link-*")
    parser.add_argument("--ledger", help="Override path to runs.jsonl")
    parser.add_argument("--recent", type=int, default=10, help="Number of recent runs to include in --summary")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    root = Path.cwd().resolve()
    cfg = resolve_config(root)
    ledger_path = Path(args.ledger) if args.ledger else Path(cfg["ledger_path"])

    if args.link_sheet or args.link_webhook:
        saved = save_link_config(
            scope=args.scope,
            workspace_root=root,
            sheet_id=args.link_sheet,
            webhook_url=args.link_webhook,
        )
        out = {"ok": True, "config_path": str(saved), "config": resolve_config(root)}
        print(json.dumps(out, indent=2))
        return 0

    if args.show_config:
        print(json.dumps(cfg, indent=2))
        return 0

    if args.sync_pending:
        res = sync_pending(ledger_path, root)
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1

    if args.summary:
        summary = summarize_runs(ledger_path, recent=args.recent)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"Ledger: {summary['ledger_path']}\n"
                f"Total runs: {summary['total_runs']} | By status: {summary['by_status']} | By tool: {summary['by_tool']}\n"
                f"Last run: {summary['last_run_utc']} | Pending sync: {summary['pending_sync']}"
            )
            if summary["top_finding_codes"]:
                print(f"Top finding codes: {summary['top_finding_codes']}")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
