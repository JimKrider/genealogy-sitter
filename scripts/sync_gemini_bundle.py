#!/usr/bin/env python3
"""Genealogy Sitter Multi-Surface Bundle Builder & Drift Verifier.

Zero-dependency Python 3.9+ CLI (stdlib only) that:
  --build   Syncs skills/*/SKILL.md -> .agents/skills/*/SKILL.md and builds gemini-sync/
  --verify  Verifies .agents/skills/* and gemini-sync/ match canonical sources byte-for-byte
  --zip     Packages gemini-sync/ into a downloadable zip archive
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

DEFAULT_REPO = "JimKrider/genealogy-sitter"
DEFAULT_BRANCH = "main"
DEFAULT_BUNDLE_DIR = "gemini-sync"

MD_LINK_RE = re.compile(r"(!?\[[^\]]*\])\(([^)]+)\)")
INLINE_CODE_SPLIT_RE = re.compile(r"(`[^`]*`)")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def collect_sources(repo_root: Path) -> list[tuple[str, str, str]]:
    entries: list[tuple[str, str, str]] = []
    if (repo_root / "GEMINI.md").is_file():
        entries.append(("GEMINI.md", "01_GEMINI_CLI_CONTEXT.md", "context"))
    if (repo_root / "docs" / "ARCHITECTURE.md").is_file():
        entries.append(("docs/ARCHITECTURE.md", "doc__ARCHITECTURE.md", "doc"))
    if (repo_root / "agents").is_dir():
        for p in sorted((repo_root / "agents").glob("*.md")):
            entries.append((p.relative_to(repo_root).as_posix(), f"agent__{p.stem}.md", "agent"))
    if (repo_root / "skills").is_dir():
        for p in sorted((repo_root / "skills").glob("*/SKILL.md")):
            entries.append((p.relative_to(repo_root).as_posix(), f"skill__{p.parent.name}.md", "skill"))
    if (repo_root / "resources" / "standards").is_dir():
        for p in sorted((repo_root / "resources" / "standards").glob("*.md")):
            entries.append((p.relative_to(repo_root).as_posix(), f"standard__{p.stem}.md", "standard"))
    return entries


def rewrite_relative_links(text: str, source_path: Path, repo_root: Path, repo: str, branch: str) -> str:
    root_res = repo_root.resolve()

    def repl(match: re.Match[str]) -> str:
        label = match.group(1)
        raw_target = match.group(2).strip()
        if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
            return match.group(0)
        path_part, anchor = raw_target.split("#", 1) if "#" in raw_target else (raw_target, "")
        anchor_suffix = f"#{anchor}" if anchor else ""
        if not path_part:
            return match.group(0)
        resolved = (source_path.parent / path_part).resolve()
        try:
            rel_posix = resolved.relative_to(root_res).as_posix()
        except ValueError:
            return match.group(0)
        if not resolved.exists():
            return match.group(0)
        kind = "tree" if resolved.is_dir() else "blob"
        return f"{label}(https://github.com/{repo}/{kind}/{branch}/{rel_posix}{anchor_suffix})"

    out: list[str] = []
    in_fence = False
    fence_marker = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence and (stripped.startswith("```") or stripped.startswith("~~~")):
            in_fence = True
            fence_marker = stripped[:3]
            out.append(line)
            continue
        if in_fence and stripped.startswith(fence_marker):
            in_fence = False
            fence_marker = ""
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        segs = INLINE_CODE_SPLIT_RE.split(line)
        out.append("".join(s if i % 2 == 1 else MD_LINK_RE.sub(repl, s) for i, s in enumerate(segs)))
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def render_bundle_file(source_rel: str, raw_text: str, repo_root: Path, repo: str, branch: str) -> tuple[str, str]:
    src_sha = sha256_text(raw_text)
    src_url = f"https://github.com/{repo}/blob/{branch}/{source_rel}"
    rewritten = rewrite_relative_links(raw_text, repo_root / source_rel, repo_root, repo, branch)
    banner = (
        "<!-- genealogy-sitter:gemini-sync -->\n"
        f"> **Canonical Source:** [{source_rel}]({src_url})  \n"
        f"> **Source SHA-256:** `{src_sha}`\n\n"
    )
    return banner + rewritten, src_sha


def sync_cloud_skills(repo_root: Path) -> list[str]:
    skills_dir = repo_root / "skills"
    cloud_dir = repo_root / ".agents" / "skills"
    cloud_dir.mkdir(parents=True, exist_ok=True)
    synced: list[str] = []

    expected_stems = {p.name for p in skills_dir.iterdir() if p.is_dir()} if skills_dir.is_dir() else set()
    for existing in list(cloud_dir.iterdir()):
        if existing.is_dir() and existing.name not in expected_stems:
            shutil.rmtree(existing)

    for stem in sorted(expected_stems):
        src_md = skills_dir / stem / "SKILL.md"
        if not src_md.is_file():
            continue
        src_text = src_md.read_text(encoding="utf-8")
        cloud_text = (
            src_text.replace("](../../", "](../../../")
            .replace("`../../", "`../../../")
            .replace(" ../../", " ../../../")
        )
        dst_dir = cloud_dir / stem
        dst_dir.mkdir(parents=True, exist_ok=True)
        (dst_dir / "SKILL.md").write_text(cloud_text, encoding="utf-8")
        synced.append(stem)
    return synced


def build_bundle(repo_root: Path, repo: str, branch: str, bundle_dir_name: str) -> dict[str, Any]:
    synced_skills = sync_cloud_skills(repo_root)
    bundle_dir = repo_root / bundle_dir_name
    if bundle_dir.is_dir():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    sources = collect_sources(repo_root)
    manifest_files: list[dict[str, str]] = []

    for src_rel, b_name, cat in sources:
        raw_text = (repo_root / src_rel).read_text(encoding="utf-8")
        rendered, src_sha = render_bundle_file(src_rel, raw_text, repo_root, repo, branch)
        (bundle_dir / b_name).write_text(rendered, encoding="utf-8")
        manifest_files.append({
            "source_path": src_rel,
            "bundle_file": b_name,
            "category": cat,
            "source_sha256": src_sha,
            "bundle_sha256": sha256_text(rendered),
        })

    start_here = (
        "# Genealogy Sitter Gemini Sync Bundle\n\n"
        f"Canonical repository: https://github.com/{repo}\n\n"
        "Upload the markdown files in this folder to Gemini Gems, NotebookLM, or Google Drive.\n"
    )
    (bundle_dir / "00_START_HERE.md").write_text(start_here, encoding="utf-8")

    manifest = {
        "repository": repo,
        "branch": branch,
        "file_count": len(manifest_files),
        "files": manifest_files,
    }
    (bundle_dir / "sync_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "synced_skills": synced_skills, "bundle_files": len(manifest_files)}


def verify_bundle(repo_root: Path, repo: str, branch: str, bundle_dir_name: str) -> dict[str, Any]:
    errors: list[str] = []
    skills_dir = repo_root / "skills"
    cloud_dir = repo_root / ".agents" / "skills"
    for p in sorted(skills_dir.glob("*/SKILL.md")):
        stem = p.parent.name
        expected = (
            p.read_text(encoding="utf-8")
            .replace("](../../", "](../../../")
            .replace("`../../", "`../../../")
            .replace(" ../../", " ../../../")
        )
        dst = cloud_dir / stem / "SKILL.md"
        if not dst.is_file() or dst.read_text(encoding="utf-8") != expected:
            errors.append(f".agents/skills/{stem}/SKILL.md drifted from skills/{stem}/SKILL.md")

    bundle_dir = repo_root / bundle_dir_name
    for src_rel, b_name, _ in collect_sources(repo_root):
        raw_text = (repo_root / src_rel).read_text(encoding="utf-8")
        expected, _ = render_bundle_file(src_rel, raw_text, repo_root, repo, branch)
        dst = bundle_dir / b_name
        if not dst.is_file() or dst.read_text(encoding="utf-8") != expected:
            errors.append(f"{bundle_dir_name}/{b_name} drifted from {src_rel}")

    return {"ok": len(errors) == 0, "errors": errors}


def zip_bundle(repo_root: Path, bundle_dir_name: str, zip_path: Path) -> dict[str, Any]:
    bundle_dir = repo_root / bundle_dir_name
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(bundle_dir.iterdir()):
            if f.is_file():
                zf.write(f, arcname=f"{bundle_dir_name}/{f.name}")
                count += 1
    return {"ok": True, "zip_path": zip_path.as_posix(), "file_count": count}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genealogy Sitter Bundle Sync & Verifier")
    parser.add_argument("--build", action="store_true", help="Build .agents/skills/* and gemini-sync/*")
    parser.add_argument("--verify", action="store_true", help="Verify .agents/skills/* and gemini-sync/* parity")
    parser.add_argument("--zip", help="Package gemini-sync/ into a zip archive")
    parser.add_argument("--repo-root", default=".", help="Repository root path")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub owner/repo")
    parser.add_argument("--branch", default=DEFAULT_BRANCH, help="Git branch name")
    parser.add_argument("--bundle-dir", default=DEFAULT_BUNDLE_DIR, help="Bundle output directory")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    res: dict[str, Any]
    if args.build:
        res = build_bundle(root, args.repo, args.branch, args.bundle_dir)
    elif args.verify:
        res = verify_bundle(root, args.repo, args.branch, args.bundle_dir)
    elif args.zip:
        res = zip_bundle(root, args.bundle_dir, Path(args.zip))
    else:
        parser.print_help()
        return 2

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(json.dumps(res))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
