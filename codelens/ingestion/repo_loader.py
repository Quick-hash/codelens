"""Resolve repository sources and load supported files into semantic chunks."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from codelens.config import Settings
from codelens.ingestion.js_parser import parse_js_file
from codelens.ingestion.python_parser import parse_python_file
from codelens.models import CodeChunk, FileRecord, RepoSummary


IGNORED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".pytest_tmp",
    ".mypy_cache", ".ruff_cache", ".tox", ".eggs", "htmlcov", "dist", "build",
    ".codelens_cache", ".ask-sol", ".idea", ".vscode",
}
SUPPORTED_EXTS = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript",
    ".tsx": "typescript", ".mjs": "javascript", ".cjs": "javascript", ".md": "markdown",
}
_GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)/([A-Za-z0-9_.-]+)")


def is_github_url(source: str) -> bool:
    match = _GITHUB.fullmatch(source)
    return bool(match and match[2].removesuffix(".git") not in {"", ".", ".."})


def _source_id(source: str) -> str:
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]


def resolve_repo_source(source: str, cache_dir: Path) -> tuple[Path, str]:
    """Return the local root and canonical source used for repository identity."""
    if not is_github_url(source):
        if "://" in source or not source:
            raise ValueError("Expected a local directory or an HTTPS GitHub repository URL")
        root = Path(source).expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(root)
        if not root.is_dir():
            raise NotADirectoryError(root)
        return root, str(root)

    clean_url = source.removesuffix(".git")
    cache_dir = cache_dir.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / _source_id(clean_url)
    if not target.is_dir():
        # Publish only a finished clone. Concurrent readers never see a partial checkout.
        with TemporaryDirectory(dir=cache_dir) as staging:
            checkout = Path(staging) / "checkout"
            subprocess.run(["git", "clone", "--depth", "1", "--", clean_url, str(checkout)], check=True)
            try:
                checkout.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    return target, clean_url


def _markdown(file_path: str, content: str) -> tuple[FileRecord, list[CodeChunk]]:
    lines = content.splitlines(keepends=True)
    sections = []
    fence = ""
    for index, line in enumerate(lines):
        fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
        if fence_match:
            marker, tail = fence_match.groups()
            if not fence:
                fence = marker
            elif marker.startswith(fence) and not tail.strip():
                fence = ""
        heading = re.match(r"^ {0,3}##(?:[ \t]+(.*)|\s*$)", line)
        if heading and not fence:
            sections.append((index, (heading[1] or "").strip() or "<section>"))
    if not sections or sections[0][0] != 0:
        sections.insert(0, (0, Path(file_path).stem))
    chunks = []
    for (index, name), end in zip(sections, [i for i, _ in sections[1:]] + [len(lines)]):
        first, last = index + 1, max(1, end)
        chunks.append(CodeChunk(
            chunk_id=f"{file_path}::{name}::{first}-{last}", file_path=file_path,
            language="markdown", symbol_name=name, symbol_type="document",
            start_line=first, end_line=last, content="".join(lines[index:end]),
        ))
    record = FileRecord(file_path=file_path, language="markdown", line_count=len(lines),
                        size_bytes=len(content.encode("utf-8")), content=content)
    return record, chunks


def load_repository(source: str, cache_dir: Path | None = None, max_file_bytes: int = 250_000
                    ) -> tuple[RepoSummary, list[FileRecord], list[CodeChunk]]:
    root, origin = resolve_repo_source(source, cache_dir or Settings().cache_dir)
    resolved_root = root.resolve()
    files = []
    chunks = []
    for directory, dirs, names in os.walk(root):
        kept_dirs = []
        for d in sorted(dirs):
            if d in IGNORED_DIRS:
                continue
            dir_path = Path(directory) / d
            try:
                if dir_path.is_symlink() or not dir_path.resolve().is_relative_to(resolved_root):
                    continue
            except OSError:
                continue
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        for name in sorted(names):
            path = Path(directory) / name
            language = SUPPORTED_EXTS.get(path.suffix.lower())
            if language is None or path.is_symlink() or not path.is_file():
                continue
            try:
                resolved_file = path.resolve()
                if not resolved_file.is_relative_to(resolved_root):
                    continue
                flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                fd = os.open(path, flags)
            except OSError:
                continue
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > max_file_bytes:
                    continue
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    data = stream.read(max_file_bytes + 1)
            finally:
                os.close(fd)
            if len(data) > max_file_bytes or re.search(rb"[\x00-\x08\x0e-\x1f\x7f]", data):
                continue
            content = data.decode("utf-8", errors="replace")
            file_path = path.relative_to(root).as_posix()
            if language == "python":
                record, parsed = parse_python_file(file_path, content)
            elif language == "markdown":
                record, parsed = _markdown(file_path, content)
            else:
                record, parsed = parse_js_file(file_path, content, language)
            record.size_bytes = len(data)
            files.append(record)
            chunks.extend(parsed)
    name = origin.rsplit("/", 1)[-1] if is_github_url(origin) else root.name
    summary = RepoSummary(repo_id=_source_id(origin), name=name, source=origin,
                          root_path=str(root), file_count=len(files), chunk_count=len(chunks),
                          edge_count=0, languages=dict(Counter(f.language for f in files)),
                          total_lines=sum(f.line_count for f in files))
    return summary, files, chunks
