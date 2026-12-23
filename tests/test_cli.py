"""Stdlib unittest suite for the reference CLI. Run:

    PYTHONPATH=src python3 -m unittest discover -s tests -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_learning_loop import cli  # noqa: E402


def proposal(**overrides):
    base = {
        "title": "Fake agent repeats a corrected greeting",
        "proposer": "fake-agent",
        "date": "2026-01-04",
        "source_type": "correction",
        "source": "Principal correction 2026-01-04 (message ref example-1)",
        "scope": "greeting behaviour in briefings",
        "observed": "Agent used the old greeting after being corrected",
        "expected": "Agent uses the corrected greeting",
        "proposed_change": "Update the greeting template to the corrected form",
        "removal_path": "Revert the template file to the previous version",
        "dedup_check": {"searched_on": "2026-01-04", "result": "no_match",
                        "matched_id": None, "return_condition_met": None},
    }
    base.update(overrides)
    return base


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ws = self.root / "learning"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        return cli.main(list(argv))

    def init(self):
        self.assertEqual(self.run_cli(
            "init", str(self.ws), "--principal", "example-principal",
            "--operator", "example-operator",
            "--reviewer", "example-reviewer"), 0)

    def write_proposal(self, data=None, name="proposal.json"):
        path = self.root / name
        path.write_text(json.dumps(data or proposal()), encoding="utf-8")
        return path

    def queue(self):
        return json.loads((self.ws / "queue.json").read_text())


class TestInit(CliTestCase):
    def test_init_creates_workspace(self):
        self.init()
        for sub in ("staging/proposals", "evidence", "reviews", "backups"):
            self.assertTrue((self.ws / sub).is_dir(), sub)
        queue = self.queue()
        self.assertEqual(queue["entries"], [])
        self.assertEqual(queue["governance"]["principal"],
                         "example-principal")
        self.assertTrue((self.ws / "queue.md").exists())

    def test_init_refuses_overwrite_without_force(self):
        self.init()
        self.assertEqual(self.run_cli("init", str(self.ws)), 1)
        self.assertEqual(self.run_cli("init", str(self.ws), "--force"), 0)


class TestProposeAndQueueAdd(CliTestCase):
    def test_propose_stages_without_touching_queue(self):
        self.init()
        path = self.write_proposal()
        self.assertEqual(self.run_cli(
            "propose", "--workspace", str(self.ws), "--from", str(path)), 0)
        staged = list((self.ws / "staging" / "proposals").glob("*.json"))
        self.assertEqual(len(staged), 1)
        self.assertEqual(self.queue()["entries"], [])

    def test_queue_add_promotes_with_id_and_history(self):
        self.init()
        path = self.write_proposal()
        self.assertEqual(self.run_cli(
            "queue", "add", "--workspace", str(self.ws),
            "--from", str(path), "--owner", "example-operator",
            "--reviewer", "example-reviewer"), 0)
        entries = self.queue()["entries"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["id"], "LL-001")
        self.assertEqual(entries[0]["status"], "ready")
        self.assertEqual(entries[0]["history"][0]["to"], "ready")
        self.assertIn("LL-001", (self.ws / "queue.md").read_text())

    def test_queue_add_ids_increment(self):
        self.init()
        for i in (1, 2):
            path = self.write_proposal(
                proposal(title=f"Friction number {i}"), f"p{i}.json")
            self.assertEqual(self.run_cli(
                "queue", "add", "--workspace", str(self.ws),
                "--from", str(path), "--owner", "op",
                "--reviewer", "rev"), 0)
        ids = [e["id"] for e in self.queue()["entries"]]
        self.assertEqual(ids, ["LL-001", "LL-002"])

    def test_queue_add_rejects_duplicate_title(self):
        self.init()
        path = self.write_proposal()
        args = ("queue", "add", "--workspace", str(self.ws),
                "--from", str(path), "--owner", "op", "--reviewer", "rev")
        self.assertEqual(self.run_cli(*args), 0)
        self.assertEqual(self.run_cli(*args), 1)

    def test_queue_add_rejects_dedup_match(self):
        self.init()
        path = self.write_proposal(proposal(dedup_check={
            "searched_on": "2026-01-04", "result": "matches_rejected",
            "matched_id": "RJ-001", "return_condition_met": False}))
        self.assertEqual(self.run_cli(
            "queue", "add", "--workspace", str(self.ws),
            "--from", str(path), "--owner", "op", "--reviewer", "rev"), 1)

    def test_guess_never_enters_queue_but_is_recorded(self):
        self.init()
        path = self.write_proposal(proposal(source_type="guess"))
        self.assertEqual(self.run_cli(
            "queue", "add", "--workspace", str(self.ws),
            "--from", str(path), "--owner", "op", "--reviewer", "rev"), 1)
        self.assertEqual(self.run_cli(
            "propose", "--workspace", str(self.ws), "--from", str(path)), 0)
        guesses = self.queue()["guesses"]
        self.assertEqual(len(guesses), 1)
        self.assertEqual(guesses[0]["label"], "GUESS")
        self.assertEqual(self.queue()["entries"], [])


class TestValidate(CliTestCase):
    def test_validate_fresh_queue_ok(self):
        self.init()
        self.assertEqual(self.run_cli(
            "validate", "--workspace", str(self.ws)), 0)

    def test_validate_proposal_missing_field(self):
        bad = proposal()
        del bad["removal_path"]
        errors = cli.validate_proposal(bad)
        self.assertTrue(any("removal_path" in e for e in errors))

    def test_validate_proposal_bad_source_type_and_date(self):
        errors = cli.validate_proposal(
            proposal(source_type="vibes", date="Jan 4"))
        self.assertTrue(any("source_type" in e for e in errors))
        self.assertTrue(any("ISO date" in e for e in errors))

    def test_validate_entry_verified_without_live_check(self):
        entry = {
            "id": "LL-001", "title": "t", "source": "s",
            "date": "2026-01-04", "scope": "x", "observed": "o",
            "expected": "e", "proposed_change": "c",
            "removal_path": "r", "status": "verified",
            "owner": "op", "reviewer": "rev", "live_check": None,
        }
        errors = cli.validate_entry(entry)
        self.assertTrue(any("live_check" in e for e in errors))

    def test_validate_shadow_pass_with_regressions(self):
        entry = {
            "id": "LL-001", "title": "t", "source": "s",
            "date": "2026-01-04", "scope": "x", "observed": "o",
            "expected": "e", "proposed_change": "c",
            "removal_path": "r", "status": "shadow",
            "owner": "op", "reviewer": "rev",
            "shadow_result": {
                "outcome": "pass", "evidence": "evidence/ll-001/log",
                "metrics": {"regressions": 2},
                "removal_path_exercised": False},
        }
        errors = cli.validate_entry(entry)
        self.assertTrue(any("regressions" in e for e in errors))
        self.assertTrue(any("removal" in e for e in errors))

    def test_validate_queue_duplicate_ids_and_unlabelled_guess(self):
        queue = {
            "schema_version": "0.1.0",
            "entries": [], "rejected_ideas": [],
            "confirmed_preferences": [],
            "guesses": [{"label": "maybe", "guess": "g",
                         "evidence": "e", "date": "2026-01-04"}],
        }
        entry = {
            "id": "LL-001", "title": "t", "source": "s",
            "date": "2026-01-04", "scope": "x", "observed": "o",
            "expected": "e", "proposed_change": "c",
            "removal_path": "r", "status": "ready",
            "owner": "op", "reviewer": "rev",
        }
        queue["entries"] = [entry, dict(entry)]
        errors = cli.validate_queue(queue)
        self.assertTrue(any("duplicate" in e for e in errors))
        self.assertTrue(any("GUESS" in e for e in errors))

    def test_validate_synthetic_example_queue(self):
        example = (Path(__file__).resolve().parents[1]
                   / "examples" / "synthetic-entries.json")
        self.assertEqual(self.run_cli("validate", str(example)), 0)

    def test_validate_file_command_fails_on_bad_proposal(self):
        path = self.write_proposal({"title": "only a title"})
        self.assertEqual(self.run_cli("validate", str(path)), 1)


class TestListAndShadow(CliTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        path = self.write_proposal()
        self.assertEqual(self.run_cli(
            "queue", "add", "--workspace", str(self.ws),
            "--from", str(path), "--owner", "op", "--reviewer", "rev"), 0)

    def test_list_and_status_filter(self):
        self.assertEqual(self.run_cli(
            "list", "--workspace", str(self.ws)), 0)
        self.assertEqual(self.run_cli(
            "list", "--workspace", str(self.ws), "--status", "ready",
            "--json"), 0)
        self.assertEqual(self.run_cli(
            "show", "--workspace", str(self.ws), "LL-001"), 0)
        self.assertEqual(self.run_cli(
            "show", "--workspace", str(self.ws), "LL-999"), 1)

    def test_shadow_list_and_checklist(self):
        self.assertEqual(self.run_cli(
            "shadow", "list", "--workspace", str(self.ws)), 0)
        self.assertEqual(self.run_cli(
            "shadow", "checklist", "--workspace", str(self.ws),
            "LL-001"), 0)
        self.assertEqual(self.run_cli("shadow", "checklist"), 0)
        self.assertEqual(self.run_cli(
            "shadow", "checklist", "--workspace", str(self.ws),
            "LL-999"), 1)
        self.assertGreaterEqual(len(cli.SHADOW_CHECKLIST), 5)


if __name__ == "__main__":
    unittest.main()
