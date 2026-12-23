# Worked example: a fake agent learns one correction

End to end with the reference CLI and invented data only. The fake agent
was corrected once ("use the short greeting") and repeated the old
greeting the next day. Watch what it may and may not do: it can *propose*;
only the operator promotes; nothing goes live without a shadow pass and a
human decision (those later transitions are not in the CLI yet - see
"Honest status" in the README).

All commands run from a clone of this repo. No dependencies beyond
Python 3.10+.

## 1. Install (or just use PYTHONPATH)

```sh
pip install .            # provides `agent-learning-loop` and `lloop`
# or, without installing:
export PYTHONPATH=src    # then use: python3 -m agent_learning_loop ...
```

Below, `lloop` stands for either form.

## 2. Init a workspace (operator, once)

```sh
lloop init learning --principal example-principal \
    --operator example-operator --reviewer example-reviewer
```

Creates `learning/` with `queue.json` (the store), a generated
`queue.md`, and `staging/proposals/`, `evidence/`, `reviews/`,
`backups/`. The governance block records who is who and that the agent's
write scope is `staging/` only.

## 3. The fake agent proposes (its only write path)

The proposal is [`examples/fake-agent-proposal.json`](../examples/fake-agent-proposal.json):
title, proposer, date, source (the dated correction), scope, observed vs.
expected, the one-sentence change, the removal path written *before*
approval, and a dedup check against the queue + rejected registry.

```sh
lloop validate examples/fake-agent-proposal.json
# ok: examples/fake-agent-proposal.json

lloop propose --workspace learning --from examples/fake-agent-proposal.json
# proposal staged at learning/staging/proposals/<date>-fake-agent-repeats-a-corrected-greeting.json
```

Note what did *not* happen: the queue is still empty. Staging is a
mailbox, not a decision. (If the proposal's `source_type` were `guess`,
`propose` would record it in the labelled guesses store instead - a guess
never enters the queue, SPEC 3.3.)

## 4. The operator promotes it into the queue

At the weekly review the operator reads the staged proposal, agrees the
fields are complete, and promotes it with a named owner (runs the shadow
test) and reviewer (gates it):

```sh
lloop queue add --workspace learning \
    --from examples/fake-agent-proposal.json \
    --owner example-operator --reviewer example-reviewer
# added LL-001 [ready] Fake agent repeats a corrected greeting

lloop list --workspace learning
# LL-001   ready      Fake agent repeats a corrected greeting
```

The CLI refuses, with a reason, if: a required field is missing, the
source is a guess, the dedup check matched an existing entry or a
rejected idea, or an entry with the same title already exists (that
would be a recurrence, not a second entry - SPEC 3.4).

## 5. Shadow checklist before anything goes live

```sh
lloop shadow list --workspace learning
# LL-001   ready    shadow:-             Fake agent repeats a corrected greeting

lloop shadow checklist --workspace learning LL-001
# Shadow checklist (SPEC 5.4 - all must hold for a pass)
# LL-001 [ready] Fake agent repeats a corrected greeting
# Removal path: Revert templates/greeting.md to the previous version
#   [ ] Baseline recorded: current live behaviour measured on the same cases
#   [ ] Synthetic cases exercise the exact named defect
#   ... (zero regressions, no metric worsened, removal path exercised,
#        evidence attached and re-runnable, outcome recorded)
```

For this entry the shadow run is small: synthetic briefings rendered
with the new template, assert the short greeting appears and nothing
else changes, then exercise the revert once and keep the log under
`learning/evidence/ll-001/`. A replay that cannot be made faithful is
*inconclusive*, never a pass.

## 6. Validate the whole store any time

```sh
lloop validate --workspace learning
# ok: learning/queue.json
```

`validate` checks required fields, enums, id patterns and ISO dates
against the shapes in `schemas/`, plus invariants such as: no
`verified` entry without live-check evidence, no shadow `pass` with
regressions or an unexercised removal path, unique ids, and guesses
labelled `GUESS`. It exits non-zero on any violation, so it fits CI or
a cron job. It is a basic checker, not a full JSON-Schema validator.

## Where this example stops

Approval, applying the change, the live check, and verification are
human/reviewer steps in the spec (SPEC 4-6). The reference CLI does not
implement those transitions yet, so in a real deployment they happen by
editing `queue.json` under review (git history is the audit trail) or
with your own tooling. The queue file format is the contract; the CLI
is a skeleton you can replace.
