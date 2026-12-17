---
name: clothing-review-video-editor
description: Analyze, plan, review, and render voiceover-ready clothing review videos in this repository while preserving the creator's learned editing logic. Use for new raw footage, historical-reference comparison, EDL changes, preview generation, or incorporating creator feedback.
---

# Clothing review video editor

Create explainable source-only silent edits for the creator to voice over in mobile Jianying. Repository knowledge is a maintained decision process, not a trained visual model.

## Read and route

- Read `AGENTS.md` and choose the task workflow first: new footage uses the fixed reading order in `docs/one-pass-task-workflow.md`; reference comparison uses `docs/feedback-learning-workflow.md`. Establish current-task facts, then read the canonical playbook/profile and newest feedback index, and retrieve applicable cases after grouping. Do not load all historical reports by default or repeatedly reload unchanged material.
- New footage: execute `docs/one-pass-task-workflow.md`. Group all long takes and short retakes, confirm body order once, independently log source actions and results before creating the EDL, and proceed to a sufficiently long playable first-garment sample without stopping at routine intermediate steps. Continue independent work while awaiting feedback.
- Reference comparison or creator feedback: execute `docs/feedback-learning-workflow.md`. Compare reference, raw sources and our version; prioritize wrongly rejected or uncertain footage the creator used. Keep first delivery distinct from feedback-driven revisions.
- New computer: read `docs/local-capability-transfer.md` and `docs/new-computer-checklist.md`, then run `python -m backend.doctor` with actual runtime paths. Tool readiness does not establish visual review.

During editing, follow the workflow lookup table: question → relevant R section → applicable case and counterexample → current source footage/context → decision → EDL → actual review. Save local source/output ranges, actions, evidence method and remaining uncertainty in the rule-application log (example: `config/rule-application.example.json`). Reading a rule or filling a template is not application evidence; the renderer does not automatically enforce this log. Report concrete applications at result handoffs.

## Invariants

- Current explicit creator/user instructions override defaults and historical observations. See `docs/rules-consolidation.md` for superseded rules; history is evidence, not another active policy.
- Keep raw media read-only and render only from raw sources. Keep all task media, evidence and local records in one external task directory; Git receives code and sanitized knowledge only.
- Use source-observed complete action events, explicit rejections and uncertainty. Do not define required events from already-selected clip boundaries or invent safe cut points from sparse sampling.
- Keep independently useful content for creator subtraction; duration targets are advisory. Apply category-specific single-clip intros, distinct upper/lower set coverage, required wearing-state results and clean half/full endings from the playbook.
- Check internal unwanted actions as well as cut boundaries. Purposeful product operations and natural beauty-pose motion are not automatically grooming; accidental underwear exposure remains excluded.
- Complete independent garment videos and genuine review records before assembly. Watch selected footage and cuts continuously; sampling, labels, successful decoding and machine checks are not visual approval. Modified ranges or speed invalidate old review evidence. To prevent context bloat and API 5-minute stream timeouts (fast 30–40 min episode workflow):
  1. **Default coarse review = 1fps timecode-burned HD contact sheets (`scripts/make_contact_sheets.py`)**, NOT uploading MP4 files to the model. Generate 5×4 JPG grids (20s per sheet, 270×480 per tile, exact source timecode burned top-left) in ~30s with `--workers 4`, then dispatch isolated `research` subagents (`Model="flash"`) to read each garment's JPG sheets and return compact tabular timecode logs (≤ 800 chars per 60s).
  2. **Fine inspection for fast/uncertain actions**: for tricky cut boundaries or sub-second gestures (blinks, hair touches, tag flashes), run `scripts/make_contact_sheets.py --start X --end Y --fps 4` (0.25s/tile) on that 5–15s window rather than loading long MP4s. Only use lightweight MP4 proxy chunks (≤ 60s, 1 chunk per subagent) when audio is required (e.g. creator reference voiceover retrospectives).
  3. **Batch & persist**: run subagents in waves of 4–6, immediately persist returned review tables to `<task_dir>/analysis/reviews/`, and keep main context compact (if main context nears ~150K tokens or hits repeated timeouts, save progress to disk and compact/hand off).
  4. **Parallel batch rendering (`scripts/batch_render.py`)**: render independent garments concurrently (`--workers 3`, supports `--tones none,overcast_crisp` and `--concat-prefix`) instead of serializing single-file renders.
- Run `backend.quality_gate` and episode `backend.delivery_check`. An explicitly permitted current-task diagnostic remains unreviewed and does not waive other work or become a reusable waiver. Never mark playback pending as ready.
- Preserve versioned EDLs, source/output timecodes, actual evidence status and creator feedback. Rule recording, example correction, creator confirmation and next-episode validation are separate outcomes.

The detailed delivery/state checklist is in [references/quality-gates.md](references/quality-gates.md); it routes back to the same canonical rules rather than defining another editorial policy. Legacy work scripts and sample timecodes must not be treated as validated generators for unseen footage.
