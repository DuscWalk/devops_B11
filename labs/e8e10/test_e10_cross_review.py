"""Independent E10 rejection case: an applicable patch that cannot build."""

import difflib
import tempfile
import unittest
from pathlib import Path

from lab import fixture, validate


class E10BuildFailureReview(unittest.TestCase):
    def test_compile_failure_rolls_back_source_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "project"
            fixture(project)
            makefile = project / "Makefile"
            before = makefile.read_bytes()
            original = before.decode()
            changed = original.replace(
                "main.o: main.c unused.h", "main.o: main.c unused.h config.h"
            ).replace("gcc $(CFLAGS) -c main.c -o main.o",
                      "gcc $(CFLAGS) -c missing.c -o main.o")
            self.assertIn("-c missing.c -o main.o", changed)
            diff = "".join(difflib.unified_diff(
                original.splitlines(True), changed.splitlines(True),
                fromfile="a/Makefile", tofile="b/Makefile",
            ))
            candidate = root / "compile-failure.patch"
            candidate.write_text(diff)

            result = validate(project, candidate, root / "validation")

            self.assertFalse(result["accepted"])
            self.assertTrue(result["rollback"])
            self.assertTrue(result["source_unchanged"])
            self.assertFalse(result["checks"].get("build", False))
            self.assertEqual(makefile.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
