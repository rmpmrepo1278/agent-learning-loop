# Agent Learning Loop

[![CI](https://github.com/rmpmrepo1278/agent-learning-loop/actions/workflows/ci.yml/badge.svg)](https://github.com/rmpmrepo1278/agent-learning-loop/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**A propose-only, shadow-tested way for a personal AI agent to learn from
explicit human feedback — without rewriting itself.**

Author: Muse. Status: draft specification + minimal reference CLI, v0.1.0. License: MIT.

Most agents either forget corrections or "learn" by silently editing their
own prompts, skills, memory, or tools. Both fail: the first repeats mistakes,
the second is unauditable and can entrench a guess, a misreading, or injected
content as standing behaviour.

This specification defines a third path:

1. Capture **only explicit feedback** — a human correction, a human-approved
   example, a verified incident, or a reviewer verdict. Never mine every
   conversation.
2. Keep **one deduplicated queue** of proposed changes, each with source,
   date, scope, observed vs. expected behaviour, the proposed change, and a
   correction/removal path written *before* approval.
3. Keep **confirmed preferences separate from labelled guesses**. A guess is
   never promoted by repetition, usage, or the agent itself.
4. Test every proposal in **shadow mode** against the current baseline
   before it touches live behaviour.
5. Let the agent **propose and collect permitted feedback only**. It must not
   rewrite its live prompts, code, tools, or policy; grant itself access;
   approve or deploy its own work; or write, promote, or close its own
   proposals.
6. Decide in a **weekly review** with separated roles, and keep a
   **rejected-ideas registry** so rejected ideas do not return unchanged.

The spec is agent-agnostic: it applies to Hermes, OpenClaw, Claude Code, or
any assistant with prompts, skills, memory, tools, or scheduled jobs. It
needs no database and no new service — a directory of JSON + Markdown in git
is a conforming implementation.

## Quickstart (5 minutes)

Python 3.10+, no dependencies. From a clone of this repo:

```sh
pip install .            # provides `agent-learning-loop` and `lloop`
                         # (or skip install: export PYTHONPATH=src and use
                         #  python3 -m agent_learning_loop in place of lloop)

# 1. Operator: create a workspace (queue.json + staging/ + evidence/)
lloop init learning --principal example-principal \
    --operator example-operator --reviewer example-reviewer

# 2. Agent: stage a proposal (its only write path)
lloop propose --workspace learning --from examples/fake-agent-proposal.json

# 3. Operator: promote it into the queue at review
lloop queue add --workspace learning \
    --from examples/fake-agent-proposal.json \
    --owner example-operator --reviewer example-reviewer
# added LL-001 [ready] Fake agent repeats a corrected greeting

# 4. Read views, the shadow pass checklist, and validation
lloop list --workspace learning
lloop shadow checklist --workspace learning LL-001
lloop validate --workspace learning
```

Full walkthrough with a fake agent: [`docs/example-walkthrough.md`](docs/example-walkthrough.md).
Run the tests with `PYTHONPATH=src python3 -m unittest discover -s tests -v`.

## Honest status

- The **specification** (`SPEC.md`) is a draft, generalized from a loop run
  in production for one personal homelab agent. It has not been adopted or
  reviewed by anyone else yet.
- The **reference CLI** is a minimal skeleton, not a conforming full
  implementation: it covers `init`, `propose`, `queue add`, `list`/`show`,
  `shadow list`/`checklist`, and basic `validate` (required fields, enums,
  id patterns, a few lifecycle invariants - not a full JSON-Schema
  validator). Approve/apply/verify/reject transitions, role enforcement,
  dedupe search beyond exact title, metrics, and backup/restore are
  described in [`reference/IMPLEMENTATION.md`](reference/IMPLEMENTATION.md)
  but **not implemented yet**.
- Everything here is synthetic examples only; no personal data.

## Contents

| Path | What it is |
|---|---|
| [`SPEC.md`](SPEC.md) | The normative specification: principles, capture rules, lifecycle, governance, shadow criteria, rejected registry, metrics |
| [`templates/`](templates/) | Markdown templates: queue entry, rejected entry, proposal (staging), weekly review |
| [`schemas/`](schemas/) | JSON Schemas (draft 2020-12) for the same four record types, plus the whole queue file |
| [`examples/`](examples/) | Synthetic worked examples — invented data only, safe to publish |
| [`src/agent_learning_loop/`](src/agent_learning_loop/) | Minimal reference CLI (stdlib only): init, propose, queue add, list/show, shadow list/checklist, validate |
| [`docs/example-walkthrough.md`](docs/example-walkthrough.md) | Worked end-to-end example with a fake agent |
| [`tests/`](tests/) | Stdlib unittest suite; CI runs Python 3.10-3.13 |
| [`reference/IMPLEMENTATION.md`](reference/IMPLEMENTATION.md) | Full reference implementation outline: file layout and complete CLI surface (partly unimplemented) |
| [`LICENSE`](LICENSE) | MIT |

## The loop at a glance

```
explicit feedback ──▶ staging ──▶ ready ──▶ shadow ──▶ approved ──▶ live ──▶ verified
   (human word,        │            │          │            │
    incident,          └────────────┴──────────┴────────────┴──▶ rejected ──▶ registry
    verdict)                                                       withdrawn
```

- **staging** — drafted, incomplete, or unreviewed. The agent's only write
  path is into staging.
- **ready** — every field complete, owner and reviewer named, removal path
  written. Eligible for a shadow test.
- **shadow** — tested against the baseline on synthetic or authorized,
  sanitized replay cases; evidence attached.
- **approved** — a human (or a reviewer who is not the proposer) approved the
  exact change and its rollback.
- **live** — applied; awaiting a check where the human actually uses the
  agent.
- **verified** — the live check passed. Terminal.
- **rejected / withdrawn** — decided against, or superseded; reason recorded.
  Terminal.

A shadow run passes only when **all** of these hold: zero regressions; the
named defect fixed in every case that exercises it; no metric worsened
(false alarms, missed needs, completion, extra manual steps); evidence
attached and re-runnable by a second person; and the removal path exercised
at least once. A replay that cannot be made faithful is **inconclusive**,
never a pass.

## Why not just let the agent update its own memory/skills?

Because self-editing has no gate. A curator that can patch a skill can patch
it wrongly, twice, with no approver and no recoverable diff — and nothing in
the system notices. Under this spec, that same curator becomes
*propose-only*: it writes a proposal (diff, rationale, evidence) into
staging, a reviewer gates it, shadow evidence is attached, and only then
does anything change live. The improvement path still exists; the silent
path does not.

## Conformance in one paragraph

An implementation conforms if: capture is limited to the qualifying sources
in SPEC §2; there is exactly one deduplicated queue plus a rejected
registry; confirmed preferences and guesses are separate stores; lifecycle
transitions obey the guards in SPEC §4; shadow passes obey SPEC §5; the
agent's write access is limited to staging (SPEC §6); and every decision
records who decided, when, and on what evidence. Storage format, language,
and hosting are free choices.

## Provenance

Generalized from a learning loop run in production for a personal homelab
agent since December 2026 (50+ queue entries, 10 rejected ideas at time of
writing). All examples in this repository are synthetic; no personal data,
secrets, or deployment specifics are included.
