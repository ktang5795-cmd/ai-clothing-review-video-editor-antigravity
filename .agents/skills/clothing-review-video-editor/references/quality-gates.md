# Quality gates and portable handoff

## Complete-episode gate

Run `python -m backend.quality_gate --scope episode` as the machine-checkable part of this gate. A passing report does not replace the human checks below.

- Every raw file is catalogued; short retakes remain candidates.
- Garments are grouped by category, with no unexplained interleaving.
- Opening overview contains half-body and full-body views for every included garment.
- Each garment begins with exactly one continuous polished clip. Tops use half-body; trousers, skirts, dresses and sets use full-body. The hook does not alternate near/far framing.
- After the hook, each garment keeps material topics together, keeps fit/function topics together, then shows side/back and ends with clean beauty footage.
- Duration is advisory: 80–120 seconds for ordinary items and 90–120 seconds for sets are capacity references, not hard limits. The editable long cut keeps all independently useful reviewed material in order so the creator can subtract against the real voiceover. Sets still require distinct upper and lower explanation coverage.
- Every garment closes with reviewed half-body and full-body beauty footage; opening or overview clips do not satisfy closing coverage.
- Required wearing states such as open/closed, stand/folded collar, tucked/untucked, and inner/outer are listed before delivery and covered by stable result footage.
- No segment is kept merely to reach a duration target, and no useful segment is removed merely because a target was reached. Missing useful material is reported as missing or retake-needed.
- Normal frontal clips have been watched continuously for gaze, expression, exposure, grooming, mirror checks, failed takes, and cut boundaries.
- Opening and ending beauty footage receives the strictest review because it drives initial interest and final purchase confidence. Middle explanation cuts may be more frequent when the topic and action remain coherent.
- The preview contains only raw-source video, passes full decode, and has been rehearsed against the intended voiceover.
- Creator feedback is recorded as pending, revised-awaiting-review, or verified. Only creator-confirmed results are verified.

## What Git transfers

Git transfers the repository skill, creator profile, code, EDL schema, audits, tests, text feedback, and selected source-time examples. This preserves the decision process for another Codex instance.

Git does not transfer raw footage, published references, previews, FFmpeg binaries, Python environments, local models, caches, or `config/runtime.local.json`. Copy media privately and install/reconfigure runtime tools on the new computer. Historical reference videos are optional for running the pipeline, but are needed when a new comparison or deeper style analysis depends on their actual frames or audio.

Consistent procedure can be transferred; identical judgment cannot be guaranteed across unseen footage, model versions, or missing references. The practical acceptance test is a new complete episode reviewed by the creator, followed by another episode without case-specific corrections.
