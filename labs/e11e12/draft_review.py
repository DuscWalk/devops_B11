"""Independent DRAFT receipt check for a completed E11-B or E12 run."""

import argparse
import hashlib
import json
from pathlib import Path


def verify(run_dir):
    run_dir = Path(run_dir)
    result = json.loads((run_dir / "result.json").read_text())
    draft = json.loads((run_dir / "draft.json").read_text())
    build = json.loads((run_dir / "draft-build/result.json").read_text())
    request = json.loads((run_dir / "request.json").read_text()) if (run_dir / "request.json").is_file() else {}
    expected_output = request.get("expected_output", "1")
    candidate = run_dir / "draft-build/iter-02/Dockerfile"
    original = run_dir / "draft-build/iter-01/Dockerfile"
    digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
    if result["status"] != "SUCCEEDED" or draft["status"] != "SUCCEEDED":
        raise ValueError("PIPELINE_FAILED")
    if (draft["job_id"], draft["trace_id"]) != (result["job_id"], result["trace_id"]):
        raise ValueError("TASK_MISMATCH")
    if (build["status"] != "SUCCEEDED" or build["candidate_sha256"] != digest or
            draft["data"]["candidate_sha256"] != digest):
        raise ValueError("CANDIDATE_MISMATCH")
    first, second = build["attempts"]
    if first["failure_class"] != "MISSING_MAKE" or first["build_exit_code"] == 0:
        raise ValueError("EXPECTED_FIRST_FAILURE_MISSING")
    if second["build_exit_code"] != 0 or not second.get("image_id"):
        raise ValueError("CANDIDATE_BUILD_FAILED")
    if (build["verification"]["exit_code"] != 0 or
            not build["verification"]["output_matches"] or
            build["verification"]["expected_output"] != expected_output or
            build["verification"]["actual_output"].rstrip("\r\n") != expected_output):
        raise ValueError("OUTPUT_MISMATCH")
    if original.read_bytes() == candidate.read_bytes():
        raise ValueError("CANDIDATE_UNCHANGED")
    return {"job_id": result["job_id"], "trace_id": result["trace_id"],
            "target_commit": draft["commit"], "candidate_sha256": digest,
            "built_image_id": second["image_id"],
            "first_failure": first["failure_class"], "run_output": expected_output}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipt = verify(args.run_dir)
    args.out.write_text(json.dumps(receipt, indent=2) + "\n")
    print("DRAFT_REVIEW_PASS", args.out)


if __name__ == "__main__":
    main()
