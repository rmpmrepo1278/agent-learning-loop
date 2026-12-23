"""Minimal, stdlib-only reference CLI for the agent learning loop spec.

Implemented surface (a deliberate subset of reference/IMPLEMENTATION.md):
  init            create a learning/ workspace with an empty queue
  propose         validate a proposal JSON and write it to staging/
                  (the agent's only write path, SPEC 3.5)
  queue add       promote a proposal JSON into the queue as an LL- entry
  list / show     read views over the queue
  shadow list     entries in shadow (or ready for it)
  shadow checklist  the SPEC 5.4 pass criteria as a checklist
  validate        basic required-field / enum / pattern checks mirroring
                  schemas/*.schema.json, plus a few lifecycle invariants

Not implemented yet: approve/apply/verify/reject transitions, dedupe
search beyond exact-title, metrics, backup/restore, role enforcement.
This is a reference skeleton, not a conforming full implementation.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

STATUSES = [
    "staging", "ready", "shadow", "approved",
    "live", "verified", "rejected", "withdrawn",
]
SOURCE_TYPES = [
    "correction", "approved_example", "verified_incident",
    "reviewer_verdict", "guess",
]

# Required fields mirror schemas/*.schema.json (basic checks only:
# presence, non-empty strings, enums, id patterns, ISO dates).
PROPOSAL_REQUIRED = [
    "title", "proposer", "date", "source_type", "source", "scope",
    "observed", "expected", "proposed_change", "removal_path", "dedup_check",
]
ENTRY_REQUIRED = [
    "id", "title", "source", "date", "scope", "observed", "expected",
    "proposed_change", "removal_path", "status", "owner", "reviewer",
]
QUEUE_REQUIRED = [
    "schema_version", "entries", "rejected_ideas",
    "confirmed_preferences", "guesses",
]
REJECTED_REQUIRED = [
    "id", "title", "date_rejected", "decided_by", "decision_status",
    "reason", "what_would_change_the_decision", "return_condition_met",
]

SHADOW_CHECKLIST = [
    "Baseline recorded: current live behaviour measured on the same cases",
    "Synthetic cases exercise the exact named defect",
    "Replay cases (if used) are authorized and sanitized; an unfaithful "
    "replay is inconclusive, never a pass",
    "Named defect fixed in every case that exercises it",
    "Zero regressions against the baseline",
    "No metric worsened (false alarms, missed needs, completion, "
    "extra manual steps)",
    "Removal path exercised at least once",
    "Evidence attached and re-runnable by a second person "
    "(a summary is not evidence)",
    "Outcome recorded as pass / fail / inconclusive with evidence path",
]


class CliError(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return date.today().isoformat()


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CliError(f"not found: {path}")
    except json.JSONDecodeError as exc:
        raise CliError(f"invalid JSON in {path}: {exc}")


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def _queue_path(workspace: Path) -> Path:
    return workspace / "queue.json"


def _load_queue(workspace: Path) -> dict:
    path = _queue_path(workspace)
    if not path.exists():
        raise CliError(
            f"no queue at {path} - run `agent-learning-loop init {workspace}` first")
    queue = _load_json(path)
    if not isinstance(queue, dict):
        raise CliError(f"{path}: queue must be a JSON object")
    return queue


def _save_queue(workspace: Path, queue: dict) -> None:
    queue["updated_at"] = _now()
    _write_json(_queue_path(workspace), queue)
    _render(workspace, queue)


def _render(workspace: Path, queue: dict) -> None:
    lines = [
        "# Learning queue",
        "",
        "_Generated from queue.json by agent-learning-loop. Do not hand-edit._",
        "",
        "| ID | Status | Title | Owner | Reviewer |",
        "|---|---|---|---|---|",
    ]
    for entry in queue.get("entries", []):
        title = str(entry.get("title", "")).replace("|", "\\|")
        lines.append(
            f"| {entry.get('id', '?')} | {entry.get('status', '?')} "
            f"| {title} | {entry.get('owner', '')} "
            f"| {entry.get('reviewer', '')} |")
    if not queue.get("entries"):
        lines.append("| - | - | (empty) | - | - |")
    lines += ["", f"Rejected ideas: {len(queue.get('rejected_ideas', []))}  ",
              f"Confirmed preferences: "
              f"{len(queue.get('confirmed_preferences', []))}  ",
              f"Guesses (labelled, unconfirmed): "
              f"{len(queue.get('guesses', []))}", ""]
    (workspace / "queue.md").write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------- validation

def _check_required(obj, required, where, errors):
    if not isinstance(obj, dict):
        errors.append(f"{where}: must be a JSON object")
        return False
    for field in required:
        # Empty lists are valid (e.g. a fresh queue); empty strings are not.
        if field not in obj or obj[field] is None or obj[field] == "":
            errors.append(f"{where}: missing or empty required field '{field}'")
    return True


def _check_date(value, where, errors):
    if isinstance(value, str):
        try:
            date.fromisoformat(value)
        except ValueError:
            errors.append(f"{where}: '{value}' is not an ISO date (YYYY-MM-DD)")


def validate_proposal(proposal, where="proposal") -> list[str]:
    errors: list[str] = []
    if not _check_required(proposal, PROPOSAL_REQUIRED, where, errors):
        return errors
    if proposal.get("source_type") not in SOURCE_TYPES:
        errors.append(
            f"{where}: source_type must be one of {SOURCE_TYPES}, "
            f"got {proposal.get('source_type')!r}")
    _check_date(proposal.get("date"), f"{where}.date", errors)
    dedup = proposal.get("dedup_check")
    if isinstance(dedup, dict):
        _check_required(dedup, ["searched_on", "result"],
                        f"{where}.dedup_check", errors)
        if dedup.get("result") not in (
                "no_match", "matches_entry", "matches_rejected"):
            errors.append(
                f"{where}.dedup_check: result must be no_match, "
                f"matches_entry or matches_rejected")
    elif dedup is not None:
        errors.append(f"{where}.dedup_check: must be an object")
    return errors


def validate_entry(entry, where="entry") -> list[str]:
    errors: list[str] = []
    if not _check_required(entry, ENTRY_REQUIRED, where, errors):
        return errors
    if not re.fullmatch(r"LL-[0-9]{3,}", str(entry.get("id", ""))):
        errors.append(f"{where}: id must match LL-<number>, "
                      f"got {entry.get('id')!r}")
    if entry.get("status") not in STATUSES:
        errors.append(f"{where}: status must be one of {STATUSES}, "
                      f"got {entry.get('status')!r}")
    _check_date(entry.get("date"), f"{where}.date", errors)
    if entry.get("status") == "verified" and not entry.get("live_check"):
        errors.append(f"{where}: verified entry needs live_check evidence "
                      f"(SPEC 4)")
    shadow = entry.get("shadow_result")
    if isinstance(shadow, dict):
        _check_required(shadow, ["outcome", "evidence"],
                        f"{where}.shadow_result", errors)
        if shadow.get("outcome") not in (
                "pass", "fail", "inconclusive", "pending"):
            errors.append(f"{where}.shadow_result: bad outcome "
                          f"{shadow.get('outcome')!r}")
        if shadow.get("outcome") == "pass":
            metrics = shadow.get("metrics") or {}
            if metrics.get("regressions", 0):
                errors.append(f"{where}: shadow pass with regressions > 0 "
                              f"is not a pass (SPEC 5.4)")
            if not shadow.get("removal_path_exercised"):
                errors.append(f"{where}: shadow pass requires the removal "
                              f"path exercised (SPEC 5.4)")
    return errors


def validate_queue(queue, where="queue") -> list[str]:
    errors: list[str] = []
    if not _check_required(queue, QUEUE_REQUIRED, where, errors):
        return errors
    seen_ids = set()
    for i, entry in enumerate(queue.get("entries") or []):
        errors += validate_entry(entry, f"{where}.entries[{i}]")
        entry_id = entry.get("id") if isinstance(entry, dict) else None
        if entry_id in seen_ids:
            errors.append(f"{where}: duplicate entry id {entry_id}")
        seen_ids.add(entry_id)
    for i, rejected in enumerate(queue.get("rejected_ideas") or []):
        w = f"{where}.rejected_ideas[{i}]"
        if _check_required(rejected, REJECTED_REQUIRED, w, errors):
            if not re.fullmatch(r"(RJ|LL)-[0-9]{3,}",
                                str(rejected.get("id", ""))):
                errors.append(f"{w}: id must match RJ-/LL-<number>")
            if rejected.get("decision_status") not in ("decided", "proposed"):
                errors.append(f"{w}: decision_status must be decided|proposed")
    for i, pref in enumerate(queue.get("confirmed_preferences") or []):
        _check_required(pref, ["preference", "source", "date"],
                        f"{where}.confirmed_preferences[{i}]", errors)
    for i, guess in enumerate(queue.get("guesses") or []):
        w = f"{where}.guesses[{i}]"
        if _check_required(guess, ["label", "guess", "evidence", "date"],
                           w, errors) and guess.get("label") != "GUESS":
            errors.append(f"{w}: label must be 'GUESS' (SPEC 3.3)")
    return errors


def _detect_and_validate(data, where) -> list[str]:
    """Validate a JSON document by shape: queue, entry, or proposal."""
    if isinstance(data, dict) and "entries" in data:
        return validate_queue(data, where)
    if isinstance(data, dict) and "id" in data and "status" in data:
        return validate_entry(data, where)
    return validate_proposal(data, where)


# ------------------------------------------------------------------- commands

def cmd_init(args) -> int:
    workspace = Path(args.path)
    queue_file = _queue_path(workspace)
    if queue_file.exists() and not args.force:
        raise CliError(f"{queue_file} already exists (use --force to reset)")
    for sub in ("staging/proposals", "evidence", "reviews", "backups"):
        (workspace / sub).mkdir(parents=True, exist_ok=True)
    queue = {
        "schema_version": "0.1.0",
        "created_at": _now(),
        "updated_at": _now(),
        "governance": {
            "principal": args.principal,
            "operator": args.operator,
            "reviewer": args.reviewer,
            "agent_write_scope": "staging/ only",
        },
        "lifecycle": STATUSES,
        "entries": [],
        "rejected_ideas": [],
        "confirmed_preferences": [],
        "guesses": [],
    }
    _save_queue(workspace, queue)
    print(f"initialized {workspace}/ (queue.json, queue.md, staging/, "
          f"evidence/, reviews/, backups/)")
    return 0


def _slug(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return (slug[:60] or "proposal")


def cmd_propose(args) -> int:
    workspace = Path(args.workspace)
    proposal = _load_json(Path(args.from_file))
    errors = validate_proposal(proposal, args.from_file)
    if errors:
        raise CliError("invalid proposal:\n  " + "\n  ".join(errors))
    if proposal["source_type"] == "guess":
        queue = _load_queue(workspace)
        queue.setdefault("guesses", []).append({
            "label": "GUESS",
            "guess": proposal["title"],
            "evidence": proposal["source"],
            "date": proposal["date"],
            "confidence": "low",
        })
        _save_queue(workspace, queue)
        print("guess recorded in the guesses store (labelled GUESS, "
              "not a queue entry; SPEC 3.3)")
        return 0
    dest = (workspace / "staging" / "proposals"
            / f"{_today()}-{_slug(proposal['title'])}.json")
    _write_json(dest, proposal)
    print(f"proposal staged at {dest} (agent write path; "
          f"promote with `queue add`)")
    return 0


def cmd_queue_add(args) -> int:
    workspace = Path(args.workspace)
    queue = _load_queue(workspace)
    proposal = _load_json(Path(args.from_file))
    errors = validate_proposal(proposal, args.from_file)
    if errors:
        raise CliError("invalid proposal:\n  " + "\n  ".join(errors))
    if proposal["source_type"] == "guess":
        raise CliError("guesses never enter the queue directly (SPEC 3.3); "
                       "use `propose` to record it in the guesses store")
    dedup = proposal.get("dedup_check") or {}
    if dedup.get("result") != "no_match" and not args.allow_match:
        raise CliError(
            f"dedup_check result is {dedup.get('result')!r} "
            f"(matched {dedup.get('matched_id')}); append a recurrence or "
            f"check the rejected registry instead, or pass --allow-match")
    title_key = proposal["title"].strip().lower()
    for entry in queue.get("entries", []):
        if str(entry.get("title", "")).strip().lower() == title_key:
            raise CliError(
                f"duplicate title already in queue as {entry.get('id')}; "
                f"append a recurrence instead of a second entry (SPEC 3.4)")
    numbers = [int(e["id"].split("-")[1]) for e in queue.get("entries", [])
               if re.fullmatch(r"LL-[0-9]+", str(e.get("id", "")))]
    entry_id = f"LL-{max(numbers, default=0) + 1:03d}"
    entry = {
        "id": entry_id,
        "title": proposal["title"],
        "source": proposal["source"],
        "date": proposal["date"],
        "scope": proposal["scope"],
        "observed": proposal["observed"],
        "expected": proposal["expected"],
        "proposed_change": proposal["proposed_change"],
        "removal_path": proposal["removal_path"],
        "status": args.status,
        "owner": args.owner,
        "reviewer": args.reviewer,
        "shadow_result": None,
        "live_check": None,
        "recurrences": [],
        "history": [{
            "date": _now(),
            "actor": args.owner,
            "from": None,
            "to": args.status,
            "evidence": f"promoted from proposal by "
                        f"{proposal['proposer']} ({args.from_file})",
        }],
    }
    entry_errors = validate_entry(entry, entry_id)
    if entry_errors:
        raise CliError("entry would be invalid:\n  "
                       + "\n  ".join(entry_errors))
    queue.setdefault("entries", []).append(entry)
    _save_queue(workspace, queue)
    if args.json:
        print(json.dumps(entry, indent=2, sort_keys=True))
    else:
        print(f"added {entry_id} [{entry['status']}] {entry['title']}")
    return 0


def _entries(args):
    queue = _load_queue(Path(args.workspace))
    entries = queue.get("entries", [])
    status = getattr(args, "status", None)
    if status:
        entries = [e for e in entries if e.get("status") == status]
    return entries


def cmd_list(args) -> int:
    entries = _entries(args)
    if args.json:
        print(json.dumps(entries, indent=2, sort_keys=True))
        return 0
    if not entries:
        print("(no entries)")
        return 0
    for entry in entries:
        print(f"{entry.get('id', '?'):<8} {entry.get('status', '?'):<10} "
              f"{entry.get('title', '')}")
    return 0


def cmd_show(args) -> int:
    for entry in _entries(args):
        if entry.get("id") == args.entry_id:
            print(json.dumps(entry, indent=2, sort_keys=True))
            return 0
    raise CliError(f"no entry {args.entry_id} in the queue")


def cmd_shadow_list(args) -> int:
    queue = _load_queue(Path(args.workspace))
    entries = [e for e in queue.get("entries", [])
               if e.get("status") in ("ready", "shadow")]
    if args.json:
        print(json.dumps(entries, indent=2, sort_keys=True))
        return 0
    if not entries:
        print("(nothing ready for or in shadow)")
        return 0
    for entry in entries:
        outcome = (entry.get("shadow_result") or {}).get("outcome", "-")
        print(f"{entry.get('id', '?'):<8} {entry.get('status', '?'):<8} "
              f"shadow:{outcome:<13} {entry.get('title', '')}")
    return 0


def cmd_shadow_checklist(args) -> int:
    header = "Shadow checklist (SPEC 5.4 - all must hold for a pass)"
    if args.entry_id:
        queue = _load_queue(Path(args.workspace))
        match = [e for e in queue.get("entries", [])
                 if e.get("id") == args.entry_id]
        if not match:
            raise CliError(f"no entry {args.entry_id} in the queue")
        entry = match[0]
        header += f"\n{entry['id']} [{entry['status']}] {entry['title']}"
        header += f"\nRemoval path: {entry['removal_path']}"
    print(header)
    for item in SHADOW_CHECKLIST:
        print(f"  [ ] {item}")
    return 0


def cmd_validate(args) -> int:
    targets = [Path(p) for p in args.files]
    if not targets:
        targets = [_queue_path(Path(args.workspace))]
    all_errors: list[str] = []
    for target in targets:
        data = _load_json(target)
        errors = _detect_and_validate(data, str(target))
        if errors:
            all_errors += errors
        else:
            print(f"ok: {target}")
    if all_errors:
        for error in all_errors:
            print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


# ----------------------------------------------------------------------- main

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-learning-loop",
        description="Minimal reference CLI for the agent learning loop spec "
                    "(propose-only, shadow-tested).")
    sub = parser.add_subparsers(dest="command", required=True)

    def workspace_arg(p):
        p.add_argument("--workspace", default="learning",
                       help="workspace directory (default: learning)")

    p = sub.add_parser("init", help="create a learning workspace")
    p.add_argument("path", nargs="?", default="learning")
    p.add_argument("--principal", default="principal")
    p.add_argument("--operator", default="operator")
    p.add_argument("--reviewer", default="reviewer")
    p.add_argument("--force", action="store_true",
                   help="reset an existing queue")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("propose",
                       help="stage a proposal JSON (agent write path)")
    workspace_arg(p)
    p.add_argument("--from", dest="from_file", required=True)
    p.set_defaults(func=cmd_propose)

    p = sub.add_parser("queue", help="queue operations")
    queue_sub = p.add_subparsers(dest="queue_command", required=True)
    p_add = queue_sub.add_parser(
        "add", help="promote a proposal JSON into the queue")
    workspace_arg(p_add)
    p_add.add_argument("--from", dest="from_file", required=True)
    p_add.add_argument("--owner", required=True)
    p_add.add_argument("--reviewer", required=True)
    p_add.add_argument("--status", default="ready",
                       choices=["staging", "ready"])
    p_add.add_argument("--allow-match", action="store_true",
                       help="proceed despite a dedup match")
    p_add.add_argument("--json", action="store_true")
    p_add.set_defaults(func=cmd_queue_add)

    p = sub.add_parser("list", help="list queue entries")
    workspace_arg(p)
    p.add_argument("--status", choices=STATUSES)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one entry as JSON")
    workspace_arg(p)
    p.add_argument("entry_id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("shadow", help="shadow-mode helpers")
    shadow_sub = p.add_subparsers(dest="shadow_command", required=True)
    p_list = shadow_sub.add_parser(
        "list", help="entries ready for or in shadow")
    workspace_arg(p_list)
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_shadow_list)
    p_check = shadow_sub.add_parser(
        "checklist", help="print the SPEC 5.4 shadow pass checklist")
    workspace_arg(p_check)
    p_check.add_argument("entry_id", nargs="?")
    p_check.set_defaults(func=cmd_shadow_checklist)

    p = sub.add_parser(
        "validate",
        help="basic schema checks on queue/proposal/entry JSON files "
             "(default: the workspace queue)")
    workspace_arg(p)
    p.add_argument("files", nargs="*")
    p.set_defaults(func=cmd_validate)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
