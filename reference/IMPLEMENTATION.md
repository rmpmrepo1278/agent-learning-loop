# Reference implementation outline

A conforming implementation needs no database and no service: one
directory, JSON + Markdown, in git. This outline describes the reference
shape and CLI surface; language and hosting are free (a single-file
Python/Node/Go program with no dependencies beyond a JSON-Schema validator
is sufficient).

## File layout

```
learning/
  queue.json            # the store: entries, rejected_ideas,
                        # confirmed_preferences, guesses, governance
  queue.md              # generated human render (never hand-edited)
  staging/              # the agent's ONLY write path
    proposals/          # proposal records (md and/or json)
    curator-proposals/  # curator output: diff + rationale + evidence
  evidence/
    ll-001/             # shadow logs, replay reports, before/after tables
    ll-002/
  reviews/
    2026-01-12.md       # weekly review records (+ .json if machine-read)
  schemas/              # vendored copies of the spec schemas
  backups/              # timestamped queue.json snapshots + checksums
```

Invariants:

- `queue.json` is the source of truth; `queue.md` is rendered from it.
  Hand-editing the render is a defect — the next render overwrites it.
- Writes are atomic (write temp file, fsync, rename) and serialized with a
  lock file; every mutation first snapshots `queue.json` to `backups/`
  with a checksum. Backup retention is stated (e.g. keep last 30) and a
  restore is exercised periodically.
- The whole directory is in git; each mutation is a commit whose message
  names the entry id and transition. Git history is the audit trail;
  `history[]` in each entry is the readable summary.
- Permissions enforce governance: the agent identity can write only under
  `staging/`; queue writes require the operator identity. Where the OS
  can't express this, the CLI checks the caller's role and refuses —
  and the refusal is logged.

## CLI surface

Command name below is `lloop`; any name works. All commands support
`--json` for machine output. Mutating commands record actor, timestamp,
and evidence into `history[]` and refuse transitions that violate the
lifecycle guards (SPEC §4).

```
lloop init [--principal NAME] [--operator NAME] [--reviewer NAME]
    Create learning/ with an empty queue, governance block, schemas.

lloop propose --from proposal.md|proposal.json
    (Agent-safe.) Validate against proposal schema, run dedup check,
    write into staging/proposals/. Guesses route to the guesses store.

lloop staging list | show <proposal>
    Review staging before the weekly review.

lloop promote <proposal> --owner NAME --reviewer NAME
    (Operator.) Create the LL- entry in `ready`; refuses incomplete
    fields or a dedup/registry match without --recurrence-of/--returns.

lloop add --from entry.json
    (Operator/reviewer/verifier.) Create an entry directly from a
    qualifying source, with the same validation as promote.

lloop list [--status STATUS] [--stale-days N]
lloop show <LL-id>
    Read views. --stale-days surfaces entries idle in a state.

lloop dedupe-check "<friction text>"
    Search entries + rejected registry; print matches with return
    conditions. Run before every add/promote (SPEC 3.4).

lloop shadow record <LL-id> --outcome pass|fail|inconclusive \
      --evidence PATH [--metrics metrics.json] [--removal-exercised]
    Attach shadow evidence; moves ready -> shadow. A `pass` is refused
    unless metrics show zero regressions, no worsened metric, and
    --removal-exercised is set (SPEC 5.4).

lloop approve <LL-id> --by NAME [--waiver "principal-approved reason"]
    shadow -> approved. Refuses approver == proposer; refuses without a
    shadow pass unless a principal waiver is recorded.

lloop apply <LL-id> --by NAME --evidence REF
    approved -> live. Records exactly what was applied; deviation from
    the approved change sends the entry back to shadow.

lloop verify <LL-id> --by NAME --evidence REF
lloop verify <LL-id> --pending "reason"
    live -> verified with live-check evidence, or record pending.

lloop reject <LL-id|proposal> --by NAME --reason "..." \
      --return-condition "..."
    Move to the rejected registry (RJ- id) with decision_status.

lloop withdraw <LL-id> --by NAME --reason "..." [--superseded-by LL-id]

lloop recur <LL-id> --evidence REF
    Append a dated recurrence (SPEC 3.4).

lloop guess add "..." --evidence REF [--confidence low|medium|high]
lloop guess confirm <n> --by PRINCIPAL --source REF
    Guesses store; confirm is principal-only and moves the item to
    confirmed_preferences with the confirmation as source (SPEC 3.3).

lloop review new [--date YYYY-MM-DD]
    Scaffold a weekly review record pre-filled with staging items,
    shadow results, live entries, and metrics (SPEC 6.4, 8).

lloop metrics [--since DATE]
    Intake, promotion rate, shadow pass rate, escapes, recurrences,
    time-in-state, breaches, registry saves (SPEC 8).

lloop validate
    Schema-validate queue.json, check lifecycle invariants (no verified
    without live_check evidence, no approved without shadow pass/waiver,
    approver != proposer, ids unique and never reused, confirmed/guess
    separation). Exit non-zero on any violation; suitable for CI/cron.

lloop render
    Regenerate queue.md from queue.json.

lloop backup | restore <snapshot>
    Snapshot/restore with checksum verification.
```

## Enforcement points (where the spec becomes code)

1. **Role check on every mutation** — agent identity: `propose` and
   read-only commands only. Anything else is refused and logged; the log
   line is the seed of a governance-breach entry.
2. **Transition guards** — the state machine rejects illegal jumps
   (e.g. `staging → live`, `live → verified` without evidence).
3. **Shadow-pass arithmetic** — `shadow record --outcome pass` validates
   the metrics instead of trusting the caller.
4. **Dedup gate** — `add`/`promote` run the registry+queue search and
   require an explicit flag to proceed past a match.
5. **No silent edits** — any direct modification of `queue.json` outside
   the CLI is detectable: `validate` checks `history[]` continuity and
   the git diff shows the change.

## Conformance tests (minimum set)

- Proposal from agent identity lands in staging; same identity cannot
  promote/approve/verify (refused + logged).
- Incomplete entry cannot reach `ready`.
- Duplicate friction appends a recurrence instead of a second entry;
  rejected idea returning unchanged is closed by registry reference.
- Guess cannot be confirmed by anyone but the principal.
- Shadow `pass` with regressions > 0 or a worsened metric is refused;
  `inconclusive` cannot be approved without a waiver.
- Approver == proposer is refused.
- `verified` without live-check evidence is refused; `--pending` keeps
  the entry `live`.
- Removal path flag required for shadow pass.
- Backup → mutate → restore round-trips byte-identically (checksum).
- `validate` catches a hand-edited queue.json that breaks an invariant.

## Adapting to a specific agent

- **Hermes / OpenClaw-style agents:** point the curator/skill-improver at
  `staging/curator-proposals/`, lock managed skills, and feed delivery/
  alerting incidents in as verified-incident entries.
- **Claude Code / coding agents:** proposals are diffs to `CLAUDE.md`,
  skills, or hooks; shadow mode is the test suite + a fixture repo;
  the weekly review is a PR review with the queue in the repo.
- **Any agent:** if it has prompts, memory, tools, or scheduled jobs, it
  has surfaces the loop governs. Start with one entry (curator
  propose-only is the proven first item) and one weekly review.
