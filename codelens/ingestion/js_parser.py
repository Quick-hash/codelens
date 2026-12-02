"""Lightweight JS/TS declaration extraction using masked text and balanced delimiters."""

from __future__ import annotations

import re
from bisect import bisect_right

from codelens.models import CodeChunk, FileRecord


_IDENT = r"[A-Za-z_$][\w$]*"
_LEXEME = re.compile(
    r"//[^\r\n]*|/\*[\s\S]*?(?:\*/|\Z)|"
    r"""'(?:\\[\s\S]|[^'\\\r\n])*'|"(?:\\[\s\S]|[^"\\\r\n])*"|"""
    r"`(?:\\[\s\S]|[^`\\])*`|"
    # A regex literal in expression position may contain unbalanced braces.
    r"(?:(?<=[(=,:;!&|?\[])|(?<==>)|(?<=return\s))\s*"
    r"/(?![/*])(?:\\[^\r\n]|\[(?:\\[^\r\n]|[^\]\\\r\n])*\]|[^/\\[\r\n])+/[a-z]*"
)
_IMPORT = re.compile(
    rf"""(?<![\w$.])(?:require\s*\(\s*|import\s*|"""
    rf"""(?:import|export)\b\s*(?:type\s+)?(?:{_IDENT}\s*,\s*)?"""
    rf"""(?:\{{[^{{}}]*\}}|\*(?:\s+as\s+{_IDENT})?|{_IDENT})\s*from\s*)"""
    r"""(?P<quote>['"])(?P<path>[^'"\r\n]*)(?P=quote)"""
)
_DECL = re.compile(
    rf"(?<![\w$.])(?:export\s+(?:default\s+)?)?"
    rf"(?:(?P<class>class)\s+|(?P<function>(?:async\s+)?function)\s*\*?\s*)"
    rf"(?P<name>{_IDENT})|(?<![\w$.])export\s+(?:const|let)\s+"
    rf"(?P<arrow>{_IDENT})\s*=\s*(?:async\s+)?"
)
_BRANCH = re.compile(r"\b(?:if|for|while|switch|case|catch)\b|&&|\|\||\?\?|\?(?!\.)")
_SPACE = re.compile(r"\s*")


def _mask(match: re.Match) -> str:
    token = match[0]
    if token.startswith(("//", "/*")):
        return re.sub(r"[^\r\n]", " ", token)
    if token.lstrip().startswith("/"):
        return re.sub(r"\S", "~", token)
    # Keep literal boundaries, offsets and line endings visible to the scanner.
    return token[0] + re.sub(r"[^\r\n]", "~", token[1:-1]) + token[-1]


def _delimiters(code: str) -> dict[int, int]:
    pairs = {}
    stack = []
    closing = {")": "(", "]": "[", "}": "{"}
    for match in re.finditer(r"[()[\]{}]", code):
        char = match[0]
        if char in "([{":
            stack.append((char, match.start()))
        elif stack and stack[-1][0] == closing[char]:
            _, opening = stack.pop()
            pairs[opening] = match.start()
    return pairs


def _expression_end(code: str, pos: int, pairs: dict[int, int]) -> int:
    start = pos
    while pos < len(code):
        if pos in pairs:
            pos = pairs[pos] + 1
            continue
        char = code[pos]
        if char in ";,})]":
            break
        if char in "\r\n":
            before = code[start:pos].rstrip()
            after = _SPACE.match(code, pos).end()
            if (before and before[-1] not in "+-*/%&|?:.=<>"
                    and code[after:after + 1] not in (".", "?", "+", "&", "|", ":")):
                break
        pos += 1
    return start + len(code[start:pos].rstrip())


def _declaration(code: str, match: re.Match, pairs: dict[int, int]) -> tuple[int, int] | None:
    """Return the exclusive signature and declaration ends."""
    pos = match.end()
    if match["arrow"]:
        # Skip balanced parameter lists (including defaults with nested arrows).
        if code[pos:pos + 1] == "<":
            generic = re.match(r"<[^;{}]*?>\s*(?=\()", code[pos:])
            if generic is None:
                return None
            pos += generic.end()
        if code[pos:pos + 1] == "(" and pos in pairs:
            pos = pairs[pos] + 1
        else:
            param = re.match(_IDENT, code[pos:])
            if param is None:
                return None
            pos += param.end()
        pos = _SPACE.match(code, pos).end()
        if code[pos:pos + 1] == ":":
            pos += 1
            while pos < len(code) and not code.startswith("=>", pos):
                if code[pos] in ";=":
                    return None
                pos = pairs.get(pos, pos) + 1
        if not code.startswith("=>", pos):
            return None
        signature_end = pos + 2
        body = _SPACE.match(code, signature_end).end()
        if code[body:body + 1] == "{":
            return (signature_end, pairs[body] + 1) if body in pairs else None
        end = _expression_end(code, body, pairs)
        return (signature_end, end) if end > body else None

    if match["function"]:
        params = code.find("(", pos)
        if params not in pairs or ";" in code[pos:params]:
            return None
        pos = pairs[params] + 1
    while pos < len(code):
        char = code[pos]
        if char == "{" and pos in pairs:
            end = pairs[pos] + 1
            # A TypeScript object return type may directly precede the body.
            following = _SPACE.match(code, end).end()
            if match["function"] and code[following:following + 1] == "{":
                pos = following
                continue
            return pos, end
        if char in ";{}":
            break
        pos = pairs.get(pos, pos) + 1
    return None


def _complexity(code: str) -> int:
    return 1 + sum(m[0] != "??" for m in _BRANCH.finditer(code))


def parse_js_file(file_path: str, content: str, language: str = "javascript") -> tuple[FileRecord, list[CodeChunk]]:
    code = _LEXEME.sub(_mask, content)
    imports = []
    import_lines = []
    for match in _IMPORT.finditer(code):
        imports.append(content[match.start("path"):match.end("path")])
        import_lines.append(content[match.start():match.end()] + (")" if match[0].startswith("require") else ""))
    imports = list(dict.fromkeys(imports))
    starts = [0, *(m.end() for m in re.finditer(r"\r\n|\r|\n", content))]
    pairs = _delimiters(code)
    chunks = []
    end = 0
    for match in _DECL.finditer(code):
        if match.start() < end:
            continue
        span = _declaration(code, match, pairs)
        if span is None:
            continue
        signature_end, end = span
        start = match.start()
        name = match["name"] or match["arrow"]
        first, last = bisect_right(starts, start), bisect_right(starts, end - 1)
        chunks.append(CodeChunk(
            chunk_id=f"{file_path}::{name}::{first}-{last}", file_path=file_path,
            language=language, symbol_name=name, symbol_type="class" if match["class"] else "function",
            start_line=first, end_line=last, signature=content[start:signature_end].strip(),
            content=content[start:end], complexity=_complexity(code[signature_end:end]), imports=imports,
        ))
    line_count = len(content.splitlines())
    record = FileRecord(file_path=file_path, language=language, line_count=line_count,
                        size_bytes=len(content.encode("utf-8")), content=content,
                        imports=imports, symbols=[c.symbol_name for c in chunks],
                        complexity=_complexity(code))
    last = max(1, line_count)
    overview = "\n".join([*import_lines, *(c.signature for c in chunks)]) if chunks else content
    module = CodeChunk(chunk_id=f"{file_path}::<module>::1-{last}", file_path=file_path,
                       language=language, symbol_name="<module>", symbol_type="module",
                       start_line=1, end_line=last, content=overview, imports=imports,
                       complexity=record.complexity)
    return record, [module, *chunks]
