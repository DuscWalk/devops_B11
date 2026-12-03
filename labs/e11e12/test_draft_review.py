import json
import tempfile
import unittest
from pathlib import Path

from draft_review import verify


class DraftReviewTests(unittest.TestCase):
    def test_rejects_candidate_hash_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "draft-build/iter-01").mkdir(parents=True)
            (root / "draft-build/iter-02").mkdir(parents=True)
            (root / "draft-build/iter-01/Dockerfile").write_text("FROM python\n")
            (root / "draft-build/iter-02/Dockerfile").write_text("FROM python\nRUN make\n")
            (root / "result.json").write_text(json.dumps({
                "status": "SUCCEEDED", "job_id": "job-1", "trace_id": "trace-1"}))
            (root / "draft.json").write_text(json.dumps({
                "status": "SUCCEEDED", "job_id": "job-1", "trace_id": "trace-1",
                "commit": "a" * 40, "data": {"candidate_sha256": "0" * 64}}))
            (root / "draft-build/result.json").write_text(json.dumps({
                "status": "SUCCEEDED", "candidate_sha256": "0" * 64,
                "attempts": [{"failure_class": "MISSING_MAKE", "build_exit_code": 1},
                             {"build_exit_code": 0, "image_id": "sha256:example"}],
                "verification": {"exit_code": 0, "output_matches": True,
                                 "actual_output": "1\n"}}))
            with self.assertRaisesRegex(ValueError, "CANDIDATE_MISMATCH"):
                verify(root)


if __name__ == "__main__":
    unittest.main()
