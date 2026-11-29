# Exam preparation: execution core

Use this short contract when building or improving examination study material.
For other Student OS tasks, follow SKILL.md instead.

This file is the authoritative writing and self-audit contract. Prefer it over
longer references when they conflict. Expand with
`templates/exam-type-handout.md` and, when needed,
`references/exam-prep-gold-standard.md` / reader-audit examples. Detail and
stage commands live in `commands/exam-prep-build.md` — not in checker source.

## Writing principles (apply every page)

1. **Reader.** Write for someone who missed lectures and homework. At first use,
   explain the needed concept and demonstrate the operation; a formula list is
   not teaching. After reading the page, they should be able to follow one
   complete past-paper worked example.
2. **Order.** Arrange one reading sequence by knowledge and method dependence.
   Public numbers (`01-…`, `02-…`) are reading order, not frequency rank or
   internal `exam_type_id`.
3. **Problem text.** Human-facing pages must include a complete usable stem.
   Links, JSON refs, OCR dumps, or “see the card” are not problems.
4. **Method.** Teach when to use it, how to start, and why hard steps are valid.
   Do not write hollow lines such as “pick the matching method on this page by
   keywords.” Adapt calculation, proof, argument, or evidence forms to the
   actual course.
5. **Examples and self-tests.** Default to past-paper questions; keep the two
   pools disjoint; examples teach, self-tests independently check the same
   methods. When the user explicitly authorizes teacher-listed or textbook
   exercises, include only that agreed expansion and label those sources
   accurately — never call them past papers. If the usable pool is short,
   write fewer items and state the gap; never fabricate questions to hit a
   count. Label concept demos as demos, not as past papers or self-tests.
6. **Sources first.** Read textbook/lecture material and the real papers/answers
   before writing. A reference page is not an automatic edit target.

## Self-audit (before calling a page done)

Walk the page as that beginner and fix what fails:

- Can each symbol and first operation be executed from the page alone?
- Does the worked solution answer **this** problem’s givens and asks?
- Is the self-test answer concrete (not “check the source / use the template”)?
- Do neighboring numbered pages jump or loop on prerequisites?

Recompute results where needed. Do not reconstruct an unreadable stem from its
answer and claim source fidelity. Correct defects yourself; do not wait for the
user to notice.

## Autonomous loop

Within the user’s already authorized scope:

**write → self-audit → revise → continue expanding or closing.**

- A sample/stage gate is **your** self-review, not a request for “continue?”
- Ask the user only to change scope or to resolve a consequential source
  ambiguity you cannot settle from readable vault files/images.
- Improving an existing page does not require rebuilding the whole pipeline.
- Subagents may draft under a clear source/page contract; the main agent must
  read every changed teaching page from disk and edit locally before delivery.
- Never batch-script or regex-splice teaching prose. Path renames may be
  mechanical; teaching is not.
- Apply user corrections immediately in the prose. Persist reusable preferences
  in the course `quality-standard.md`, then continue under that standard. Do not
  turn the task into a chat micro-edit desk.
- Report a real blocker or unfinished work; never a fake completed pack.

## Script boundary

`exam_prep_check.py` is a render/structure tripwire only (broken math/tables,
placeholders, machine-ref leaks, fabricated-question labels, source-label
overlap, missing scaffold/state). `issue_count: 0` never means readable,
teachable, or mathematically correct. Teaching quality is your self-audit
against this contract. AI review stays unverified until a human confirms sources.
