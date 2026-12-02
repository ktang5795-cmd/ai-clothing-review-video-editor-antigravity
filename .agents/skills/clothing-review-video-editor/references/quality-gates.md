# Delivery checks and portable handoff

The editorial policy is maintained in `docs/editorial-playbook.md`, especially R04, R06–R11. This reference is a delivery route, not a second copy of that policy.

Before episode assembly, verify actual local artifacts: all-source inventory and action/rejection/uncertainty coverage, each garment's candidate and selected capacity, independent garment videos, real review records and gate results. A JSON plan or garment files split from an already assembled episode do not establish this sequence.

Run `backend.quality_gate` for the appropriate scope and `backend.delivery_check` for episode delivery. Separate machine consistency, full decoding, continuous visual review and creator confirmation. Source range or speed changes require fresh review evidence. Pending playback cannot be reported as ready.

A current-task explicitly authorized diagnostic must remain labeled unreviewed, list incomplete work and failures, and cannot replace known fixes or become a standing waiver. Reuse authorization already provided within its actual scope; do not ask for it again merely because an old skill paragraph says to ask.

For source-only media, topic/action completion, clean intro/ending, set components, wearing-state results and technical quality use the corresponding canonical sections. Historical failures and migration exceptions are indexed in `docs/rules-consolidation.md`.

Git transfers rules, code, schemas, tests and sanitized cases. It does not transfer raw media, reference videos, previews, task evidence, Python/FFmpeg installations, models, caches or runtime.local.json. On another computer run the documented preflight and validate actual first-delivery results on unfamiliar footage; do not promise identical judgment from a clone.
