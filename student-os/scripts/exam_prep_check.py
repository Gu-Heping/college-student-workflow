#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from course_layout import configure_stdout_utf8
from exam_census_utils import (
    course_slug_of,
    exam_scope_key,
    load_json,
    markdown_table_pipe_issues,
    relative_posix,
    resolve_course,
    reviews_dir,
    write_json,
)
from exam_prep_build import (
    CORE_ANALYSIS_FILES,
    SCHEMA_VERSION,
    STANDARD_FILES,
    WORKFLOW,
    exam_prep_state_dir,
    prep_pack_files,
)
from import_governance import diagnose_import_risks
from repair_import_queue import BLOCKING_RISKS


REQUIRED_DOSSIER_FIELDS = (
    "type_id",
    "type_name",
    "confidence",
    "source_question_refs",
    "recognition_cues",
    "common_variants",
    "method_cards",
    "formula_cards",
    "pitfalls",
    "worked_example_candidates",
    "self_test_candidates",
    "insufficient_evidence_notes",
)
SOURCE_RE = re.compile(r"来源\s*(?:\*\*)?\s*[：:]")
PLACEHOLDER_RE = re.compile(r"\{\{[^}]+\}\}|TODO|TBD|待 AI|待整理|^\|\s*\|\s*\|", re.I | re.M)
QUESTION_REF_TOKEN_RE = re.compile(r"[\w.-]+\.json#[^\s,，;；)）\]}】、。]+")
MACHINE_REF_LEAK_RE = re.compile(r"[\w.-]+\.json#[^\s,，;；)）\]}】、。]+|paper-card|机器可读题目卡引用", re.I)
HUMAN_SOURCE_RE = re.compile(
    r"(?:\d{4}\s*[-—]\s*\d{4}|20\d{2}|19\d{2}).{0,24}(?:学期|期中|期末|真题|试卷|卷).{0,24}(?:[一二三四五六七八九十]+[.、．]?\d*|第\s*\d+\s*题|\d+\s*[.、．])"
)
BROKEN_PROSE_RE = re.compile(
    r"\\end\*\*Transfer|无\*\*Transfer|\*\*Answer\*\*：?\s*\$[^\n]{0,80}>\s*\*\*Check|验\*\*Transfer|\*\*(?:First look|Answer|Check|Transfer)\*\*[^\n]{0,2}\*\*(?:First look|Answer|Check|Transfer)\*\*",
    re.I,
)
# Author-invented labels only. Do not match bare 模拟题 — authorized teacher mock
# papers are often labelled that way and must follow execution-core source roles.
FABRICATED_QUESTION_RE = re.compile(r"(自编题|改编题|原创题)")
CONFIDENCE_ALLOWED = {"high", "medium", "low", "uncertain", "needs-review"}
REPEAT_STATUS_ALLOWED = {
    "unknown-pending-cross-paper-analysis",
    "original-repeat",
    "close-variant",
    "same-type",
    "unique",
    "needs-review",
}
V0_REPEAT_STATUS_ALLOWED = {"unknown-pending-cross-paper-analysis", "needs-review"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Render/structure tripwire for AI-written exam prep artifacts. "
            "Does not score teaching quality; AI must self-audit against exam-prep-execution-core.md."
        )
    )
    parser.add_argument("repo", help="Target learning vault root")
    parser.add_argument("--course", required=True, help="Course slug or path under courses/")
    parser.add_argument("--exam-scope", required=True, help="Exam scope label such as 期中 or 期末")
    parser.add_argument("--semester", default="", help="Optional semester slug when resolving course")
    parser.add_argument(
        "--stage",
        choices=("standard", "source-map", "gold-sample", "paper-v0", "synthesis", "type-dossier", "type-analysis-sample", "final"),
        default="final",
        help="Validation stage: standard, source-map, gold-sample, paper-v0, synthesis, type-dossier, type-analysis-sample, or final.",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable result")
    parser.add_argument("--write-report", action="store_true", help="Write quality-report.json to state")
    return parser.parse_args()


def _issue(code: str, path: Path | str, message: str, *, severity: str = "error") -> dict[str, str]:
    return {"severity": severity, "code": code, "path": str(path), "message": message}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _frontmatter_type(text: str) -> str:
    match = re.search(r"(?m)^type:\s*(.+)$", text)
    if not match:
        return ""
    return match.group(1).strip().strip('"\'')


def _has_inline_math_delimiter_space(text: str) -> bool:
    for line in text.splitlines():
        index = 0
        while index < len(line):
            start = line.find("$", index)
            if start == -1:
                break
            if (start > 0 and line[start - 1] == "\\") or line[start : start + 2] == "$$":
                index = start + 1
                continue
            end = start + 1
            while True:
                end = line.find("$", end)
                if end == -1:
                    return False
                if (end > 0 and line[end - 1] == "\\") or line[end : end + 2] == "$$":
                    end += 1
                    continue
                body = line[start + 1 : end]
                if body and (body[0].isspace() or body[-1].isspace()):
                    return True
                index = end + 1
                break
    return False


def _nonempty_md_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    return sorted(item for item in path.glob("*.md") if item.name != "README.md" and item.is_file())


def _validate_paper_card(card_path: Path, manifest_sources: set[str], *, stage: str) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    try:
        card = load_json(card_path)
    except Exception as exc:
        return [_issue("paper-card-invalid-json", card_path, f"Cannot read paper-card JSON: {exc}")]
    if not isinstance(card, dict):
        return [_issue("paper-card-not-object", card_path, "paper-card must be a JSON object")]

    source = str(card.get("source") or "").replace("\\", "/")
    if not source:
        issues.append(_issue("paper-card-missing-source", card_path, "paper-card must record source"))
    elif source not in manifest_sources:
        issues.append(
            _issue(
                "paper-card-source-not-in-manifest",
                card_path,
                "paper-card source must match one manifest paper path",
            )
        )

    confidence = str(card.get("confidence") or "").strip()
    if confidence not in CONFIDENCE_ALLOWED:
        issues.append(
            _issue(
                "paper-card-invalid-confidence",
                card_path,
                "confidence must be high|medium|low|uncertain|needs-review",
            )
        )

    questions = card.get("questions")
    if not isinstance(questions, list) or not questions:
        issues.append(_issue("paper-card-missing-questions", card_path, "paper-card must contain questions[]"))
        return issues
    for index, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            issues.append(_issue("paper-card-question-not-object", card_path, f"questions[{index}] must be an object"))
            continue
        if not str(question.get("question_id") or question.get("id") or "").strip():
            issues.append(_issue("paper-card-question-missing-id", card_path, f"questions[{index}] missing question_id"))
        if not str(question.get("prompt_summary") or "").strip():
            issues.append(_issue("paper-card-question-missing-prompt-summary", card_path, f"questions[{index}] missing prompt_summary"))
        if not str(question.get("solution_summary") or "").strip():
            issues.append(_issue("paper-card-question-missing-solution-summary", card_path, f"questions[{index}] missing solution_summary"))
        if not str(question.get("initial_type") or question.get("type") or "").strip():
            issues.append(_issue("paper-card-question-missing-initial-type", card_path, f"questions[{index}] missing initial_type"))
        evidence_refs = question.get("evidence_refs") or question.get("evidence")
        if not evidence_refs:
            issues.append(_issue("paper-card-question-missing-evidence", card_path, f"questions[{index}] missing evidence_refs"))
        repeat_status = str(question.get("repeat_status") or "").strip()
        if repeat_status not in REPEAT_STATUS_ALLOWED:
            issues.append(
                _issue(
                    "paper-card-invalid-repeat-status",
                    card_path,
                    f"questions[{index}] repeat_status must be one of {', '.join(sorted(REPEAT_STATUS_ALLOWED))}",
                )
            )
        elif stage == "paper-v0" and repeat_status not in V0_REPEAT_STATUS_ALLOWED:
            issues.append(
                _issue(
                    "paper-card-premature-repeat-claim",
                    card_path,
                    "paper-v0 may only use unknown-pending-cross-paper-analysis or needs-review for repeat_status",
                )
            )
    return issues


def _manifest_source_paths(manifest: dict[str, Any]) -> set[str]:
    sources: set[str] = set()
    for item in manifest.get("papers", []):
        if not isinstance(item, dict):
            continue
        for field in ("path", "canonical_problem_source", "canonical_answer_source"):
            value = str(item.get(field) or "").replace("\\", "/")
            if value:
                sources.add(value)
        all_sources = item.get("all_sources")
        if isinstance(all_sources, list):
            sources.update(str(source).replace("\\", "/") for source in all_sources if str(source).strip())
        source_roles = item.get("source_roles")
        if isinstance(source_roles, dict):
            for values in source_roles.values():
                if isinstance(values, list):
                    sources.update(str(source).replace("\\", "/") for source in values if str(source).strip())
    return sources


def _manifest_canonical_problem_sources(manifest: dict[str, Any]) -> set[str]:
    return {
        str(item.get("canonical_problem_source") or item.get("path") or "").replace("\\", "/")
        for item in manifest.get("papers", [])
        if isinstance(item, dict) and str(item.get("canonical_problem_source") or item.get("path") or "").strip()
    }


def _validate_markdown(path: Path, *, required_type: str | None = None, human_facing: bool = False) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [_issue("missing-file", path, "Required exam-prep artifact is missing")]
    text = _read(path)
    if required_type and _frontmatter_type(text) != required_type:
        issues.append(_issue("frontmatter-type", path, f"Expected frontmatter type {required_type!r}"))
    if PLACEHOLDER_RE.search(text):
        issues.append(_issue("placeholder-content", path, "File still contains placeholder or AI task text"))
    if human_facing and MACHINE_REF_LEAK_RE.search(text):
        issues.append(
            _issue(
                "human-markdown-machine-ref-leak",
                path,
                "Human-facing Markdown must use readable citations such as 2018-2019 第二学期 · 一.2, not .json# or paper-card refs",
            )
        )
    if human_facing and BROKEN_PROSE_RE.search(text):
        issues.append(
            _issue(
                "human-markdown-broken-prose-join",
                path,
                "Markdown appears damaged by batch prose patching, e.g. LaTeX or words joined into **Transfer**/**Answer** sections",
            )
        )
    if markdown_table_pipe_issues(text):
        issues.append(_issue("markdown-table", path, "Markdown table columns appear broken"))
    for line in text.splitlines():
        stripped = line.strip()
        if "$$" not in stripped:
            continue
        if stripped != "$$" and (stripped.startswith("$$") or stripped.endswith("$$") or "$$" in stripped):
            issues.append(_issue("render-risk", path, "Display math delimiter $$ must be alone on its own line"))
            break
    if _has_inline_math_delimiter_space(text):
        issues.append(_issue("render-risk", path, "Inline math delimiters must be tight, e.g. $x$, not $ x $"))
    risks = diagnose_import_risks(text)
    # diagnose_import_risks rarely sets severity; treat the same blocking codes as
    # repair_import_check (e.g. latex-math-span-brace-unbalanced on $$ blocks).
    blocking = [
        risk
        for risk in risks
        if str(risk.get("code", "")) in BLOCKING_RISKS or str(risk.get("severity")) == "error"
    ]
    if blocking:
        codes = ", ".join(sorted({str(risk.get("code")) for risk in blocking}))
        issues.append(_issue("render-risk", path, f"Obsidian/Markdown render risks: {codes}"))
    return issues


def _validate_quality_standard(path: Path) -> list[dict[str, str]]:
    # Existence + frontmatter/render only. Course-specific teaching rules are AI-authored prose.
    return _validate_markdown(path, required_type="exam-prep-quality-standard")


def _validate_source_map(path: Path, manifest_sources: set[str]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [_issue("missing-source-map", path, "source-map.json is missing")]
    try:
        source_map = load_json(path)
    except Exception as exc:
        return [_issue("source-map-invalid-json", path, f"Cannot read source-map JSON: {exc}")]
    if not isinstance(source_map, dict):
        return [_issue("source-map-not-object", path, "source-map must be a JSON object")]
    if source_map.get("workflow") != WORKFLOW:
        issues.append(_issue("source-map-workflow", path, f"source-map workflow must be {WORKFLOW}"))
    for field in ("source_priority", "textbook_refs", "lecture_refs", "assignment_refs", "paper_refs", "answer_refs", "high_quality_examples"):
        if field not in source_map:
            issues.append(_issue("source-map-missing-field", path, f"source-map missing {field}"))
    paper_refs = {str(item).replace("\\", "/") for item in source_map.get("paper_refs") or []}
    if manifest_sources and not manifest_sources <= paper_refs:
        issues.append(_issue("source-map-missing-paper-ref", path, "source-map paper_refs must include all manifest paper paths"))
    if not any(str(item).strip() for item in source_map.get("textbook_refs") or []):
        issues.append(
            _issue(
                "source-map-empty-textbook-refs",
                path,
                "Textbook/lecture grounding sources should be recorded; mark gaps explicitly if unavailable",
                severity="warning",
            )
        )
    return issues


def _validate_gold_sample(output_root: Path, refs_by_type: dict[str, set[str]]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    deep_dive_files = _nonempty_md_files(output_root / "试卷精析")
    type_files = _nonempty_md_files(output_root / "题型解析")
    if not deep_dive_files:
        issues.append(_issue("gold-sample-missing-paper-deep-dive", output_root / "试卷精析", "Create one representative paper deep-dive sample before bulk generation"))
    else:
        issues.extend(_validate_markdown(deep_dive_files[0], required_type="exam-paper-deep-dive", human_facing=True))
    if not type_files:
        issues.append(_issue("gold-sample-missing-type-analysis", output_root / "题型解析", "Create one representative type-analysis sample before bulk generation"))
    else:
        issues.extend(_validate_type_analysis(type_files[0], refs_by_type))
    return issues


def _validate_type_analysis(path: Path, refs_by_type: dict[str, set[str]]) -> list[dict[str, str]]:
    """Render/structure tripwire only. Teaching quality is AI self-audit against execution-core."""
    issues = _validate_markdown(path, required_type="exam-type-analysis", human_facing=True)
    if not path.exists():
        return issues
    text = _read(path)
    type_id = _extract_frontmatter_field(text, "exam_type_id")
    if FABRICATED_QUESTION_RE.search(text):
        issues.append(_issue("type-analysis-fabricated-question", path, "Examples and self-tests must come from past papers, not fabricated/simulated questions"))
    if not type_id:
        issues.append(_issue("type-analysis-missing-type-id", path, "Frontmatter must contain exam_type_id matching a type dossier"))
        return issues
    if refs_by_type and type_id not in refs_by_type:
        issues.append(_issue("type-analysis-missing-dossier", path, f"No type dossier refs found for exam_type_id {type_id!r}"))
        return issues

    examples_text = _section_text(text, "例题", stop_titles=("自测题", "自测答案", "快速得分", "易错点", "来源校对"))
    self_test_text = _section_text(text, "自测题", stop_titles=("自测答案", "快速得分", "易错点", "来源校对"))
    example_refs = _extract_human_sources(examples_text)
    self_refs = _extract_human_sources(self_test_text)
    if len(set(example_refs)) != len(example_refs):
        issues.append(_issue("type-analysis-duplicate-worked-example", path, "Worked examples repeat the same human-readable source"))
    if len(set(self_refs)) != len(self_refs):
        issues.append(_issue("type-analysis-duplicate-self-test", path, "Self-tests repeat the same human-readable source"))
    overlap = set(example_refs) & set(self_refs)
    if overlap:
        issues.append(
            _issue(
                "type-analysis-example-selftest-overlap",
                path,
                "The same past-paper question cannot be both worked example and self-test: " + ", ".join(sorted(overlap)),
            )
        )
    return issues


def _validate_taxonomy(taxonomy_path: Path, card_paths: list[Path]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    if not taxonomy_path.exists():
        return [_issue("missing-taxonomy", taxonomy_path, "taxonomy.json is missing")]
    taxonomy = load_json(taxonomy_path)
    if not isinstance(taxonomy, dict):
        return [_issue("taxonomy-not-object", taxonomy_path, "taxonomy.json must be an object")]
    if taxonomy.get("workflow") != WORKFLOW:
        issues.append(_issue("taxonomy-workflow", taxonomy_path, f"taxonomy workflow must be {WORKFLOW}"))
    types = taxonomy.get("types")
    if not isinstance(types, list) or not types:
        issues.append(_issue("taxonomy-empty", taxonomy_path, "AI must cluster paper-cards into at least one type"))
        return issues
    card_names = {path.name for path in card_paths}
    for index, item in enumerate(types, start=1):
        if not isinstance(item, dict):
            issues.append(_issue("taxonomy-type-not-object", taxonomy_path, f"types[{index}] must be an object"))
            continue
        for field in ("id", "name", "confidence"):
            if not str(item.get(field) or "").strip():
                issues.append(_issue("taxonomy-type-missing-field", taxonomy_path, f"types[{index}] missing {field}"))
        refs = item.get("source_refs") or item.get("representative_questions")
        if not refs:
            issues.append(
                _issue("taxonomy-type-missing-source-refs", taxonomy_path, f"types[{index}] must cite paper-card questions")
            )
            continue
        refs_text = json.dumps(refs, ensure_ascii=False)
        if card_names and not any(name in refs_text for name in card_names):
            issues.append(
                _issue(
                    "taxonomy-type-source-not-card",
                    taxonomy_path,
                    f"types[{index}] source_refs must mention a paper-card file",
                )
            )
    return issues


def _validate_manifest_paper_outputs(
    manifest: dict[str, Any],
    repo: Path,
    state: Path,
    output_root: Path,
    *,
    stage: str,
) -> tuple[list[dict[str, str]], list[Path]]:
    issues: list[dict[str, str]] = []
    card_paths: list[Path] = []
    papers = [item for item in manifest.get("papers", []) if isinstance(item, dict)]
    missing_canonical_role = False
    for item in papers:
        paper_id = str(item.get("id") or "").strip()
        if not item.get("source_roles") or not item.get("canonical_problem_source"):
            missing_canonical_role = True
        card_rel = str(item.get("paper_card") or "")
        dive_rel = str(item.get("deep_dive") or "")
        card_path = (repo / card_rel).resolve() if card_rel else state / "paper-cards" / f"{paper_id}.json"
        dive_path = (repo / dive_rel).resolve() if dive_rel else output_root / "试卷精析" / f"{paper_id}.md"
        if not card_path.exists():
            issues.append(_issue("missing-paper-card", card_path, "Every manifest paper needs a paper-card JSON for this stage"))
        else:
            card_paths.append(card_path)
        if not dive_path.exists():
            issues.append(_issue("missing-paper-deep-dive", dive_path, "Every manifest paper needs a v0 paper deep dive"))
            continue
        issues.extend(_validate_markdown(dive_path, required_type="exam-paper-deep-dive", human_facing=True))
    if missing_canonical_role:
        issues.append(
            _issue(
                "manifest-paper-missing-canonical-source-role",
                manifest.get("state_dir", "manifest"),
                "One or more manifest papers must record canonical_problem_source and source_roles",
            )
        )
    return issues, card_paths


def _card_ref_names(card_paths: list[Path]) -> set[str]:
    return {path.name for path in card_paths} | {path.stem for path in card_paths}


def _question_ref_index(card_paths: list[Path]) -> set[str]:
    refs: set[str] = set()
    for card_path in card_paths:
        try:
            card = load_json(card_path)
        except Exception:
            continue
        if not isinstance(card, dict):
            continue
        for question in card.get("questions") or []:
            if not isinstance(question, dict):
                continue
            question_id = str(question.get("question_id") or question.get("id") or "").strip()
            if not question_id:
                continue
            refs.add(f"{card_path.name}#{question_id}")
            refs.add(f"{card_path.stem}#{question_id}")
    return refs


def _extract_question_refs_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, str):
        return QUESTION_REF_TOKEN_RE.findall(value)
    if isinstance(value, list):
        refs: list[str] = []
        for item in value:
            refs.extend(_extract_question_refs_list(item))
        return refs
    if isinstance(value, dict):
        refs: list[str] = []
        for key in (
            "question_ref",
            "ref",
            "source_ref",
            "source_refs",
            "evidence_ref",
            "evidence_refs",
            "question_refs",
        ):
            refs.extend(_extract_question_refs_list(value.get(key)))
        return refs
    return []


def _extract_question_refs(value: Any) -> set[str]:
    return set(_extract_question_refs_list(value))


def _normalize_source_label(value: str) -> str:
    return re.sub(r"\s+", "", value).strip(" ，,。；;、")


def _extract_human_sources(text: str) -> list[str]:
    sources: list[str] = []
    for match in re.finditer(r"(?:\*\*)?来源(?:\*\*)?\s*[：:]\s*([^\n。；;]+)", text):
        label = _normalize_source_label(match.group(1))
        if label:
            sources.append(label)
    return sources


def _extract_frontmatter_field(text: str, field: str) -> str:
    match = re.search(rf"(?m)^{re.escape(field)}:\s*(.+)$", text)
    if not match:
        return ""
    return match.group(1).strip().strip('"\'')


SECTION_TITLE_ALIASES = {
    "例题": ("例题", "真题例解"),
    "自测题": ("自测题", "真题自测"),
    "自测答案": ("自测答案", "答案与解析", "答案与验算"),
}


def _section_text(text: str, title: str, *, stop_titles: tuple[str, ...] = ()) -> str:
    titles = "|".join(re.escape(item) for item in SECTION_TITLE_ALIASES.get(title, (title,)))
    starts = list(re.finditer(rf"(?m)^(#{{2,6}})\s+[^\n]*(?:{titles})[^\n]*$", text))
    if not starts:
        return ""
    # Prefer the section over a nested example/answer heading with the same words.
    start = min(starts, key=lambda match: (len(match.group(1)), match.start()))
    tail = text[start.end() :]
    if stop_titles:
        stop_re = "|".join(re.escape(alias) for item in stop_titles for alias in SECTION_TITLE_ALIASES.get(item, (item,)))
        stop = re.search(rf"(?m)^#{{1,{len(start.group(1))}}}\s+[^\n]*(?:{stop_re})[^\n]*$", tail)
    else:
        stop = re.search(r"(?m)^#{1,6}\s+", tail)
    return tail[: stop.start()] if stop else tail


def _validate_type_dossiers(
    state: Path,
    output_root: Path,
    card_paths: list[Path],
    taxonomy_path: Path,
) -> tuple[list[dict[str, str]], dict[str, set[str]]]:
    issues: list[dict[str, str]] = []
    refs_by_type: dict[str, set[str]] = {}
    valid_refs = _question_ref_index(card_paths)
    dossier_dir = state / "type-dossiers"
    readable_dir = output_root / "题型备课卡"
    taxonomy_types: list[dict[str, Any]] = []
    if taxonomy_path.exists():
        try:
            taxonomy = load_json(taxonomy_path)
            taxonomy_types = [item for item in taxonomy.get("types") or [] if isinstance(item, dict)] if isinstance(taxonomy, dict) else []
        except Exception:
            taxonomy_types = []
    type_ids = [str(item.get("id") or "").strip() for item in taxonomy_types if str(item.get("id") or "").strip()]
    if not type_ids:
        if not any(dossier_dir.glob("*.json")) if dossier_dir.exists() else True:
            issues.append(_issue("missing-type-dossiers", dossier_dir, "Create type dossier JSONs after taxonomy"))
        return issues, refs_by_type

    for type_id in type_ids:
        path = dossier_dir / f"{type_id}.json"
        if not path.exists():
            issues.append(_issue("missing-type-dossier", path, f"Missing type dossier for {type_id}"))
            continue
        try:
            dossier = load_json(path)
        except Exception as exc:
            issues.append(_issue("type-dossier-invalid-json", path, f"Cannot read type dossier JSON: {exc}"))
            continue
        if not isinstance(dossier, dict):
            issues.append(_issue("type-dossier-not-object", path, "Type dossier must be a JSON object"))
            continue
        for field in REQUIRED_DOSSIER_FIELDS:
            value = dossier.get(field)
            if value in (None, "", [], {}):
                if field == "insufficient_evidence_notes" and str(dossier.get("quality") or "") != "needs-review":
                    continue
                issues.append(_issue("type-dossier-missing-field", path, f"Missing or empty dossier field: {field}"))
        if str(dossier.get("type_id") or "").strip() != type_id:
            issues.append(_issue("type-dossier-type-mismatch", path, f"type_id must match taxonomy id {type_id!r}"))
        if str(dossier.get("confidence") or "").strip() not in CONFIDENCE_ALLOWED:
            issues.append(_issue("type-dossier-invalid-confidence", path, "confidence must be high|medium|low|uncertain|needs-review"))

        source_refs = _extract_question_refs(dossier.get("source_question_refs"))
        worked_ref_list = _extract_question_refs_list(dossier.get("worked_example_candidates"))
        self_ref_list = _extract_question_refs_list(dossier.get("self_test_candidates"))
        worked_refs = set(worked_ref_list)
        self_refs = set(self_ref_list)
        all_refs = source_refs | worked_refs | self_refs
        refs_by_type[type_id] = all_refs
        for ref in sorted(all_refs):
            if valid_refs and ref not in valid_refs:
                issues.append(_issue("type-dossier-unknown-question-ref", path, f"Unknown paper-card question ref: {ref}"))
        overlap = worked_refs & self_refs
        if overlap:
            issues.append(
                _issue(
                    "type-dossier-example-selftest-overlap",
                    path,
                    "worked_example_candidates and self_test_candidates must be disjoint: " + ", ".join(sorted(overlap)),
                )
            )
        if len(worked_refs) != len(worked_ref_list):
            issues.append(_issue("type-dossier-duplicate-worked-example", path, "Duplicate worked example question refs"))
        if len(self_refs) != len(self_ref_list):
            issues.append(_issue("type-dossier-duplicate-self-test", path, "Duplicate self-test question refs"))
        if FABRICATED_QUESTION_RE.search(json.dumps(dossier, ensure_ascii=False)):
            issues.append(_issue("type-dossier-fabricated-question", path, "Dossier candidates must come from past papers, not fabricated/simulated questions"))
        readable = readable_dir / f"{type_id}.md"
        if not readable.exists():
            issues.append(_issue("missing-readable-type-dossier", readable, f"Missing readable 题型备课卡 for {type_id}"))
        else:
            issues.extend(_validate_markdown(readable))
    return issues, refs_by_type


def _validate_cross_paper_markdown(path: Path, card_paths: list[Path], message: str) -> list[dict[str, str]]:
    issues = _validate_markdown(path, required_type="exam-prep-analysis", human_facing=True)
    if not path.exists():
        return issues
    text = _read(path)
    if card_paths and not HUMAN_SOURCE_RE.search(text):
        issues.append(_issue("analysis-missing-human-source-ref", path, message))
    if ("原题" in text or "重复" in text or "相似" in text or "变式" in text) and not SOURCE_RE.search(text):
        issues.append(_issue("analysis-repeat-claim-missing-source", path, "Repeat/variant claims must cite source refs"))
    return issues


def _validate_guide(path: Path) -> list[dict[str, str]]:
    # Entry teaching quality (where to start) is AI self-audit; tripwire only render/structure.
    return _validate_markdown(path, required_type="exam-prep-guide")


def _validate_scope_naming(output_root: Path, scope: str) -> list[dict[str, str]]:
    if "期中" not in scope:
        return []
    issues: list[dict[str, str]] = []
    stale_core_names = ("期末公式总卡", "期末答题模板", "期末考试备考指南")
    core_paths = [output_root / "README.md"]
    for filename in prep_pack_files(scope).values():
        core_paths.append(output_root / filename)
    for legacy_name in ("期末公式总卡.md", "期末答题模板速查.md", "期末考试备考指南.md"):
        legacy_path = output_root / legacy_name
        if legacy_path.exists():
            issues.append(
                _issue(
                    "scope-naming-residue",
                    legacy_path,
                    "期中备考包不得保留期末命名的核心入口文件；请重命名并更新链接",
                )
            )
            core_paths.append(legacy_path)
    for path in sorted(set(core_paths)):
        if not path.exists():
            continue
        text = _read(path)
        for marker in stale_core_names:
            if marker in text:
                issues.append(
                    _issue(
                        "scope-naming-residue",
                        path,
                        f"期中备考包核心入口或链接中仍出现 {marker}",
                    )
                )
                break
    return issues


def check(repo: Path, args: argparse.Namespace) -> dict[str, Any]:
    course_dir = resolve_course(repo, args.course, semester=args.semester)
    course_key = course_slug_of(course_dir, repo)
    scope = args.exam_scope.strip()
    exam_scope_key(scope)
    state = exam_prep_state_dir(repo, course_key, scope)
    output_root = reviews_dir(course_dir, scope)
    manifest_path = state / "manifest.json"
    taxonomy_path = state / "taxonomy.json"
    quality_standard_path = output_root / STANDARD_FILES["quality_standard"]
    source_map_path = state / STANDARD_FILES["source_map"]
    report_path = state / "quality-report.json"

    issues: list[dict[str, str]] = []
    if not manifest_path.exists():
        issues.append(_issue("missing-manifest", manifest_path, "Run exam_prep_build.py first"))
        manifest: dict[str, Any] = {}
    else:
        manifest = load_json(manifest_path)
        if manifest.get("workflow") != WORKFLOW:
            issues.append(_issue("manifest-workflow", manifest_path, f"manifest workflow must be {WORKFLOW}"))
        if "canonical_exam_count" not in manifest or "raw_source_count" not in manifest:
            issues.append(
                _issue(
                    "manifest-missing-canonical-exams",
                    manifest_path,
                    "Manifest must group duplicate sidecars into canonical exams before paper tasks are written",
                )
            )

    manifest_sources = _manifest_source_paths(manifest)
    manifest_problem_sources = _manifest_canonical_problem_sources(manifest)
    if args.stage in {"standard", "source-map", "gold-sample", "paper-v0", "synthesis", "type-dossier", "type-analysis-sample", "final"}:
        issues.extend(_validate_quality_standard(quality_standard_path))
    if args.stage in {"source-map", "gold-sample", "paper-v0", "synthesis", "type-dossier", "type-analysis-sample", "final"}:
        issues.extend(_validate_source_map(source_map_path, manifest_problem_sources))

    card_dir = state / "paper-cards"
    needs_all_papers = args.stage in {"paper-v0", "synthesis", "type-dossier", "final"}
    manifest_output_issues, manifest_card_paths = ([], [])
    if needs_all_papers and manifest:
        manifest_output_issues, manifest_card_paths = _validate_manifest_paper_outputs(
            manifest,
            repo,
            state,
            output_root,
            stage=args.stage,
        )
        issues.extend(manifest_output_issues)
    discovered_card_paths = sorted(card_dir.glob("*.json")) if card_dir.exists() else []
    card_paths = sorted({*manifest_card_paths, *discovered_card_paths})
    if needs_all_papers and not card_paths:
        issues.append(_issue("missing-paper-cards", card_dir, "AI must create paper-card JSONs before taxonomy"))
    for card_path in card_paths:
        issues.extend(_validate_paper_card(card_path, manifest_sources, stage=args.stage))

    if args.stage in {"synthesis", "type-dossier", "type-analysis-sample", "final"}:
        issues.extend(_validate_taxonomy(taxonomy_path, card_paths))
    refs_by_type: dict[str, set[str]] = {}
    if args.stage in {"type-dossier", "type-analysis-sample", "final"}:
        dossier_issues, refs_by_type = _validate_type_dossiers(state, output_root, card_paths, taxonomy_path)
        issues.extend(dossier_issues)

    for dirname in ("试卷精析", "题型备课卡", "题型解析", "分析"):
        if not (output_root / dirname).is_dir():
            issues.append(_issue("missing-directory", output_root / dirname, "Required output directory is missing"))
    type_files = _nonempty_md_files(output_root / "题型解析")
    if args.stage == "gold-sample":
        issues.extend(_validate_gold_sample(output_root, refs_by_type))
    if args.stage == "type-analysis-sample":
        if not type_files:
            issues.append(_issue("missing-type-analysis-sample", output_root / "题型解析", "Write one type-analysis sample before expanding all pages"))
        else:
            issues.extend(_validate_type_analysis(type_files[0], refs_by_type))
    if args.stage == "final":
        if not type_files:
            issues.append(_issue("missing-type-analyses", output_root / "题型解析", "AI must write type analyses"))
        for path in type_files:
            issues.extend(_validate_type_analysis(path, refs_by_type))

    analysis_dir = output_root / "分析"
    if args.stage in {"synthesis", "final"}:
        for filename in ("01-题型频率统计.md", "02-跨年原题重复记录.md", "05-近年趋势与教考分离.md"):
            issues.extend(
                _validate_cross_paper_markdown(
                    analysis_dir / filename,
                    card_paths,
                    "Cross-paper analysis must cite readable year/term/question sources",
                )
            )
    if args.stage == "final":
        for filename in CORE_ANALYSIS_FILES:
            if filename in {"01-题型频率统计.md", "02-跨年原题重复记录.md", "05-近年趋势与教考分离.md"}:
                continue
            issues.extend(_validate_markdown(analysis_dir / filename, required_type="exam-prep-analysis"))

    expected_types = {
        "guide": "exam-prep-guide",
        "formula_card": "formula-cheat-sheet",
        "answer_templates": "answer-template-quickref",
        "one_hour_checklist": "pre-exam-one-hour-checklist",
    }
    if args.stage == "final":
        issues.extend(_validate_scope_naming(output_root, scope))
        for key, filename in prep_pack_files(scope).items():
            if key == "guide":
                issues.extend(_validate_guide(output_root / filename))
            else:
                issues.extend(_validate_markdown(output_root / filename, required_type=expected_types[key], human_facing=True))

    ok = not any(issue["severity"] == "error" for issue in issues)
    error_codes = {issue["code"] for issue in issues if issue["severity"] == "error"}
    mechanical_codes = {"render-risk", "markdown-table", "placeholder-content"}
    source_markers = ("source", "ref", "card", "dossier", "taxonomy", "manifest")
    problem_markers = ("problem", "solution", "answer", "too-thin")
    example_markers = ("example", "self-test", "worked")
    payload = {
        "ok": ok,
        "tripwire_ok": ok,
        "tripwire_only": True,
        "reader_audit_required": True,
        "subagent_drafts_reviewed": False,
        "mechanical_tripwire_passed": ok,
        "reader_audit_passed": False,
        "math_human_verified": False,
        "delivery_allowed_by_script": False,
        "schema_version": SCHEMA_VERSION,
        "workflow": WORKFLOW,
        "course": course_key,
        "exam_scope": scope,
        "stage": args.stage,
        "state_dir": str(state),
        "reviews_dir": str(output_root),
        "paper_cards": len(card_paths),
        "type_dossiers": len(refs_by_type),
        "type_analysis_files": len(type_files),
        "mechanical_ok": not (error_codes & mechanical_codes),
        "source_ok": not any(any(marker in code for marker in source_markers) for code in error_codes),
        "textbook_grounding_ok": True,
        "problem_completeness_ok": not any(any(marker in code for marker in problem_markers) for code in error_codes),
        "example_selftest_ok": not any(any(marker in code for marker in example_markers) for code in error_codes),
        "learnability_warnings": [issue for issue in issues if issue["severity"] == "warning"],
        "issue_count": len(issues),
        "issues": [
            {**issue, "path": relative_posix(Path(issue["path"]), repo) if issue["path"] else issue["path"]}
            for issue in issues
        ],
        "next_action": (
            "Fix listed render/structure tripwire issues if any, then self-audit teaching quality "
            "against exam-prep-execution-core.md; this script cannot certify readability or correctness."
        ),
    }
    if args.write_report:
        write_json(report_path, payload)
        payload["quality_report"] = str(report_path)
    return payload


def main() -> int:
    configure_stdout_utf8()
    args = parse_args()
    repo = Path(args.repo).resolve()
    payload = check(repo, args)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        status = "OK" if payload["ok"] else "NEEDS WORK"
        print(f"{status} {payload['workflow']} {payload['course']} {payload['exam_scope']}")
        for issue in payload["issues"][:20]:
            print(f"- [{issue['code']}] {issue['path']}: {issue['message']}")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
