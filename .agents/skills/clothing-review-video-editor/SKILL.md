---
name: clothing-review-video-editor
description: Analyze, plan, review, and render voiceover-ready clothing review videos in this repository while preserving the creator's learned editing logic. Use for new raw footage, historical-reference comparison, EDL changes, preview generation, or incorporating creator feedback.
---

# Clothing Review Video Editor

Priority correction (2026-11-07): choose the intro scale by the product category. Tops use one continuous polished half-body intro focused on the top; sets, dresses, skirts and trousers use full-body intros. For tops, show full-body styling after the explanation, and include both half-body and full-body beauty views in the closing section. The older unconditional full-body intro rule below is superseded. Current code audits have not implemented this category distinction or closing dual-view coverage; verify manually and follow docs/feedback/军绿色上衣v1_品类首尾复盘_20261107.md.

Create an explainable silent edit from raw footage so the creator can record voiceover against it. Treat the repository as accumulated editorial knowledge, not as a trained visual model.

## Before selecting clips

1. On a new computer, run `python -m backend.doctor` first and follow `docs/new-computer-checklist.md`. Read `config/creator-editorial-profile.json` and the newest entries linked from `docs/feedback/README.md`. If the task uses historical references, also read the relevant file under `docs/analysis/`.
2. Copy and fill `config/task-intake.example.json` for the local task. Explicit creator instructions and garment/category/component mapping take priority over filename guesses.
3. Inventory every raw file, including short retakes. Group by garment, category, component, color, and take. Capture date and filename are clues, not edit order.
4. Keep reference videos and raw footage read-only. Never render from a published reference video or commit user media.

## Build the plan

- Create an editable EDL before rendering. Every selected range needs source file, source time, reason, confidence, visual role, `editorial_stage`, and suggested voiceover topic.
- Arrange each garment by information: `intro` → `appearance_material` → `fit_function` → `side_back` → `beauty_ending`. Do not follow capture order when it conflicts with this structure.
- Treat the per-garment `intro` separately from the episode-wide opening overview. A garment intro uses exactly one continuous, polished clip: tops use `half_body`; sets, dresses, skirts and trousers use `full_body`; do not cut half-body → full-body → half-body in the first seconds. Half-body and detail footage begin after this hook.
- Mark `garment_kind`. For `outfit_set`, target 90–120 seconds and label explanation clips with `product_component: upper`, `lower`, or `both`. Both upper and lower must have useful voiceover footage.
- If the plan is short, search other takes or request a retake. Do not fill time with repeated poses, mirror checks, preparation, bad expressions, exposure, or unrelated actions.
- Keep categories together in a multi-garment episode. Opening overview order may differ from body order. Each overview garment uses a 0.6-second half-body shot and a 0.6-second full-body shot unless the current instruction overrides it.

## Review before delivery

- Run `backend.quality_gate` with the source directory and review ledger. Fix blocking structure, duration, component, ending, and evidence findings before treating the plan as ready.
- Give the first and last beauty sections the strictest visual review. The opening creates purchase interest, the ending reinforces it after the explanation; necessary semantic cuts in the middle are less damaging but still need coherent action boundaries.
- Inspect selected clips in normal-speed continuous playback. For ordinary frontal footage, off-camera glances are not allowed; sampling is only a candidate screen. Check expression, exposure, preparation actions, and both sides of every cut.
- Render a silent preview from raw footage, decode-check it, then have the creator mentally rehearse the real voiceover. Duration is accepted only after the intended topics fit naturally.
- Report exactly what is automated and what remains human-reviewed. Do not claim that the repository can automatically reproduce a prior quality level on unseen footage.

## Learn from feedback

Record concrete feedback with output time, source range, cause, correction, and validation status. Update the creator profile when feedback changes a reusable decision, and add a meaningful audit or test when the rule can be checked mechanically. Preserve specific examples as evidence without turning every isolated exception into a universal rule.

Read [references/quality-gates.md](references/quality-gates.md) before approving a complete episode or preparing a handoff to another computer.

For narrated-reference analysis, read docs/analysis/11月6号_创作者含口播成片对照.md and retrieve applicable cases. Map spoken topics to visible actions and wearing states, distinguish functional manipulation from preparation, and preserve completed states. Ordinary duration target is 80–120 seconds; a 60-second simple-item exception requires a reason. Historical exceptions never silently override current creator instructions.
