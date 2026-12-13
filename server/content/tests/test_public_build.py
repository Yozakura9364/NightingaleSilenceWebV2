"""Public-content helper build wrapper tests."""
from __future__ import annotations
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))
from server.content import public_build


class PublicBuildTests(unittest.TestCase):
    @mock.patch.object(public_build.shutil, "which", return_value="node")
    @mock.patch.object(public_build.subprocess, "run")
    def test_runs_builder_then_checker(self, run, _which):
        run.return_value = subprocess.CompletedProcess([], 0, stdout="ok", stderr="")
        self.assertEqual(public_build.rebuild_public_content(), {"ok": True})
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[0].args[0][1], str(public_build.BUILD_SCRIPT))
        self.assertEqual(run.call_args_list[1].args[0][1], str(public_build.CHECK_SCRIPT))

    @mock.patch.object(public_build.shutil, "which", return_value="node")
    @mock.patch.object(public_build.subprocess, "run")
    def test_failure_is_returned_without_machine_path(self, run, _which):
        run.return_value = subprocess.CompletedProcess([], 1, stdout="", stderr=f"{public_build.ROOT}\\secret-file")
        result = public_build.rebuild_public_content()
        self.assertFalse(result["ok"])
        self.assertIn("<workspace>", result["error"])
        self.assertNotIn(str(public_build.ROOT), result["error"])

    @mock.patch.object(public_build.shutil, "which", return_value=None)
    def test_missing_node_is_explicit(self, _which):
        self.assertFalse(public_build.rebuild_public_content()["ok"])


if __name__ == "__main__":
    unittest.main()
