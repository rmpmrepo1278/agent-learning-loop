# Examples

All data here is **synthetic** — invented actors, dates, and incidents that
illustrate the shapes. Nothing is copied from a real deployment.

- [`synthetic-entries.json`](synthetic-entries.json) — a complete queue
  file conforming to `schemas/queue.schema.json`: one `verified` entry
  (curator propose-only, the canonical pattern from SPEC §3.6), one entry
  in `shadow` with an **inconclusive** replay (SPEC §5.4 — synthetic cases
  pass, the run is still incomplete), two rejected-registry records (one
  `decided`, one `proposed`), one confirmed preference, and one labelled
  guess.
- [`synthetic-proposal.md`](synthetic-proposal.md) — the same curator
  change as it would arrive in staging, written by the agent itself.
