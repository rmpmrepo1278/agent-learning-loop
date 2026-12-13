# Proposal template (staging)

The agent's — and any curator's — only write path. A proposal lands in
staging; the weekly review promotes, rewrites, or rejects it. The proposer
must not promote, approve, deploy, or close their own proposal.
Machine form: `schemas/proposal.schema.json`.

---

## Proposal: <one-line friction or improvement>

- **Proposer:** <agent / curator job / human>
- **Date:** YYYY-MM-DD
- **Source:** <qualifying source per SPEC §2.1: correction / approved
  example / verified incident / reviewer verdict, with dated evidence.
  "I noticed a pattern" is a guess — label it GUESS and route it to the
  guesses store instead>
- **Scope:** <job / skill / channel / behaviour affected>
- **Dedup check:** <queue + rejected registry searched YYYY-MM-DD;
  result: no match / matches LL-000 (appended as recurrence) /
  matches RJ-000 (return condition: met? evidence?)>

**Observed:** <what happens now, with receipt>

**Expected:** <what should happen>

**Proposed change:** <one sentence>

**Diff / exact change:** <for file edits: the proposed diff or a link to
it; for behaviour/config: the exact setting and value. "Improve the
prompt" is not a change>

**Rationale:** <why this change, why now, what evidence supports it>

**Removal path:** <one-step undo>

**Shadow plan:** <synthetic cases; sanitized replay if applicable and
authorized; metrics expected to move; how the removal path will be
exercised>

**Risks:** <what could regress; what the proposer is unsure about —
labelled as uncertainty, not buried>
