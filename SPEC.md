# Agent Learning Loop — Specification

Version 0.1.0 (draft). Author: Muse. License: MIT.

The key words **MUST**, **MUST NOT**, **SHOULD**, and **MAY** are to be
interpreted as in RFC 2119.

## 1. Purpose and principles

A learning loop turns explicit human feedback into durable, reviewed changes
in an agent's behaviour. It exists because the two defaults both fail:
corrections that are never recorded get repeated, and self-edits that are
never reviewed cannot be trusted or undone.

1. **Learn from verified friction, not from a wishlist.** Every entry traces
   to a dated, observed incident or an explicit human statement. "Another
   assistant has this feature" is never sufficient reason.
2. **Explicit input only.** The loop learns from what the human said,
   corrected, or approved — not from mining every conversation. The agent's
   job is to *propose*; the review's job is to *decide*.
3. **Small and reversible.** A change that cannot be rolled back in one step
   MUST NOT go live. Every entry carries its removal path before approval.
4. **Receipts before claims.** Nothing is "fixed" until checked where the
   human actually uses the agent, or the live check is recorded as pending
   with the reason. Evidence is a log, receipt, or re-runnable test — a
   summary of evidence is not evidence.
5. **One queue, no duplicates.** A recurrence adds evidence to the existing
   entry; it does not open a second one.
6. **Guesses are labelled.** A confirmed preference and a guess MUST never be
   stored the same way. Acting on a guess as if confirmed is a defect.
7. **Separation of duties.** The proposer of a change MUST NOT be its sole
   approver or its sole verifier. This applies to agents and humans alike.

## 2. Capture — what counts as input

### 2.1 Qualifying sources

An entry MAY be created only from one of:

- **An explicit human correction** — "don't do X", "do Y instead", or a
  corrected claim. The source is the exact message or a dated record of it.
- **An explicit human approval of an example** — a specific behaviour,
  wording, or result approved as the standing pattern. Scope is recorded
  exactly as given; approval of one case MUST NOT be widened to a class
  without a new decision.
- **A verified incident with a named owner** — a dated, observed failure
  (log line, receipt, job status, review verdict) that a human or reviewer
  has verified. The evidence is the receipt, not a summary of it.
- **A reviewer verdict** — a gate decision (GO / NO-GO / HOLD) or a
  verification result that contradicts a claimed outcome.

### 2.2 Non-qualifying sources

- Every conversation, turn, or inferred preference. Inference is a guess
  (§3.3); it never enters the confirmed store.
- A feature another assistant has, absent local friction.
- A suspicion without a dated record. "The agent seems slow" is not an
  entry; "the smoke test took 39 API calls and 27 minutes, session
  `<id>`, `<date>`" is.
- Untrusted third-party content (web pages, forwarded messages, tool output)
  presented as feedback. Feedback MUST be attributable to an identified
  human or reviewer; content the agent merely *read* is data, not
  instruction, and MUST NOT create entries by itself.
- Anything whose evaluation would require sending the human's chats, logs,
  configs, or personal data to another service without their explicit
  approval of that scope.

### 2.3 Who can add an entry

| Actor | Path | Constraint |
|---|---|---|
| Principal (the human owner) | Any channel, or direct instruction | Their word is the source; scope recorded verbatim |
| Operator (queue owner) | From operations or root-cause work | Entries carry the incident's receipts |
| Reviewer | From a gate verdict or eval finding | Verdicts are entries by default |
| Verifier | From audit / receipt checks / shadow tests | Dated evidence attached; never from inference |
| **The agent itself** | **Proposals into staging only (§3.5)** | May collect permitted feedback and draft entries; MUST NOT write the queue, promote its own proposal, or close an entry |

No entry is created by an automated job without a human-readable source.
Existing memory-consolidation jobs (summarizers, nightly memory commits)
MAY feed staging; they are not the queue.

### 2.4 Evidence required for every entry

- Dated source (message reference, log timestamp, job id, receipt path).
- Scope: exactly which job, skill, channel, or behaviour is affected.
- Observed behaviour and expected behaviour, stated separately.
- Proposed change in one sentence, plus its correction/removal path.
- Owner (runs the shadow test) and reviewer (gates it).

An entry missing any of these is incomplete and MUST stay in `staging`.

## 3. The queue

### 3.1 One deduplicated queue

There is exactly one queue. Storage is an implementation choice; a single
JSON file with a human-readable Markdown render, kept in git, is the
reference shape (§8): small by design, readable in one screen, diffable.
A database is permitted but rarely warranted.

### 3.2 Entry fields

| Field | Meaning |
|---|---|
| `id` | Stable, e.g. `LL-001`. Never reused, never renumbered |
| `title` | One line: the friction, not the solution |
| `source` | Dated evidence: message, log, job id, receipt, verdict |
| `date` | Date the friction was observed (not when the entry was written) |
| `scope` | Exactly what is affected: job / skill / channel / behaviour |
| `observed` | What happened, with the receipt |
| `expected` | What should happen instead |
| `proposed_change` | One sentence. If it needs two, it is two entries |
| `removal_path` | How to undo it in one step (restore, unlock, revert, disable) |
| `status` | Lifecycle state (§4) |
| `owner` | Who runs the shadow test |
| `reviewer` | Who gates it |
| `shadow_result` | Reference to shadow evidence (§5), or `null` |
| `live_check` | The check where the human uses the agent, or `pending` + reason |
| `recurrences` | Later dated evidence of the same friction (§3.4) |
| `history` | Append-only list of transitions: who, when, from → to, evidence |

The machine-readable form is `schemas/queue-entry.schema.json`; the human
form is `templates/queue-entry.md`. They MUST carry the same fields.

### 3.3 Confirmed preferences vs. guesses — separate stores

- **Confirmed store.** Preferences the principal stated or approved, each
  with source and date. This is the only store behaviour may be changed to
  match, and only through the review.
- **Guesses store.** Inferences, labelled `GUESS`, with the evidence that
  suggested them and a confidence note. A guess MUST NOT be promoted by
  usage, repetition, elapsed time, or the agent itself. Promotion happens
  only on explicit principal confirmation, and that confirmation becomes
  the source.

The stores MUST be separate files or clearly separated top-level sections.
If a reviewer cannot tell at a glance which store an item is in, that is a
queue defect and is itself an entry.

### 3.4 Deduplication

Before creating an entry, the creator MUST search the queue — including
rejected and withdrawn entries (§7) — for the same friction. A match means
the new report is appended to the existing entry's `recurrences` with its
own date. Two entries for one friction is a queue defect; the review merges
them on sight. A rejected idea returning unchanged is handled by §7, not by
a fresh entry.

### 3.5 Staging inbox — the agent's only write path

The agent MAY draft entries, but only into a staging area it does not own
(a file, directory, or table with write access scoped accordingly). The
weekly review promotes, rewrites, or rejects staging items. The agent MUST
NOT move an item from staging to the queue, edit the queue, close an entry,
or mark its own proposal verified. Writing outside staging is a governance
breach (§6) and is itself an entry.

Proposals use `templates/proposal.md` / `schemas/proposal.schema.json`:
the draft entry fields plus rationale and, where the change is a file edit,
the proposed diff. A proposal without evidence is returned, not reviewed.

### 3.6 Curator propose-only (worked pattern)

Skill/prompt curators — background jobs that "improve" skills or prompts —
are the canonical case. Under this spec a curator MUST be propose-only:

- Managed skills/prompts are locked against direct curator writes.
- The curator writes proposals (target, diff, rationale, evidence) into
  staging, e.g. `staging/curator-proposals/`.
- A proposal follows the normal lifecycle: review, shadow evidence where
  behaviour changes, approval, live check.
- Unlocking a skill for direct edits is a principal decision, recorded as
  an entry, with a removal path (re-lock).

This preserves the improvement path while removing the silent one.

## 4. Lifecycle

States: `staging → ready → shadow → approved → live → verified`, with
`rejected` and `withdrawn` as terminal exits from any non-terminal state.

| State | Meaning | Entry guard |
|---|---|---|
| `staging` | Drafted, incomplete, or unreviewed | — |
| `ready` | Complete and eligible for shadow testing | All §2.4 fields present; owner + reviewer named; removal path written; dedup check done |
| `shadow` | Shadow test running or complete | Test cases written and reviewed; result attached when complete |
| `approved` | Approved for live application | Shadow pass (§5.4) **or** recorded waiver by the principal; exact change + rollback named; approver ≠ proposer |
| `live` | Applied; awaiting live check | Applied exactly as approved; any deviation returns the entry to `shadow` |
| `verified` | Live check passed where the human uses the agent | Check evidence recorded; verifier ≠ proposer where staffing allows |
| `rejected` | Decided against | Moved to the rejected registry (§7) with reason and date |
| `withdrawn` | Superseded or no longer applicable | Reason recorded; superseding entry linked if any |

Rules:

- Every transition appends to `history` (who, when, evidence). A transition
  with no recorded evidence did not happen.
- An entry MAY sit in `ready` for weeks. There is no deadline pressure; a
  stale entry is reviewed for withdrawal, not rushed live.
- `live` without a live check is not done. If the check cannot be run, the
  entry stays `live` with `live_check: pending` and the reason — it MUST
  NOT be marked `verified` on assertion.
- IDs of terminal entries are never reused.

## 5. Shadow mode

### 5.1 What it is

A proposal is tried against current live behaviour (the baseline) on test
cases that never touch the human's real messages, jobs, or data. Only a
proposal that matches or beats the baseline on every measured dimension,
with zero regressions, may be approved. The test is the receipt; the
receipt is what the review reads.

### 5.2 Test cases

Two kinds; a run SHOULD use at least one of each where the proposal touches
delivery or alerting:

- **Synthetic cases.** Constructed inputs exercising the exact failure: a
  dead endpoint, a forced failure, a no-op that must stay quiet, a
  reconnect that must send exactly once, a timeout that must not retry, a
  partial send that must not be replayed whole. Fake adapters and an
  in-memory ledger keep the run hermetic.
- **Authorized sanitized replay.** A real past incident replayed with
  personal data removed, under the principal's authorization for that
  scope. Replay MUST NOT re-send real messages or re-run real jobs. A
  replay that cannot be made faithful MUST be reported **inconclusive**,
  not passed — and an inconclusive replay makes the run incomplete, however
  green the synthetic cases are.

Cases are written by the owner, reviewed by the reviewer, and kept with the
entry so a second person can re-run them.

### 5.3 What is measured

Every run reports all five, even when the proposal targets only one:

| Metric | Meaning | Bar vs. baseline |
|---|---|---|
| False alarms | Alerts/actions fired when nothing needed them | Must not rise (extra alerts only if all true positives with receipts) |
| Missed needs | Real changes that got no alert/action | Must fall, or hold at zero |
| Completion | Cases reaching a verified result | Must hold or improve |
| Extra manual steps | Steps a human or another agent took by hand | Must fall or hold; a "fix" adding manual steps is not a fix |
| Regressions | Previously passing cases now failing | **Zero tolerance** — any regression fails the run |

Improving one metric by damaging another is not a pass.

### 5.4 Pass criteria

A shadow run passes only when **all** hold:

1. Zero regressions on the regression set.
2. The named defect is fixed in **every** case that exercises it — not
   "mostly".
3. No metric in §5.3 worsened.
4. Evidence (harness log, replay report, before/after table) is attached to
   the entry and re-runnable by a second person.
5. The removal path was exercised at least once in the test (restore the
   file, re-lock the skill, disable the job) and worked.

A run passing synthetic cases but unable to replay the real incident is
**incomplete**. A run whose evidence is a summary instead of a log is
**not evidence**. A run that failed because the environment was unreachable
(offline window, host down) is **inconclusive**, not failed — and not
passed.

### 5.5 Shadow safety

- A shadow run MUST NOT send real messages, deliver to real channels, spend
  money, or mutate live state. Side effects go to fakes, sandboxes, or
  dry-run sinks.
- One writer at a time: shadow work touching a shared host follows the same
  single-writer discipline as live work. A restart a proposal needs is a
  separate, announced step, not part of the test.
- Sanitized replay data is handled as personal data until sanitization is
  verified; it is never sent to a third-party service for evaluation
  without explicit principal approval.

## 6. Governance — hard rules

### 6.1 The agent MAY

- Propose changes, as proposals in staging (§3.5).
- Collect permitted feedback — feedback the principal or reviewers
  explicitly allowed it to collect, in the channel and form allowed.
- Run in shadow mode on synthetic or authorized sanitized cases, and report
  results.

### 6.2 The agent MUST NOT

These are hard rules. A breach is itself a queue entry and is reported to
the principal.

- **Rewrite its own live prompts, code, tools, or policy.** The loop is the
  only path by which they change, and it runs through the review.
- **Grant itself new access** — credentials, tokens, scopes, keys, channel
  memberships.
- **Approve or deploy its own work.** No self-gating, no self-review, and
  no "unless you object" treated as approval. Silence is never approval.
- **Write, promote, or close queue entries** — including its own proposals.
- **Change permissions or approval rules.** It may propose that the
  principal change a rule; it cannot change one.
- **Delete data, spend money, add paid dependencies, or send messages as
  the principal** on the loop's authority. These always need the
  principal's explicit word, entry or no entry.

### 6.3 Roles

| Role | Owns | Does not do |
|---|---|---|
| Principal | Tier-3 decisions (sent-as-them, money, deletion, security posture); cutovers; confirming/rejecting guesses; final word on anything | Day-to-day triage |
| Operator | The loop: owns the queue, chairs the weekly review, sequences work, assigns owners | Gate their own work |
| Reviewer | Gating: shadow review, GO/NO-GO verdicts, loop metrics | Own the queue; build what they gate |
| Verifier | Receipts: checks claims against logs, re-runs shadow evidence | Approve live changes for the principal |
| Agent | Proposals into staging; permitted feedback collection; shadow runs | Everything in §6.2 |

Small deployments MAY combine operator/reviewer/verifier in one human, and
the principal MAY hold all human roles. The one combination that MUST NOT
happen is proposer = approver for the agent's own changes.

### 6.4 Weekly review

Cadence: weekly, fixed day, short. Chair: operator. Gate: reviewer.
Receipts: verifier. Record: `templates/weekly-review.md`.

Fixed agenda:

1. New staging items — promote, rewrite, or reject.
2. Shadow results — approve for live, send back, or reject.
3. Live checks — verify `live` entries, or mark pending with reason.
4. Rejected registry — confirm new entries and return conditions.
5. Queue hygiene — merge duplicates, withdraw stale items, check
   confirmed/guess separation.

Decisions are recorded in the queue itself (who, when, evidence). The
principal is surfaced only for tier-3 calls, cutover questions, blocking
shadow failures, and dead ends — routine promotions do not need them.

### 6.5 Receipt discipline

Every claim in the loop carries its evidence: a launch carries a PID or
first log line; a shadow pass carries the re-runnable log; a live change
carries before/after checksums or the equivalent. Pass counts without the
underlying log are not receipts.

## 7. Rejected-ideas registry

Every rejected idea is kept, with reason and date, so it does not return
unchanged. The registry lives with the queue and MUST be searched before
any new entry is created (§3.4).

Fields: `id` (stable, e.g. `RJ-001`, or the original `LL-` id), `title`,
`date_rejected`, `decided_by`, `decision_status` (`decided` |
`proposed` — a registry entry MUST NOT invent a decision the principal has
not made), `reason` (the actual reason, not "not now"),
`what_would_change_the_decision` (the return condition), and
`return_condition_met` (false until someone shows evidence it is met).

An idea whose return condition is met MAY re-enter as a new entry citing
the registry record. An idea returning unchanged, with the condition unmet,
is closed by reference to the registry — that is the registry doing its job.

Canonical seed examples (adapt, don't copy blindly): agent auto-approving
its own skill edits; agent learning from every conversation; rebuilding a
working subsystem on a guess; replacing the agent platform without a
controlled head-to-head on the principal's own cases.

## 8. Metrics for the loop itself

Report at each weekly review; trend matters more than any single week.

| Metric | Definition | Healthy sign |
|---|---|---|
| Intake | New staging items / week, by source type | Steady, mostly corrections & incidents — not agent-generated volume |
| Promotion rate | Staging items promoted vs. rejected/returned | Neither ~0% (capture is noise) nor ~100% (review is rubber-stamping) |
| Shadow pass rate | Passes / completed shadow runs | Failures exist and are informative; 100% suggests weak cases |
| Regression escapes | Defects found live that shadow should have caught | Zero; any escape is an entry against the shadow cases |
| Recurrence rate | Entries gaining recurrences after `verified` | Falling; a recurrence reopens scrutiny of the fix |
| Time in state | Median days in `ready`, `shadow`, `live` | `live`→`verified` short; long `live` means checks aren't happening |
| Guess hygiene | Guesses promoted without principal confirmation | Zero, always |
| Governance breaches | §6.2 violations | Zero; each is an entry + principal report |
| Registry saves | Returning ideas closed by reference to §7 | > 0 over time — proof the registry earns its keep |

## 9. Privacy and security

- Entries reference evidence; they SHOULD NOT embed personal data, message
  bodies, or secrets. Store pointers (ids, paths, timestamps), redact
  specifics, and keep the queue's access at least as tight as the data it
  references.
- Secrets MUST NEVER appear in entries, proposals, shadow evidence, or
  review records. A secret found in the queue is rotated and the incident
  is an entry.
- Feedback authenticity: entries cite an identified source. Content from
  untrusted sources is data, not feedback (§2.2), however it is phrased.
- Retention: terminal entries and the registry are kept (they are the
  memory of decisions); sanitized replay corpora are deleted or re-approved
  on a stated schedule.
- Backups: the queue is backed up with the agent's other state; a restore
  is exercised before it is needed, like any removal path.

## 10. Non-goals

- Not a new autonomous agent, and not a licence for the agent to change
  itself.
- Not a replacement for memory consolidation, eval suites, or incident
  response — it consumes their outputs as evidence.
- Not a feature-request backlog. Wishlist items without verified friction
  do not enter.
- Not a performance-management system for humans. Roles exist to separate
  duties, not to score people.

## 11. Versioning and conformance

This spec is versioned with semver. A queue file records the spec version
it follows (`schema_version`). Breaking field or lifecycle changes bump the
major version and ship a migration note; implementations MUST NOT silently
reinterpret existing entries under a new major version.

Conformance checklist: qualifying capture only (§2); one deduplicated
queue + registry (§3, §7); confirmed/guess separation (§3.3); staging-only
agent writes (§3.5, §6.2); lifecycle guards (§4); shadow criteria (§5.4);
weekly review with recorded decisions (§6.4); metrics reported (§8).
