# exam-prep-build

Intent: build high-quality exam review material from messy past papers.

Load `references/exam-prep-execution-core.md` first unless already supplied by the
runtime activation context. It is the authoritative writing and self-audit contract;
this command supplies stage detail, not a substitute for that contract, and not a
mandatory sequence of scripts or human approvals.

Use when the user asks to:
- 整理历年试卷为期中/期末复习资料
- 构建考试备考包、真题精析、题型解析、公式卡、答题模板
- turn uneven `.pdf.md` sidecars into teaching-oriented review material

Default route:
- primary role: `review-coach`
- work mode: editing teacher, not batch executor
- scripts initialize workspace/state and run render/structure tripwires only (they cannot score teaching quality or census-style section keywords)
- AI personally reads sources, writes Markdown body text, self-audits against the execution core, revises, continues in authorized scope, and reports reader audit
- subagents may draft正文 only from explicit task contracts; main agent must read back,审稿, and locally edit those drafts before delivery

## Choose The Work Mode

Confirm the target course, exam scope, files to edit, and the roles of textbook, answers and reference pages. A reference is not an edit target. Read the course's existing quality standard and the user's current corrections first.

The deliverable is usable teaching material, not a demand that the student first attempt questions. Treat existing homework answers as source material, not evidence of the student's competence. For exam catch-up, start from a representative real problem, show how to begin, and explain necessary concepts alongside its solution. A beginner may follow the worked example before trying an independent test. Do not replace one prerequisite wall with another by insisting either on reading a whole course first or on closed-book attempts before any explanation.

This builds static handouts. When borrowing an interactive tutoring method, retain source verification, core-method grouping, short prerequisite explanations and specific error analysis; translate progressive hints into optional self-test hints followed by a separate complete answer. Do not wait for user attempts, prescribe a fixed number of problems to complete, infer mastery from page coverage, or promise performance/fatigue tracking, adaptive routing or pass-probability estimates. Interactive tutoring requires a separate user request, not a silent change of deliverable.

Continue within the writing scope the user has already requested. A sample gate is the agent's self-review, not a mandatory human approval or a reason to ask "continue?" after every page. Ask when resolving a consequential source ambiguity or changing scope, not for routine reading, writing and revision. Do not invent separate lecture notes to compensate for missed classes; integrate useful textbook/slide explanations into the problem/type page, unless the user asked for notes.

For **improving existing pages**, open the page and relevant sources, review the affected teaching dependencies, edit locally, read every changed teaching page back as a beginner, then run a focused mechanical check. Do not force workspace initialization, new dossiers, or the whole staged pipeline. Preserve internal type IDs, not a broken public order. For an authorized whole-pack structural revision, map old paths to new numbered pages and update references and navigation together; a local content fix alone is not permission to rename the whole pack.

For **teacher-list-led revision**, use the supplied current announcement, review slides or corrections to check the existing handouts before expanding historical-paper analysis. Distinguish an explicit exam scope from a list of重点 and from "以……为主"; the latter two do not prove exclusivity. Map each relevant source item to the actual explanation, method and worked problem it needs, marking missing/mentioned/taught rather than treating a link or matching title as coverage. Revise affected concepts and method selection as well as solutions. Do not wait for the user to ask whether newly provided sources were really integrated.

Match the deliverable to the user's requested footprint. If they want an entry and self-contained type pages, embed necessary mathematics, definitions and quick-reference material there instead of creating a glossary, timetable, mother-problem book and four separate summaries. The full-pack CLI still checks the standard pack/state contract; use focused Markdown checks plus AI reader audit for a deliberately smaller pack, and report that scope honestly rather than recreate rejected files to clear `final`. A reading sequence is not a calendar: do not invent daily study time, completion durations or timed drills without a planning request and usable constraints.

When the user says the pages are incomprehensible or asks to follow another course's style, rewrite a representative existing page's concept explanation and complete example first. Identify what the student cannot execute (reading a symbol, choosing a variable, setting a limit, taking a derivative), demonstrate it, then revisit the real question. A new glossary, reordered headings, a decision-tree label or a source-position table cannot substitute for that revision. Borrow useful teaching decisions from the reference, not a compulsory chapter count or separate-file inventory.

Writing is iterative: revisions to structure, depth or voice can be preference calibration, not evidence that every draft or tool failed. Apply the latest feedback and keep its reusable rationale in the course standard; do not repeatedly reset to the generic template. If the user rarely reads auxiliary pages, optimize where they actually read rather than minimizing file count as a goal. While a representative page's style is being reconsidered, do not propagate the rejected form across more drafts. An explicit instruction to stop subagents means stop their writers and do not relaunch them without renewed authorization; continue only the remaining authorized work.

Use focused Markdown checks for page revisions. Do not backfill state JSON, rename completed pages, add examples to meet a count or batch-insert prose merely to turn the full pipeline report green. If the user asks for pipeline completion, maintain genuine evidence records separately, preserve compatible paths through manifest mappings, and review any added problem for teaching purpose and duplicate identity before writing it directly. A schema gap is not an instruction to read checker source and reverse-engineer its keyword requirements.

For **a new study pack**, do not start with mechanical statistics, keyword parsing, or full-package generation. For messy papers, the default order is:

```text
阶段 0：读取 gold standard → 资料盘点与代表性真题/教材初读 → 教学编排（记入 quality-standard.md）→ source-map.json
阶段 1：AI 亲自写一份试卷精析样板 + 一份题型解析 gold page → tripwire check → reader audit
第一轮：逐卷精析 v0 → 题目卡
第二轮：跨卷聚类/复现分析 → 校正教学编排 → 回填精析 v1
备课轮：type-dossiers 题型备课卡 → 题型解析讲义页
收束轮：分析报告 → 四层备考包 → tripwire check → reader audit
```

Before any content work, read `references/exam-prep-gold-standard.md`. Treat it as the writing standard.
For a new or substantially rewritten type page, open [the handout reference](../templates/exam-type-handout.md): it describes concept explanation, method choice, complete worked problems and independent answers without prescribing a subject. Choose reasoning, calculation, argument, evidence analysis or other teaching forms appropriate to the actual course; do not force everything into a formula-substitution lesson. For an entry/README revision, use [the compact entry reference](../templates/exam-prep-entry.md). Adapt these references to the user's feedback. They do not require creating auxiliary files or replacing a course's already useful structure.
Also read `references/agent-runtime-context.md` when using feedback, examples, or prior conversation as evidence. Do not assume access to hidden maintainer context, exported logs, or private sample vaults unless the user provides readable files.

The core rule is simple: every explanation, worked solution, self-test answer, guide route, and type page paragraph must be written by the agent after reading source material. Do not use scripts, loops, state JSON, paper-cards, or dossiers to assemble body prose.

Before paper writing, use the manifest's canonical exam grouping. One real exam gets one `试卷精析` and one paper-card; paper sidecars, answer sidecars, combined paper+answer files, review versions, PDFs, and text-layer repairs are evidence roles for that canonical exam, not separate exams.

Inventory is not source reading: note whether each relevant source is text-readable, image-readable, not yet inspected or unavailable. Inspect actual chapter/slide contents; a deck named for one topic may include several, and a PDF labelled paper may contain both printed questions and student answers. For relevant scans, use available vision or prepare targeted OCR/extraction; if paid API use needs authorization, ask about that specific cost. Do not build a supposedly complete pack while treating a substantial uninspected source set as an optional afterthought. State partial coverage and its consequences instead of claiming unseen topics are absent.

Copy a reference pack's useful teaching patterns, not its file count, type IDs, or unsupported priorities. A navigation stub may identify planned work; it is not a finished guide. Formula cards, templates and study priorities are condensed from analyzed problems and audited teaching pages, not written from memory first and justified afterward. Keep draft/partial labels until the dependencies actually exist.

## Start

For a new pack only, initialize the AI-first workspace:

```bash
python student-os/scripts/exam_prep_build.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --papers-dir <papers-dir> \
  --json
```

This creates task/state files under `.student-os/state/exam-prep/...` and starter artifact locations under `courses/<course>/reviews/<scope>/`. These files are scaffolding and evidence/state holders, not finished study material.

## Stage 0 And Gold Sample

Before bulk generation, read the course sources and create a concrete local standard:

- `quality-standard.md`: target reader, source priority, teaching sequence with page responsibilities/dependencies and ordering reasons, page style, examples/self-tests rules, textbook grounding rules, and sample gate.
- `.student-os/state/exam-prep/<course>/<scope>/source-map.json`: papers, textbook/lecture/homework sources, answer sources, and known high-quality references.
- `.student-os/state/exam-prep/<course>/<scope>/gold-sample-task.json`: the first representative sample task.

### Teaching Arrangement Before Drafting

After reading representative real problems and textbook/lecture material, plan one coherent sequence for exam catch-up. Scope decides what belongs; knowledge and method dependencies decide what comes first; importance, method reuse and learning cost decide depth. Do not use frequency rank, taxonomy creation order or the textbook contents as an automatic teaching order.

Record each planned page's purpose, prerequisites, ordering reason and taught methods/problems briefly in the existing course quality standard. This is AI preparation, not another required report for the student. Teach essentials at first use next to a concrete operation and real problem; do not send the reader through a full prerequisite course. Split, merge or move material when one page mixes foundations with advanced applications. Revisit the provisional arrangement after synthesis and settle it before bulk type-page writing.

Public filenames use zero-padded reading positions (`01-主题.md`, `02-主题.md`); titles, entry and previous/next navigation follow that same sequence. `exam_type_id` remains an independent internal identity. For restructuring existing packs, inspect references, record old-to-new paths, then update links and stored paths together after writer handoff; stop to resolve collisions or ambiguous targets. Renames and exact path replacements may be mechanical; body integration must be authored by AI. Do not retain conflicting old and new routes or explain database keys to the learner. Quick reference is an in-page aid, not a separate teaching route.

Then write exactly one representative `试卷精析` sample and one representative `题型解析` gold page at its planned position. The default student has not attended lectures or done homework, so the sample must teach concepts before using them, include full past-paper problem text, and show full reasoning. The agent must open the actual paper, answer evidence, and textbook/lecture source before writing.

Check the sample before expanding:

```bash
python student-os/scripts/exam_prep_check.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --stage gold-sample \
  --json
```

If this fails, revise the sample. If it passes, perform reader audit before expanding. Do not generate dozens of files to hide a weak sample.

Reader audit for the gold sample must answer:

- Can a student tell what to open first?
- Is the worked example a complete, usable problem?
- Does the solution respond to that exact problem?
- Is the textbook concept explained as an exam action?
- Is the self-test answer concrete enough to check?
- What did the agent edit after noticing weak spots?

## Round 1: Paper v0

For each paper:

1. Read the canonical problem source and its source roles in the manifest: original paper first, combined paper+answer second, answer/review text only as checking evidence.
2. Write `试卷精析/<paper>.md` as a v0 teaching walkthrough, not a raw transcript.
3. Write the matching `paper-cards/<paper>.json` with `question_id`, `prompt_summary`, `solution_summary`, `initial_type`, `evidence_refs`, `confidence`, `repeat_status`, and notes.
4. Use `low` / `needs-review` when source evidence is unclear.
5. In v0, set repeat status to `unknown-pending-cross-paper-analysis` or `needs-review`; do not assert 原题复现 yet.

Check v0:

```bash
python student-os/scripts/exam_prep_check.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --stage paper-v0 \
  --json
```

## Round 2: Synthesis And Backfill

After paper-v0 passes:

1. Cluster question types in `taxonomy.json`.
2. Write cross-paper analysis, especially `分析/01-题型频率统计.md`, `分析/02-跨年原题重复记录.md`, and `分析/05-近年趋势与教考分离.md`.
3. Backfill each `试卷精析/<paper>.md` with a cross-paper relationship section: type links, original-repeat/close-variant/same-type status, related years/questions, and review priority.

For source-overlap claims, compare the actual givens, requested result, diagram and prescribed method. Distinguish an identical question, changed parameters, an added requirement, a shared method, and only a shared concept. Report observed sample counts and their denominator; "textbook covers the concepts" is not "all questions are textbook originals". Duplicate copies are not independent exams, but matching questions alone cannot prove two documents came from the same sitting. Historical final-paper sections may be evidence for a current midterm topic, not proof of its format, total score or future question pool. Keep those assumptions explicit.

Check synthesis:

```bash
python student-os/scripts/exam_prep_check.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --stage synthesis \
  --json
```

## Type Dossier Before Type Analysis

This section applies to a new full pipeline build, not mandatory state backfill for an existing-page or teacher-list-led revision. Do not write `题型解析/*.md` from a blank template. For each taxonomy type:

1. Read the matching paper-card question refs, cross-paper analysis, and v1 `试卷精析`.
2. Create `.student-os/state/exam-prep/<course>/<scope>/type-dossiers/<type-id>.json`.
3. Create `reviews/<scope>/题型备课卡/<type-id>.md`.
4. The dossier must include recognition cues, variants, method cards, formula cards, pitfalls, source question refs, worked example candidates, self-test candidates, confidence, and insufficient-evidence notes.
5. Dossier `worked_example_candidates` / `self_test_candidates` machine refs stay past-paper `paper-card.json#…` identities and must be disjoint. Human-facing Markdown cites the same past papers as readable text such as `2018-2019 第二学期 · 一.2`. When the user explicitly authorizes teacher/textbook exercises, put those on the teaching page with accurate non-past-paper labels and record the authorization in `quality-standard.md` or dossier `insufficient_evidence_notes` — do **not** invent fake paper-card refs for them. Do not invent 自编题/改编题/原创题, and do not relabel authorized teacher mocks or textbook exercises as past papers.

Check dossiers:

```bash
python student-os/scripts/exam_prep_check.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --stage type-dossier \
  --json
```

Then write `题型解析/*.md` as tutoring handout pages from the dossier. The dossier is preparation, not page prose. Explain method selection, applicability, executable steps with reasons, and how variants change the approach. Personally walk every question in the selected type's inspected pool against those explanations; patch missing methods or prerequisites instead of merely attaching method labels. Audit worked-example coverage and independent self-test coverage separately, and disclose gaps when the authentic pool cannot support both. This is an AI reasoning audit, not a checker-generated guarantee:

- Open the dossier and the referenced past-paper questions first.
- Open the relevant textbook/lecture material before explaining concepts.
- Give useful source-backed context. Include historical frequency, printed scores and repeat relationships only when supported; omit unsupported fields instead of inventing estimates or repeating unknown badges. A teacher-list item count is not exam frequency or a score weight. Keep AI study priorities distinct from official grading rules.
- Follow the agreed numbered teaching sequence. Teach recognition cues, necessary concepts at first use, operations/reasons, suitable demonstrations, real problems and transfer. Organize flexibly; these are teaching responsibilities, not eleven mandatory headings. Reusable quick-reference sections must not introduce a competing reading order.
- Read authoritative material before explaining concepts. Keep precise evidence in the associated source map, dossier or appendix; the prose must explain the idea, not send the student to a slide position. For linked grounding use `page_grounding: {<type-id>: [{"path": "vault-relative/source.md", "locator": "section/figure/example"}]}` in source-map, or the same records in a dossier's `textbook_refs`. Old body citations remain supported.
- Allocate past-paper problems across methods before writing: each method needs a teaching example and an independent self-test where available. The same problem with another solution is still a duplicate. Reduce counts and describe gaps when evidence is insufficient. Label minimal concept demonstrations as demonstrations, not past-paper questions or self-tests.
- Put the actual problem text in the page. Source links alone are not enough.
- Explain textbook grounding precisely enough to study from it: prefer textbook/lecture subsection, figure number, problem diagram, or chapter anchor. Do not use answer keys as concept authority.
- Use "action sentence + formula + short note": what to judge first, what to write next, how to substitute, how to check, and what to answer.
- Default target: at least 5 worked examples and 4 self-tests. If evidence is insufficient, reduce counts and state the gap; teaching quality is AI self-audit, not a tripwire quota.
- Every example/self-test must cite a readable source matching its real role (past paper like `2024-2025 第二学期 · 一.2`, or an authorized teacher/textbook label when that pool was agreed). Example and self-test sources must not overlap. Keep `.json#` refs out of human-facing Markdown.
- Choose examples and self-tests to cover the method cards and common variants in the dossier, not just to fill a count. This coverage judgment is AI work: each worked example should name the method/variant it teaches, explain what to notice first, and include a transfer cue; each self-test should state which method/variant it trains. The tripwire only checks render/structure facts (placeholders, math/tables, machine-ref leaks, author-invented labels, human-facing source-label overlap, scaffold/state integrity) — not training-target labels or teaching quality.
- Do not copy a universal worked-solution paragraph across examples. Each solution must name the exact givens, the exact first relation, the exact computation, and the exact check for that problem.

## Check

Self-audit against `references/exam-prep-execution-core.md` first. When reconciling sources or auditing drafts, also use the matching sections of `references/exam-prep-gold-standard.md`. Reconcile changed source facts through the affected deep dive, type page, answer, formula card and entry; do not merely append a source column to stale content.

Final tripwire (render/structure only — not teaching quality, section titles, or example counts):

```bash
python student-os/scripts/exam_prep_check.py /path/to/vault \
  --course <course-key> \
  --exam-scope <期中|期末> \
  --stage final \
  --json --write-report
```

Passing means scaffolds/render/structure did not obviously break. It does **not** prove readability, teaching quality, or mathematical correctness, and it does **not** require census skeleton keywords. Before reporting completion, finish the execution-core self-audit: read the entry and affected pages in numbered order, verify first-use concepts and method dependencies, and repair jumps or circular references in the prose. Include concrete findings, not a claim that numbering or `issue_count: 0` proves learnability.

## Hard Rules

- Follow `references/exam-prep-execution-core.md`; do not reverse-engineer checker keywords for a green report.
- Do not deliver only `题型频率统计.md`.
- Do not treat `issue_count: 0` as proof of teaching quality; it is only a render/structure tripwire.
- Do not report a broad exam-prep request as complete without a concrete reader audit against the execution core.
- Do not use batch scripts or loops to generate lecture body text, example explanations, self-test answers, or guide prose.
- Do not use batch regex scripts to patch teaching prose after tripwire failures; open the page, read the context, and edit the local paragraph/solution/answer yourself.
- Do not bulk-generate the whole pack before a gold sample passes your self-audit.
- Do not invent examples or self-tests. Default to disjoint past-paper questions. When the user explicitly includes teacher-listed textbook exercises, label those accurately and do not call them past papers; a continuing past-paper-only restriction still takes precedence and any pool expansion needs agreement.
- Do not cite only paper-card refs without including usable problem text.
- Do not reuse the same past-paper question as both a worked example and a self-test.
- For a new full pipeline build, prepare the matching type dossier before the type-analysis page. Existing-page or teacher-list-led revisions do not require recreating that pipeline.
- Do not mark AI output as human verified.
- Do not let scripts decide teaching semantics.
- Do not let subagent drafts enter the final pack without main-agent reader audit and local edits where needed.
- If source format is chaotic, spend effort on `试卷精析` and `paper-cards` first.
- If a generated page feels unreadable, fix the prose and examples directly; do not hide behind a passing tripwire report.
