"""Verify inline repository references against indexed file metadata."""
import re

from codelens.models import CitationCheck, FileRecord


def normalize_path(path: str) -> str:
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def verify_citations(text: str, files_by_path: dict[str, FileRecord]) -> tuple[list[CitationCheck], float]:
    # Strip fenced code blocks so code excerpts (e.g. Python slices or example strings)
    # are not mistaken for inline answer citations.
    prose = re.sub(r"```[\s\S]*?```", "", text)
    checks = []
    seen = set()
    for match in re.finditer(r"\[([^\[\]\r\n]+?):(-?[0-9]+)(?:-(-?[0-9]+))?\]", prose):
        path = normalize_path(match[1])
        first, last = int(match[2]), int(match[3] or match[2])
        key = path, first, last
        if key in seen:
            continue
        seen.add(key)
        file = files_by_path.get(path)
        valid = file is not None and 1 <= first <= last <= file.line_count
        reason = "" if valid else ("File not indexed" if file is None else "Invalid line range")
        checks.append(CitationCheck(raw=match[0], file_path=path, start_line=first,
                                    end_line=last, valid=valid, reason=reason))
    return checks, sum(c.valid for c in checks) / len(checks) if checks else 1.0
