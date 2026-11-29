#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import string
from collections.abc import Iterator
from pathlib import Path


AUTO_REPAIRED = "auto-repaired"
LEGACY_REPAIRED = "repaired"
UNVERIFIED = "unverified"
VERIFIED = "verified"
NEEDS_HUMAN_REVIEW = "needs-human-review"


def yaml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def yaml_scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] in {"'", '"'}:
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[1:end]
    return re.split(r"\s+#", value, maxsplit=1)[0].strip().strip("\"'")


def read_frontmatter(text: str) -> tuple[dict[str, str], int, int] | None:
    normalized = text.lstrip("\ufeff")
    offset = len(text) - len(normalized)
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", normalized, flags=re.S)
    if not match:
        return None
    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line or line.lstrip() != line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = yaml_scalar(value)
    return data, offset, offset + match.end()


def frontmatter_value(text: str, key: str) -> str:
    parsed = read_frontmatter(text)
    if parsed is None:
        return ""
    data, _start, _end = parsed
    return data.get(key, "").strip()


def verify_status(text: str) -> str:
    return frontmatter_value(text, "verify_status").lower()


def is_verified(text: str) -> bool:
    return verify_status(text) == VERIFIED


def ensure_field(text: str, key: str, value: str) -> str:
    replacement = f"{key}: {value}"
    parsed = read_frontmatter(text)
    if parsed is None:
        prefix = f"---\n{replacement}\n---\n"
        if text.startswith("\ufeff"):
            return "\ufeff" + prefix + text.lstrip("\ufeff")
        return prefix + ("\n" if text and not text.startswith("\n") else "") + text
    _data, start, end = parsed
    insert_at = text.rfind("---", start, end)
    if insert_at == -1:
        return text
    frontmatter = text[start:insert_at]
    pattern = re.compile(rf"(?m)^{re.escape(key)}:[^\S\r\n]*[^\r\n]*$")
    if pattern.search(frontmatter):
        replaced = False

        def replace_once(match: re.Match[str]) -> str:
            nonlocal replaced
            if replaced:
                return ""
            replaced = True
            return replacement

        return text[:start] + pattern.sub(replace_once, frontmatter) + text[insert_at:]
    insert_at = text.rfind("---", 0, end)
    if insert_at == -1:
        return text
    return text[:insert_at] + replacement + "\n" + text[insert_at:]


def remove_field(text: str, key: str) -> str:
    parsed = read_frontmatter(text)
    if parsed is None:
        return text
    _data, start, end = parsed
    insert_at = text.rfind("---", start, end)
    if insert_at == -1:
        return text
    frontmatter = text[start:insert_at]
    pattern = re.compile(rf"(?m)^{re.escape(key)}:[^\S\r\n]*[^\r\n]*(?:\r?\n)?")
    return text[:start] + pattern.sub("", frontmatter, count=1) + text[insert_at:]


def mark_auto_repaired(text: str, *, needs_review: bool) -> str:
    text = ensure_field(text, "repair_status", AUTO_REPAIRED)
    parsed = read_frontmatter(text)
    if parsed is not None:
        _data, _start, end = parsed
        source_match = re.search(r"(?m)^## Source\s*$", text[end:])
        if source_match:
            source_start = end + source_match.start()
            next_section = re.search(r"(?m)^##\s+", text[source_start + 1 :])
            source_end = source_start + 1 + next_section.start() if next_section else len(text)
            source_section = text[source_start:source_end]
            source_section = re.sub(
                r"(?m)^- Repair status:[^\S\r\n]*(?:raw|repaired)?[^\S\r\n]*$",
                f"- Repair status: {AUTO_REPAIRED}",
                source_section,
                count=1,
            )
            text = text[:source_start] + source_section + text[source_end:]
    text = ensure_field(text, "verify_status", UNVERIFIED)
    if needs_review:
        text = ensure_field(text, "repair_risk", NEEDS_HUMAN_REVIEW)
    elif frontmatter_value(text, "repair_risk") == NEEDS_HUMAN_REVIEW:
        text = remove_field(text, "repair_risk")
    return text


def expects_cjk_text(text: str) -> bool:
    for key in ("language", "source_language", "document_language", "ocr_language", "import_language"):
        value = frontmatter_value(text, key).lower()
        if value in {"ch", "cn", "zh", "zh-cn", "zh_hans", "zh-hans", "cjk", "中文"}:
            return True
    return False


def _brace_group_span(text: str, start: int) -> tuple[int, int] | None:
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{" and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif char == "}" and (index == 0 or text[index - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return start, index + 1
    return None


def count_malformed_binom(text: str) -> int:
    count = 0
    for match in re.finditer(r"\\binom\b", text):
        cursor = match.end()
        ok = True
        for _ in range(2):
            while cursor < len(text) and text[cursor].isspace():
                cursor += 1
            span = _brace_group_span(text, cursor)
            if span is None:
                ok = False
                break
            body = text[span[0] + 1 : span[1] - 1].strip()
            if not body:
                ok = False
                break
            cursor = span[1]
        if not ok:
            count += 1
    return count


def _strip_markdown_code(text: str) -> str:
    lines = text.splitlines(keepends=True)
    kept: list[str] = []
    fence_char = ""
    fence_len = 0
    for line in lines:
        if fence_char:
            close = re.match(r"^[ \t]{0,3}([`~]{3,})[ \t]*$", line.rstrip("\r\n"))
            if close and close.group(1)[0] == fence_char and len(close.group(1)) >= fence_len:
                fence_char = ""
                fence_len = 0
            continue
        open_match = re.match(r"^[ \t]{0,3}([`~]{3,})", line)
        if open_match:
            fence = open_match.group(1)
            fence_char = fence[0]
            fence_len = len(fence)
            continue
        kept.append(line)
    text = "".join(kept)
    return re.sub(r"(?s)(`+).*?\1", "", text)


def _has_later_unescaped_dollar(text: str, start: int) -> bool:
    for index in range(start, len(text)):
        if text[index] == "$" and (index == 0 or text[index - 1] != "\\"):
            return True
        if text[index] == "\n":
            return False
    return False


def _looks_like_currency_before_next_dollar(span: str) -> bool:
    return bool(re.match(r"^\d[\d,]*(?:\.\d+)?(?:[.,;:]\s*|\s+)$", span))


def _looks_like_standalone_currency_after_dollar(text: str, start: int) -> bool:
    line = text[start:].split("\n", 1)[0]
    return bool(re.match(r"^\d[\d,]*(?:\.\d+)?(?:[.,;:]|$|\s)", line))


def count_likely_math_dollars(text: str) -> int:
    text = _strip_markdown_code(text)
    count = 0
    punctuation = set(string.punctuation) - {"$"}
    dollar_indexes = [
        index
        for index, char in enumerate(text)
        if char == "$" and (index == 0 or text[index - 1] != "\\")
    ]
    paired_indexes: set[int] = set()
    for offset, index in enumerate(dollar_indexes[:-1]):
        if index in paired_indexes:
            continue
        next_index = dollar_indexes[offset + 1]
        if "\n" in text[index + 1 : next_index]:
            continue
        span = text[index + 1 : next_index]
        if _looks_like_currency_before_next_dollar(span) or re.match(r"^\d[\d,]*(?:\.\d+)?\s+[A-Za-z]", span):
            continue
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if next_char and not next_char.isspace() and (next_char not in punctuation or next_char == "\\"):
            paired_indexes.add(index)
            paired_indexes.add(next_index)
            count += 2

    for index, char in enumerate(text):
        if char != "$" or (index > 0 and text[index - 1] == "\\"):
            continue
        if index in paired_indexes:
            continue
        previous_char = text[index - 1] if index > 0 else ""
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if (
            next_char.isdigit()
            and not _has_later_unescaped_dollar(text, index + 1)
            and _looks_like_standalone_currency_after_dollar(text, index + 1)
        ):
            continue
        if next_char.isdigit() and _looks_like_standalone_currency_after_dollar(text, index + 1):
            continue
        if next_char and not next_char.isspace() and (next_char not in punctuation or next_char == "\\"):
            count += 1
        elif previous_char and not previous_char.isspace():
            count += 1
    return count


def odd_inline_math_dollar_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for line_number, line in enumerate(_strip_markdown_code(text).splitlines(), start=1):
        dollars = len(re.findall(r"(?<!\\)\$", line))
        if dollars % 2 == 1:
            items.append({"line": line_number, "count": dollars})
            if max_items is not None and len(items) >= max_items:
                break
    return items


def inline_array_render_risk_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for line_number, line in enumerate(_strip_markdown_code(text).splitlines(), start=1):
        for match in re.finditer(r"(?<!\\)\$(?P<body>[^$\n]*(?:\\begin\{(?:array|matrix|[pbvBV]?matrix)\})[^$\n]*)(?<!\\)\$", line):
            body = match.group("body")
            if len(body) >= 80 or r"\begin{array}" in body:
                items.append({"line": line_number, "length": len(body)})
                break
        if max_items is not None and len(items) >= max_items:
            break
    return items


def inline_math_delimiter_space_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.rstrip("\r\n")
        fence = re.match(r"^[ \t]{0,3}([`~]{3,})", stripped)
        if fence:
            marker = fence.group(1)
            if in_fence and marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            elif not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            continue
        if in_fence:
            continue
        line = re.sub(r"(?s)(`+).*?\1", "", stripped)
        for match in re.finditer(r"(?<!\\)(?<!\$)\$(?!\$)(?P<body>[^$\n]+?)(?<!\\)(?<!\$)\$(?!\$)", line):
            body = match.group("body")
            if not body or not (body[0].isspace() or body[-1].isspace()):
                continue
            compact = body.strip()
            if not compact or re.fullmatch(r"\d[\d,]*(?:\.\d+)?(?:\s+\w+)?", compact):
                continue
            if not re.search(r"\\|[_^=+\-*/]|\b(?:alpha|beta|lambda|mu|det|rank|sin|cos|log)\b|[\u4e00-\u9fff]", compact):
                continue
            items.append(
                {
                    "line": line_number,
                    "column": match.start() + 1,
                    "excerpt": stripped[max(0, match.start() - 40) : min(len(stripped), match.end() + 40)],
                }
            )
            break
        if max_items is not None and len(items) >= max_items:
            break
    return items


def display_math_delimiter_not_standalone_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for line_number, line in enumerate(_strip_markdown_code(text).splitlines(), start=1):
        search_at = 0
        while True:
            index = line.find("$$", search_at)
            if index == -1:
                break
            if index > 0 and line[index - 1] == "\\":
                search_at = index + 2
                continue
            before = line[:index].strip()
            after = line[index + 2 :].strip()
            if before or after:
                items.append(
                    {
                        "line": line_number,
                        "before": before[-40:],
                        "after": after[:40],
                    }
                )
                break
            search_at = index + 2
        if max_items is not None and len(items) >= max_items:
            break
    return items


def _iter_plain_lines(text: str) -> Iterator[tuple[int, str]]:
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.rstrip("\r\n")
        fence = re.match(r"^[ \t]{0,3}([`~]{3,})", stripped)
        if fence:
            marker = fence.group(1)
            if in_fence and marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            elif not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            continue
        if not in_fence:
            yield line_number, re.sub(r"(?s)(`+).*?\1", "", stripped)


def _brace_balance_issue(body: str) -> tuple[int, int, str] | None:
    depth = 0
    opens = 0
    closes = 0
    for index, char in enumerate(body):
        if char in "{}" and (index == 0 or body[index - 1] != "\\"):
            if char == "{":
                opens += 1
                depth += 1
            else:
                closes += 1
                depth -= 1
                if depth < 0:
                    return opens, closes, "extra-close-brace"
    if depth > 0:
        return opens, closes, "missing-close-brace"
    return None


def _append_brace_unbalanced_item(
    items: list[dict[str, object]],
    *,
    line_number: int,
    column: int,
    body: str,
    excerpt: str,
    span_kind: str,
) -> None:
    issue = _brace_balance_issue(body)
    if issue is None:
        return
    opens, closes, reason = issue
    items.append(
        {
            "line": line_number,
            "column": column,
            "reason": reason,
            "open_braces": opens,
            "close_braces": closes,
            "span_kind": span_kind,
            "excerpt": excerpt,
        }
    )


def _next_unescaped_display_delimiter(line: str, start: int) -> int:
    cursor = start
    while cursor < len(line):
        index = line.find("$$", cursor)
        if index == -1:
            return -1
        if index > 0 and line[index - 1] == "\\":
            cursor = index + 2
            continue
        return index
    return -1


def latex_math_span_brace_unbalanced_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    display_open_line: int | None = None
    display_open_column: int | None = None
    display_body_parts: list[str] = []
    display_excerpt_parts: list[str] = []

    def close_display_if_needed() -> bool:
        nonlocal display_open_line, display_open_column, display_body_parts, display_excerpt_parts
        if display_open_line is None or display_open_column is None:
            return False
        before = len(items)
        body = "".join(display_body_parts)
        excerpt = "\n".join(display_excerpt_parts)
        if len(excerpt) > 160:
            excerpt = excerpt[:157] + "..."
        _append_brace_unbalanced_item(
            items,
            line_number=display_open_line,
            column=display_open_column,
            body=body,
            excerpt=excerpt,
            span_kind="display",
        )
        display_open_line = None
        display_open_column = None
        display_body_parts = []
        display_excerpt_parts = []
        return len(items) > before

    for line_number, line in _iter_plain_lines(text):
        cursor = 0
        while cursor < len(line):
            if display_open_line is not None:
                close_at = _next_unescaped_display_delimiter(line, cursor)
                if close_at == -1:
                    display_body_parts.append(line[cursor:] + "\n")
                    display_excerpt_parts.append(line.strip())
                    break
                display_body_parts.append(line[cursor:close_at])
                display_excerpt_parts.append(line.strip())
                close_display_if_needed()
                if max_items is not None and len(items) >= max_items:
                    return items
                cursor = close_at + 2
                continue

            start = line.find("$", cursor)
            if start == -1:
                break
            if start > 0 and line[start - 1] == "\\":
                cursor = start + 1
                continue
            if start + 1 < len(line) and line[start + 1] == "$":
                display_open_line = line_number
                display_open_column = start + 1
                display_body_parts = []
                display_excerpt_parts = [line.strip()]
                cursor = start + 2
                continue
            end = start + 1
            while True:
                end = line.find("$", end)
                if end == -1 or not (end > 0 and line[end - 1] == "\\"):
                    break
                end += 1
            if end == -1:
                break
            if end + 1 < len(line) and line[end + 1] == "$":
                cursor = end + 2
                continue
            before = len(items)
            _append_brace_unbalanced_item(
                items,
                line_number=line_number,
                column=start + 1,
                body=line[start + 1 : end],
                excerpt=line[max(0, start - 40) : min(len(line), end + 41)],
                span_kind="inline",
            )
            if len(items) > before:
                if max_items is not None and len(items) >= max_items:
                    return items
                break
            cursor = end + 1
        if max_items is not None and len(items) >= max_items:
            break
    return items


def latex_array_wrapper_malformed_lines(text: str, *, max_items: int | None = 8) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    pattern = re.compile(r"\\begin\{array\}\s*\{(?P<spec>[^}]*)\}\s*\{")
    for line_number, line in _iter_plain_lines(text):
        for match in pattern.finditer(line):
            # A grouped cell is valid; a group wrapping alignment rows is not.
            start = match.end() - 1
            depth = 0
            end = None
            for pos in range(start, len(line)):
                if pos > 0 and line[pos - 1] == "\\":
                    continue
                if line[pos] == "{":
                    depth += 1
                elif line[pos] == "}":
                    depth -= 1
                    if depth == 0:
                        end = pos
                        break
            if end is None:
                continue
            content = line[start + 1:end]
            # Nested environments and cell groups are left to the column check.
            if r"\begin{" in content or not re.search(r"(?<!\\)&|\\\\", content):
                continue
            if not line[end + 1:].lstrip().startswith(r"\end{array}"):
                continue
            items.append(
                {
                    "line": line_number,
                    "column": match.start() + 1,
                    "spec": match.group("spec").strip(),
                    "excerpt": line[max(0, match.start() - 40) : min(len(line), match.end() + 80)],
                }
            )
            break
        if max_items is not None and len(items) >= max_items:
            break
    return items


def array_column_mismatches(text: str, *, max_items: int | None = 8, uncertain: list[dict[str, object]] | None = None) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    clean = _strip_markdown_code(text)
    array_re = re.compile(r"\\begin\{array\}\s*\{(?P<spec>[^}]*)\}(?P<body>.*?)\\end\{array\}", re.S)
    for match in array_re.finditer(clean):
        body, spec = match.group("body"), match.group("spec")
        line_number = clean.count("\n", 0, match.start()) + 1
        if r"\begin{array}" in body or r"\multicolumn" in body or not re.fullmatch(r"[clr|\s]+", spec):
            if uncertain is not None:
                uncertain.append({"line": line_number, "reason": "complex-column-layout", "spec": spec})
            continue
        expected = len(re.findall(r"[clr]", spec))
        if expected == 0:
            continue
        rows: list[int] = []
        columns, braces, environments = 1, 0, 0
        for token in re.findall(r"\\(?:begin|end)\{[^}]+\}|\\\\|\\.|[{}&]", body):
            if token.startswith(r"\begin{"):
                environments += 1
            elif token.startswith(r"\end{"):
                environments -= 1
            elif environments == 0:
                if token == "{":
                    braces += 1
                elif token == "}":
                    braces -= 1
                elif braces == 0 and token == "&":
                    columns += 1
                elif braces == 0 and token == r"\\":
                    rows.append(columns)
                    columns = 1
            if braces < 0 or environments < 0:
                break
        if braces != 0 or environments != 0:
            if uncertain is not None:
                uncertain.append({"line": line_number, "reason": "unbalanced-or-nested-layout", "spec": spec})
            continue
        if body.strip() and not body.rstrip().endswith(r"\\"):
            rows.append(columns)
        actual = sorted(set(rows))
        if actual and actual != [expected]:
            items.append({"line": line_number, "expected_columns": expected, "actual_columns": actual, "spec": spec.strip()})
            if max_items is not None and len(items) >= max_items:
                break
    return items


def count_orphan_latex_nonumber(text: str) -> int:
    count = 0
    for line in _strip_markdown_code(text).splitlines():
        stripped = line.strip()
        if not re.search(r"\\nonumber\b", stripped):
            continue
        without_token = re.sub(r"\\nonumber\b", "", stripped).strip()
        without_token = without_token.strip(r"\;,. ")
        if not without_token:
            count += 1
    return count


def imported_content_text(text: str) -> str:
    marker = re.search(r"(?m)^## Imported Content\s*$", text)
    if marker:
        return text[marker.end() :]
    parsed = read_frontmatter(text)
    if parsed is None:
        return text
    _data, _start, end = parsed
    return text[end:]


def diagnose_import_risks(text: str, *, sample_limit: int | None = 8) -> list[dict[str, object]]:
    risks: list[dict[str, object]] = []
    diagnostic_text = _strip_markdown_code(text)

    checks: list[tuple[str, str, int]] = [
        ("mojibake-replacement-char", "�", 0),
        ("unicode-escape", r"\\u[0-9a-fA-F]{4}", 0),
    ]
    for code, pattern, flags in checks:
        affected = [{"line": index, "excerpt": line[:160]} for index, line in enumerate(diagnostic_text.splitlines(), 1) if re.search(pattern, line, flags)]
        if affected:
            risks.append({"code": code, "count": len(affected), "lines": affected})

    nonumber_count = count_orphan_latex_nonumber(diagnostic_text)
    if nonumber_count:
        affected = [{"line": index} for index, line in enumerate(diagnostic_text.splitlines(), 1) if count_orphan_latex_nonumber(line)]
        risks.append({"code": "latex-nonumber", "count": len(affected), "lines": affected})

    binom_count = count_malformed_binom(diagnostic_text)
    if binom_count:
        affected = [{"line": index} for index, line in enumerate(diagnostic_text.splitlines(), 1) if count_malformed_binom(line)]
        risks.append({"code": "latex-binom-fragment", "count": len(affected), "lines": affected})

    left_count = len(re.findall(r"\\left\b", diagnostic_text))
    right_count = len(re.findall(r"\\right\b", diagnostic_text))
    if left_count != right_count:
        risks.append({"code": "latex-left-right-unbalanced", "count": 1, "count_unit": "document", "left": left_count, "right": right_count})

    uncertain_arrays: list[dict[str, object]] = []
    array_mismatches = array_column_mismatches(text, max_items=None, uncertain=uncertain_arrays)
    if uncertain_arrays:
        risks.append({"code": "latex-array-layout-uncertain", "severity": "warning", "count": len(uncertain_arrays), "lines": uncertain_arrays})
    if array_mismatches:
        risks.append({"code": "latex-array-column-mismatch", "count": len(array_mismatches), "lines": array_mismatches})

    inline_array_lines = inline_array_render_risk_lines(text, max_items=None)
    if inline_array_lines:
        risks.append({"code": "obsidian-inline-array-render-risk", "count": len(inline_array_lines), "lines": inline_array_lines})

    display_delimiter_lines = display_math_delimiter_not_standalone_lines(text, max_items=None)
    if display_delimiter_lines:
        risks.append(
            {
                "code": "display-math-delimiter-not-standalone",
                "count": len(display_delimiter_lines),
                "lines": display_delimiter_lines,
            }
        )

    delimiter_space_lines = inline_math_delimiter_space_lines(text, max_items=None)
    if delimiter_space_lines:
        risks.append(
            {
                "code": "inline-math-delimiter-space",
                "count": len(delimiter_space_lines),
                "lines": delimiter_space_lines,
            }
        )

    brace_lines = latex_math_span_brace_unbalanced_lines(text, max_items=None)
    if brace_lines:
        risks.append({"code": "latex-math-span-brace-unbalanced", "count": len(brace_lines), "lines": brace_lines})

    wrapper_lines = latex_array_wrapper_malformed_lines(text, max_items=None)
    if wrapper_lines:
        risks.append({"code": "latex-array-wrapper-malformed", "count": len(wrapper_lines), "lines": wrapper_lines})

    inline_dollars = count_likely_math_dollars(text)
    if inline_dollars % 2 == 1:
        risks.append({"code": "math-dollar-unbalanced", "count": 1, "count_unit": "document", "delimiter_count": inline_dollars})
    odd_dollar_lines = odd_inline_math_dollar_lines(text, max_items=None)
    if odd_dollar_lines:
        risks.append({"code": "math-dollar-odd-line", "count": len(odd_dollar_lines), "lines": odd_dollar_lines})

    imported_body = imported_content_text(text)
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", imported_body))
    if (
        expects_cjk_text(text)
        and len(imported_body) > 2000
        and cjk_count == 0
        and re.search(r"import_method:\s*(?:mineru|pdf|pymupdf)", text)
    ):
        risks.append({"code": "low-cjk-density", "cjk": cjk_count})

    for risk in risks:
        records = risk.get("lines")
        if isinstance(records, list):
            by_line = {int(record["line"]): record for record in records}
            risk["count"] = len(by_line)
            risk["lines"] = list(by_line.values()) if sample_limit is None else list(by_line.values())[:sample_limit]
            risk["sample_count"] = len(risk["lines"])
            risk["truncated"] = len(by_line) > len(risk["lines"])
            risk["count_unit"] = "affected-lines"
        else:
            risk.setdefault("count_unit", "document")
            risk["sample_count"] = 0
            risk["truncated"] = False
    return risks


def risk_summary_lines(risks: list[dict[str, object]]) -> list[str]:
    if not risks:
        return []
    lines = ["Manual review risk items:"]
    for risk in risks:
        detail = ", ".join(f"{key}={value}" for key, value in risk.items() if key != "code")
        lines.append(f"{risk['code']}" + (f" ({detail})" if detail else ""))
    return lines


def repair_status_for_summary_exists(summary_path: Path | None) -> str:
    return AUTO_REPAIRED if summary_path is not None else ""
