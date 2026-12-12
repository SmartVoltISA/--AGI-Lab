import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runner import run_provider, validate_provider_candidates


class ProviderContractTests(unittest.TestCase):
    def setUp(self):
        self.request = {
            "problem_id": "NAVIER_STOKES",
            "problem_statement": "test problem",
            "run_id": "test-run",
            "budget": {"max_candidates": 2, "seed": 7},
        }
        self.valid = {
            "candidates": [{
                "id": "C-1",
                "claim": "A candidate claim",
                "argument": "A bounded argument requiring independent review",
                "dependencies": ["lemma-a"],
                "status": "CANDIDATE",
            }]
        }

    def provider(self, source):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "provider.py"
        path.write_text(source, encoding="utf-8")
        return path

    def test_accepts_contract_candidate_and_hashes_provider(self):
        source = "import json,sys\nrequest=json.load(sys.stdin)\n"
        source += "print(json.dumps(" + repr(self.valid) + "))\n"
        candidates, digest = run_provider(self.provider(source), self.request, 5)
        self.assertEqual(candidates, self.valid["candidates"])
        self.assertEqual(len(digest), 64)

    def test_rejects_authority_escalation(self):
        payload = {"candidates": [{**self.valid["candidates"][0], "authorized": True}]}
        with self.assertRaisesRegex(ValueError, "forbidden authority"):
            validate_provider_candidates(payload, 2)

    def test_rejects_provider_verified_status(self):
        payload = {"candidates": [{**self.valid["candidates"][0], "status": "VERIFIED"}]}
        with self.assertRaisesRegex(ValueError, "cannot assign verification"):
            validate_provider_candidates(payload, 2)

    def test_rejects_duplicate_ids(self):
        payload = {"candidates": self.valid["candidates"] * 2}
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_provider_candidates(payload, 2)

    def test_rejects_unexpected_top_level_fields(self):
        with self.assertRaisesRegex(ValueError, "only candidates"):
            validate_provider_candidates({**self.valid, "canonical_writeback": True}, 2)

    def test_rejects_timeout(self):
        path = self.provider("import time\ntime.sleep(2)\n")
        with self.assertRaises(Exception):
            run_provider(path, self.request, 1)


if __name__ == "__main__":
    unittest.main()
