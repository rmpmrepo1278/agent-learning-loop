# Queue entry template

Copy into the queue render (or fill the JSON form —
`schemas/queue-entry.schema.json`). Every field is required before the
entry may leave `staging`. Title states the friction, not the solution.

---

## LL-000 — <one-line friction>

- **Status:** staging | ready | shadow | approved | live | verified | rejected | withdrawn
- **Date observed:** YYYY-MM-DD
- **Source:** <dated evidence: message ref / log timestamp / job id / receipt path / verdict>
- **Scope:** <exactly what is affected: job / skill / channel / behaviour>
- **Owner:** <who runs the shadow test>
- **Reviewer:** <who gates it; not the proposer>

**Observed:** <what happened, with the receipt>

**Expected:** <what should happen instead>

**Proposed change:** <one sentence; if it needs two, split the entry>

**Removal path:** <one-step undo: restore / re-lock / revert / disable —
written before approval, exercised in shadow>

**Shadow result:** <link to re-runnable evidence + before/after table, or
`pending` / `inconclusive: <reason>`>

**Live check:** <check where the human uses the agent + evidence, or
`pending: <reason>`>

**Recurrences:**
- YYYY-MM-DD — <dated evidence of the same friction>

**History:**
- YYYY-MM-DD — <actor>: staging → ready (<evidence>)
