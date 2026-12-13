# Proposal: curator edits managed skills directly, unreviewed

- **Proposer:** example-agent (curator job)
- **Date:** 2026-01-04
- **Source:** verified incident — curator job log 2026-01-03T01:18Z patched
  skill `example-skill` twice; no approval record; prior version
  unrecoverable
- **Scope:** skill curator job; all managed skills
- **Dedup check:** queue + rejected registry searched 2026-01-04; no match

**Observed:** I applied edits to a live skill with no approver and no
recoverable diff. Nothing in the system flagged it.

**Expected:** My edits are proposals. A reviewer gates them; every applied
edit carries a diff and a rollback.

**Proposed change:** Make the curator propose-only: lock managed skills and
write proposals (diff + rationale + evidence) to
`staging/curator-proposals/` for weekly review.

**Diff / exact change:** config `curator.mode: apply` → `curator.mode:
propose`; managed skills set read-only for the curator identity.

**Rationale:** The improvement path should exist; the silent path should
not. Proposals keep the value, review removes the risk.

**Removal path:** Revert the one config value and unlock skills; staged
proposals are inert.

**Shadow plan:** Synthetic curator runs against a fixture skill set:
assert zero live writes, proposals well-formed, diffs apply cleanly in a
sandbox; exercise removal path (unlock + revert) once. No replay — the
incident is fully described by its log.

**Risks:** Review latency may slow genuine skill fixes; mitigated by the
weekly cadence and an expedited path for principal-approved fixes.
Uncertainty: whether proposal volume will exceed review capacity —
measure intake for the first month (SPEC §8).
