---
name: clothing-review-video-editor
description: Analyze, plan, review, and render voiceover-ready clothing review videos in this repository while preserving the creator's learned editing logic. Use for new raw footage, historical-reference comparison, EDL changes, preview generation, or incorporating creator feedback.
---

# Clothing Review Video Editor

Priority correction (2026-11-12): read `docs/feedback/20261112_先解决返工与逐期学习闭环.md` first. Build complete source action events before the EDL; do not shrink required events to match selected clips. Record uncertain ranges separately, review every garment to the same continuous-playback standard, and assemble a complete episode only after each garment passes. Gray-set v9 omitted the second leg lift and is not an approved template. After receiving the creator's finished video, compare it with source footage and our EDL, especially footage we wrongly rejected or left uncertain.

Priority correction (2026-11-08): choose the intro scale by the selling product category. Tops use one continuous polished half-body intro; trousers, dresses, skirts and sets use full-body intros. For tops, show full-body styling after the explanation, and include both half-body and full-body beauty views in the closing section. The code audits the intro scale when product_category is explicitly labeled; it cannot verify the visual truth or the closing dual-view coverage. Follow docs/feedback/20261108_正文开头按品类确认.md.

Create an explainable silent edit from raw footage so the creator can record voiceover against it. Treat the repository as accumulated editorial knowledge, not as a trained visual model.

When given a new raw-footage directory and asked to cut an episode, follow `docs/one-pass-task-workflow.md` without pausing after routine inventory, grouping, sampling, or fixable tool errors. The first review handoff is a sufficiently long, source-only single-garment sample with an EDL, capacity comparison, and honest review status; a short sampled diagnostic is not that milestone. Continue independent garments while awaiting creator feedback. Keep the per-garment continuous-playback gate intact before assembling an episode.

## Before selecting clips

1. On a new computer, run `python -m backend.doctor` first and follow `docs/new-computer-checklist.md`. Read `config/creator-editorial-profile.json` and the newest entries linked from `docs/feedback/README.md`. If the task uses historical references, also read the relevant file under `docs/analysis/`.
   Check `docs/analysis/20261112_历史对照复盘覆盖与待办.md` before calling any historical comparison complete; sampled source anchors and full-length ASR do not establish shot-by-shot, frame-accurate review.
2. Copy and fill `config/task-intake.example.json` for the local task. Explicit creator instructions and garment/category/component mapping take priority over filename guesses.
3. Inventory every raw file, including short retakes. Group by garment, category, component, color, and take. Capture date and filename are clues, not edit order.
   After grouping, ask once for the episode body order if the creator has not supplied it. Record it separately from the overview order and use it before assigning voiceover capacity. Continue logging source actions while waiting.
4. Keep reference videos and raw footage read-only. Never render from a published reference video or commit user media.

## Build the plan

- Apply the creator's 2026-11-27 confirmation: a clearly purposeful product demonstration may be retained, including moving hair to show a fur hood's effect on hair. Record its topic and visible result. Continue rejecting unrelated grooming and mirror checks.

- Create an editable EDL before rendering. Every selected range needs source file, source time, reason, confidence, visual role, `editorial_stage`, and suggested voiceover topic.
- Arrange each garment by information: `intro` → `appearance_material` → `fit_function` → `side_back` → `beauty_ending`. Do not follow capture order when it conflicts with this structure.
- Treat the per-garment `intro` separately from the episode-wide opening overview. A garment intro uses exactly one continuous, polished clip: tops use `half_body`; sets, dresses, skirts and trousers use `full_body`; do not cut half-body → full-body → half-body in the first seconds. Half-body and detail footage begin after this hook.
- Mark `garment_kind`. For `outfit_set`, label explanation clips with `product_component: upper`, `lower`, or `both`; both parts need useful voiceover footage. Treat 90–120 seconds only as a capacity reference, not a cutoff.
- Build a sufficiently long editable cut: after rejecting unusable footage and equivalent retakes, keep all independently useful reviewed material in editorial order so the creator can subtract against the real voiceover. Do not delete useful material merely because a reference duration was reached.
- If the plan is short, search other takes or request a retake. Do not fill time with repeated poses, mirror checks, preparation, bad expressions, exposure, or unrelated actions.
- Follow the creator's body order ahead of category grouping. When the order reflects the creator's preference, cut the first garment sample first and give it the most room for useful footage. Three minutes is acceptable when the first garment supports it. Later garments can be shorter while retaining key information and complete demonstrations. Opening overview order may differ from body order. Each overview garment uses a 0.6-second half-body shot and a 0.6-second full-body shot unless the current instruction overrides it.

## Review before delivery

- Run `backend.quality_gate` with the source directory and review ledger. Fix blocking structure, component, ending, and evidence findings before treating the plan as ready. Duration findings are capacity advisories; missing topics or wearing states remain blockers.
- Give the first and last beauty sections the strictest visual review. The opening creates purchase interest, the ending reinforces it after the explanation; necessary semantic cuts in the middle are less damaging but still need coherent action boundaries.
- Inspect selected clips in normal-speed continuous playback. For ordinary frontal footage, off-camera glances are not allowed; sampling is only a candidate screen. Check expression, exposure, preparation actions, and both sides of every cut.
- Render a silent preview from raw footage, decode-check it, then have the creator mentally rehearse the real voiceover. Duration is accepted only after the intended topics fit naturally.
- Report exactly what is automated and what remains human-reviewed. Do not claim that the repository can automatically reproduce a prior quality level on unseen footage.

## Learn from feedback

Follow `docs/feedback-learning-workflow.md`. At task intake, retrieve relevant cases by garment and action and save a task-local rule application log. Apply each relevant rule during selection, EDL planning and review, recording source/output timecodes and verification status. Track a corrected example separately from validation on a later episode. Repeated failures require checking whether the rule was missing, misinterpreted or skipped.

Record concrete feedback with output time, source range, cause, correction, and validation status. Update the creator profile when feedback changes a reusable decision, and add a meaningful audit or test when the rule can be checked mechanically. Preserve specific examples as evidence without turning every isolated exception into a universal rule.

Read [references/quality-gates.md](references/quality-gates.md) before approving a complete episode or preparing a handoff to another computer.

For narrated-reference analysis, read docs/analysis/11月6号_创作者含口播成片对照.md and retrieve applicable cases. Map spoken topics to visible actions and wearing states, distinguish functional manipulation from preparation, and preserve completed states. The old 80–120-second ordinary-item and 90–120-second set ranges are planning references only. Useful-content coverage and creator subtraction determine final duration; historical examples never silently override current creator instructions.
